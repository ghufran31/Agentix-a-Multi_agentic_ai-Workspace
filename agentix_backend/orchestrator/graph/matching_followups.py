"""Resolve explicit follow-ups against results from this conversation's checkpoint."""
import re

from pydantic import ValidationError

from orchestrator.agents.matching.schemas import MatchingResponse
from orchestrator.core.plan_schemas import ExecutionPlan, PlannedTask, PlannerDecision
from recommendations.models import Recommendation

SAVE = re.compile(
    r"(?:ok(?:ay)?[, ]+|yes[, ]+)?(?:please )?save (?:that|them|those|(?:the )?(?:ranking|recommendations))[.!?]*",
    re.I,
)
ASSIGN = re.compile(
    r'(?:please )?assign (?:the )?(?:first|top) (one|two|three|four|five|[1-9])(?: employees)?[.!?]*',
    re.I,
)
ORDINAL = re.compile(
    r'(?:please )?(?:show(?: me)?|open) the (first|second|third|fourth|fifth) employee[.!?]*', re.I,
)
QUANTITIES = dict(one=1, two=2, three=3, four=4, five=5)
POSITIONS = dict(first=0, second=1, third=2, fourth=3, fifth=4)


def recent_results(state):
    return state.get('recent_results', list(state.get('previous_results', {}).values()))


def last_ranking(state, project_id):
    receipt = None
    for result in reversed(recent_results(state)):
        if result.capability == 'matching.save_recommendations' and result.status == 'done' and receipt is None:
            receipt = result.output
        if result.capability != 'matching.rank':
            continue
        if result.status != 'done' or not result.output:
            break
        raw = result.output.get('structured_output')
        try:
            ranking = MatchingResponse.model_validate(raw, strict=True)
        except ValidationError:
            break
        if not ranking.success or not ranking.candidates or (
            project_id is not None and project_id != ranking.metadata.project_id
        ):
            break
        if receipt and receipt.get('project_id') != ranking.metadata.project_id:
            receipt = None
        return raw, receipt
    return None, None


def clarification(response):
    return PlannerDecision(outcome='clarification', response=response)


def plan(request, *tasks):
    return PlannerDecision(outcome='plan', response='I’ll use the verified result from this conversation.',
                           plan=ExecutionPlan(goal=request, tasks=list(tasks)))


def followup_decision(state, request, visible, context, project_id):
    save = SAVE.fullmatch(request)
    assign = ASSIGN.fullmatch(request)
    ordinal = ORDINAL.fullmatch(request)
    if not (save or assign or ordinal):
        return None, None
    ranking, receipt = last_ranking(state, project_id)
    if ordinal:
        if 'database.get_employee' not in visible:
            return clarification('Employee details are unavailable in this workspace.'), None
        index = POSITIONS[ordinal[1].lower()]
        rows = None
        for result in reversed(recent_results(state)):
            if result.capability in {'matching.rank', 'database.list_employees'}:
                if result.status == 'done':
                    rows = (ranking.get('candidates') if ranking else None) if result.capability == 'matching.rank' else (
                        result.output.get('employees')
                    )
                break
        if not rows or index >= len(rows):
            return clarification('That position is unavailable. Look up employees or rank candidates first.'), None
        employee_id = rows[index].get('employee_id', rows[index].get('id'))
        return plan(request, PlannedTask(
            task_id='employee_details', capability='database.get_employee',
            description='Retrieve the employee selected from the previous result.',
            inputs={'employee_id': employee_id},
        )), None
    if not ranking:
        return clarification('Rank employees for the authorized project first.'), None
    if save:
        if re.search(r'\bsave (?:that|them|those)\b', request, re.I):
            latest = next((item for item in reversed(recent_results(state)) if item.status == 'done'), None)
            if latest and latest.capability not in {'matching.rank', 'matching.save_recommendations'}:
                return clarification('Do you want to save the ranked employee recommendations?'), None
        if 'matching.save_recommendations' not in visible:
            return clarification('Saving recommendations is unavailable in this workspace.'), None
        if receipt:
            return clarification('These recommendations were already saved. You can request assignment next.'), None
        return plan(request, PlannedTask(
            task_id='save_recommendations', capability='matching.save_recommendations',
            description='Save the verified ranking after human approval.', inputs={'ranking': ranking},
        )), ranking

    count = QUANTITIES.get(assign[1].lower()) or int(assign[1])
    if 'matching.assign_project_member' not in visible:
        return clarification('Team assignment is unavailable in this workspace.'), None
    if count > len(ranking['candidates']):
        return clarification('The previous ranking does not contain that many employees.'), None
    if not receipt:
        return clarification('Save the ranked recommendations through approval before assigning them.'), None
    project_id = ranking['metadata']['project_id']
    saved_rows = Recommendation.objects.filter(
        project_id=project_id, project__company_id=context.company_id,
        employee__department__company_id=context.company_id,
        pk__in=receipt.get('recommendation_ids', []),
    ).values_list('employee_id', 'rank', 'id', 'status')
    saved = {(employee, rank): (pk, status) for employee, rank, pk, status in saved_rows}
    tasks = []
    for candidate in ranking['candidates'][:count]:
        rank = candidate['rank']
        row = saved.get((candidate['employee_id'], rank))
        if row is None or row[1] not in {'pending', 'approved'}:
            return clarification('A selected recommendation is missing or is no longer eligible for assignment.'), None
        recommendation_id, status = row
        inputs = {'project_id': project_id, 'recommendation_id': recommendation_id}
        prerequisites = []
        if status == 'pending':
            if 'matching.update_recommendation_status' not in visible:
                return clarification('The selected recommendations must be approved before assignment.'), None
            prerequisites = [f'approve_{rank}']
            tasks.append(PlannedTask(
                task_id=prerequisites[0], capability='matching.update_recommendation_status',
                description='Review the recommendation status change.', inputs={**inputs, 'status': 'approved'},
            ))
        tasks.append(PlannedTask(
            task_id=f'assign_{rank}', capability='matching.assign_project_member',
            description='Assign the approved employee after human approval.', inputs=inputs,
            depends_on=prerequisites,
        ))
    return plan(request, *tasks), None
