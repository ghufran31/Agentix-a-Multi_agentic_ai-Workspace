"""Resolve explicit follow-ups against results from this conversation's checkpoint."""
import re
from decimal import Decimal, InvalidOperation

from projects.models import ProjectMember
from pydantic import ValidationError

from orchestrator.agents.matching.schemas import MatchingResponse
from orchestrator.agents.matching.capability_schemas import AssignProjectMemberOutput
from orchestrator.core.plan_schemas import ExecutionPlan, PlannedTask, PlannerDecision
from recommendations.models import Recommendation
from .synthesis import line, staffing_summary

COUNT = r'one|two|three|four|five|six|seven|eight|nine|ten|[0-9]{1,2}'
SAVE = re.compile(
    r'(?:(?:(?:ok(?:ay)?|yes)[, ]+)?(?:please\s+)?(?:(?:can|could|would) you\s+)?'
    r'(?:save|store|persist)\s+'
    r'(?:(?:the|my|our|that|them|those|these)\s+)?'
    rf'(?:(?P<count>{COUNT})\s+)?'
    r'(?:(?:verified|ranked|recommended)\s+)?'
    r'(?:(?:employee\s+)?(?:recommendations?|matches|rankings?|employees?)|that|them|those)'
    r'(?:\s+from\s+(?:the\s+)?(?:last|previous|current|that)\s+ranking)?'
    r'(?:\s+(?:for|to)\s+(?:(?:the\s+)?(?:current|selected)|this|the|my|our)\s+project)?'
    r'|(?:(?:ok(?:ay)?|yes)[, ]+)?(?:please\s+)?(?:(?:can|could|would) you\s+)?'
    r'(?:recommendations?|rankings?|matches)\s+(?:please\s+)?(?:save|store|persist))'
    r'[.!?]*',
    re.I,
)
ASSIGN = re.compile(
    r'(?:please\s+)?assign\s+(?:the\s+)?(?:(?:first|top|best)\s+)?'
    r'(?P<count>one|two|three|four|five|[1-5])'
    r'(?:\s+(?:recommended|ranked|matching))?'
    r'(?:\s+(?:employees?|candidates?|recommendations?|team members?))?'
    r'(?:\s+(?:recommended|ranked))?'
    r'(?:\s+to\s+(?:this|the|my|our)\s+project)?[.!?]*',
    re.I,
)
EXPLICIT_ASSIGN = re.compile(
    r'(?:please\s+)?(?:(?:can|could|would) you\s+)?assign\s+'
    r'(?:(?:the|employee)\s+)?(?P<employee>.+?)\s+to\s+(?P<project>[^.!?\n]+?)[.!?]*',
    re.I,
)
REPEAT_ASSIGN = re.compile(
    r'(?:please\s+)?(?:(?:can|could|would) you\s+)?(?:reassign|assign)\s+'
    r'(?:(?:(?:the|those|these)\s+)?same\s+|(?:those|these)\s+|them\b)'
    rf'(?:(?P<count>{COUNT})\s+)?'
    r'(?:employees?|candidates?|team members?|people)?'
    r'(?:\s+again)?(?:\s+to\s+(?:this|the|my|our)\s+project)?(?:\s+again)?[.!?]*',
    re.I,
)
ORDINAL = re.compile(
    r'(?:please )?(?:show(?: me)?|open) the (first|second|third|fourth|fifth) employee[.!?]*', re.I,
)
STAFFING_FOLLOWUP = re.compile(
    r'(?:please\s+)?(?:(?:what are|show(?: me)?|explain|analy[sz]e|assess|summari[sz]e)\s+)?'
    r'(?:the\s+)?staffing (?:risks?|analysis)'
    r'(?:\s+(?:for|with|of)\s+(?:this project|(?:the|these|those) (?:recommended|ranked) (?:employees|candidates)))?[.!?]*',
    re.I,
)
WORKLOAD_FOLLOWUP = re.compile(
    r'\b(?:those|these|ranked|recommended)\b.{0,45}\b(?:employees?|candidates?|people)\b'
    r'.{0,70}\b(?P<direction>lowest|highest)\s+(?:current\s+)?workload\b', re.I,
)
QUANTITIES = dict(one=1, two=2, three=3, four=4, five=5, six=6, seven=7, eight=8, nine=9, ten=10)
POSITIONS = dict(first=0, second=1, third=2, fourth=3, fifth=4)


def _explicit_assignment(request, project_id, visible):
    match = EXPLICIT_ASSIGN.fullmatch(request)
    if not match:
        return None
    if 'matching.assign_project_member' not in visible:
        return clarification('Team assignment is unavailable in this workspace.')
    employees = list(dict.fromkeys(
        name.strip(' \t"\'') for name in re.split(r'\s*,\s*(?:and\s+)?|\s+and\s+', match['employee'], flags=re.I)
    ))
    if not all(employees) or len(employees) > 5:
        return clarification('Provide one to five employee names separated by commas or “and”.')
    project = match['project'].strip(' \t"\'')
    project = re.sub(r'^(?:the|my|our)\s+', '', project, flags=re.I)
    if re.fullmatch(r'(?:this|current|selected)\s+project|project', project, re.I):
        project = project_id
    elif re.match(r'^project\s+(?!id\b|#?\d+\b)', project, re.I):
        project = re.sub(r'^project\s+', '', project, flags=re.I)
    if project is None or project == '':
        return clarification('Name the project or select it before assigning these employees.')
    return plan(
        request,
        *(PlannedTask(
            task_id='assign_employee' if len(employees) == 1 else f'assign_employee_{index}',
            capability='matching.assign_project_member',
            description='Assign the selected employee through an approved saved recommendation.',
            inputs={'employee_id': employee, 'project_id': project},
        ) for index, employee in enumerate(employees, 1)),
    )


def _saved_recommendations(context, project_id, *, ranking=None, receipt=None):
    query = Recommendation.objects.filter(
        project_id=project_id,
        project__company_id=context.company_id,
        employee_id__isnull=False,
        status__in=('pending', 'approved'),
    )
    if receipt:
        query = query.filter(pk__in=receipt.get('recommendation_ids', []))
    if ranking:
        employee_ids = [candidate['employee_id'] for candidate in ranking['candidates']]
        by_employee = {}
        for item in query.filter(employee_id__in=employee_ids).order_by('rank', 'pk'):
            by_employee.setdefault(item.employee_id, item)
        return [by_employee.get(employee_id) for employee_id in employee_ids]

    by_employee = {}
    for item in query.order_by('rank', 'pk'):
        by_employee.setdefault(item.employee_id, item)
    return list(by_employee.values())


def _assignment_tasks(records, project_id, count, visible):
    selected = records[:count]
    if len(selected) < count:
        return None, f'Only {len(records)} saved employee recommendations are available for this project.'
    assigned = set(ProjectMember.objects.filter(
        project_id=project_id,
        employee_id__in=[item.employee_id for item in selected],
    ).values_list('employee_id', flat=True))
    tasks = []
    for recommendation in selected:
        if recommendation.employee_id in assigned:
            continue
        dependencies = []
        if recommendation.status == 'pending':
            if 'matching.update_recommendation_status' not in visible:
                return None, 'The selected recommendations must be approved before assignment.'
            approval_task_id = f'approve_recommendation_{recommendation.pk}'
            tasks.append(PlannedTask(
                task_id=approval_task_id,
                capability='matching.update_recommendation_status',
                description='Approve the saved recommendation before assignment.',
                inputs={
                    'project_id': project_id,
                    'recommendation_id': recommendation.pk,
                    'status': 'approved',
                },
            ))
            dependencies = [approval_task_id]
        tasks.append(PlannedTask(
            task_id=f'assign_recommendation_{recommendation.pk}',
            capability='matching.assign_project_member',
            description='Assign the approved employee after human approval.',
            inputs={
                'project_id': project_id,
                'recommendation_id': recommendation.pk,
            },
            depends_on=dependencies,
        ))
    return tasks, None


def recent_results(state):
    return state.get('recent_results', list(state.get('previous_results', {}).values()))


def _count(value):
    return QUANTITIES.get(value.lower()) or int(value) if value else None


def _repeat_assignment(state, visible, context, project_id, count):
    if 'matching.assign_project_member' not in visible:
        return clarification('Team assignment is unavailable in this workspace.')
    assignments = []
    batch = None
    for result in reversed(recent_results(state)):
        if result.capability != 'matching.assign_project_member' or result.status != 'done':
            continue
        if not result.metadata.get('history_batch'):
            break
        if assignments and result.metadata['history_batch'] != batch:
            break
        try:
            member = AssignProjectMemberOutput.model_validate(result.output, strict=True)
        except ValidationError:
            break
        if (member.employee_id is None or (project_id is not None and member.project_id != project_id)
                or (assignments and assignments[0].project_id != member.project_id)):
            break
        batch = result.metadata['history_batch']
        assignments.append(member)
    ids = {member.employee_id for member in assignments}
    if not ids or (count is not None and len(ids) != count):
        return clarification('Which employees should I use? I couldn’t confirm that group from the previous assignment.')
    assigned = ProjectMember.objects.filter(
        project_id=assignments[0].project_id, project__company_id=context.company_id,
        employee_id__in=ids, employee__department__company_id=context.company_id,
    ).values('employee_id').distinct().count()
    if assigned != len(ids):
        return clarification(
            'The previous team has changed. Specify which employees you want to assign.'
        )
    return PlannerDecision(outcome='direct_response',
                           response=f'All {assigned} employees are already assigned to this project; no changes were made.')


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
    if 'matching.rank' in visible and (workload := WORKLOAD_FOLLOWUP.search(request)) and not re.search(
        r'\b(?:then|and)\s+(?:assign|save|send|update|remove|rank)\b', request, re.I,
    ):
        ranking, _ = last_ranking(state, project_id)
        if ranking:
            recorded = []
            for candidate in ranking['candidates']:
                try:
                    amount = Decimal(candidate.get('current_workload') or '')
                except InvalidOperation:
                    continue
                if amount.is_finite():
                    recorded.append((amount, candidate))
            if not recorded:
                return clarification('The last ranking has no recorded workload values for comparison.'), None
            direction = workload['direction'].lower()
            amount = (min if direction == 'lowest' else max)(value for value, _ in recorded)
            selected = [candidate for value, candidate in recorded if value == amount]
            facts = []
            for row in selected[:5]:
                name = line(row['employee_name']) or f"Employee #{row['employee_id']}"
                skills = ', '.join(line(skill) for skill in row['matched_skills'][:5])
                facts.append(f"{name} ranked #{row['rank']}" + (f" and matched {skills}" if skills else ''))
            return PlannerDecision(
                outcome='direct_response',
                response=(f'The {direction} recorded workload was {amount:f}, among {len(recorded)} ranked '
                          f'candidates with a workload value. {". ".join(facts)}. '
                          'These are recorded workload and skill facts from the last ranking.'),
            ), None
    if 'matching.rank' in visible and STAFFING_FOLLOWUP.fullmatch(request):
        ranking, _ = last_ranking(state, project_id)
        if ranking:
            return PlannerDecision(outcome='direct_response', response=staffing_summary(ranking)), None
    repeat = REPEAT_ASSIGN.fullmatch(request)
    if repeat:
        return _repeat_assignment(state, visible, context, project_id, _count(repeat['count'])), None
    save = SAVE.fullmatch(request)
    assign = ASSIGN.fullmatch(request)
    ordinal = ORDINAL.fullmatch(request)
    if not (save or assign or ordinal):
        explicit = EXPLICIT_ASSIGN.fullmatch(request)
        if not explicit:
            return None, None
        ranking, _ = last_ranking(state, project_id)
        contextual_project_id = project_id or (
            ranking['metadata']['project_id'] if ranking else None
        )
        return _explicit_assignment(request, contextual_project_id, visible), None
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
    if save:
        if not ranking:
            return clarification('Rank employees for the authorized project first.'), None
        count = _count(save['count'])
        if count is not None and count != len(ranking['candidates']):
            return clarification(
                f'The verified ranking contains {len(ranking["candidates"])} employees. '
                'Confirm that you want to save that ranking.'
            ), None
        if re.search(r'\bsave (?:that|them|those)\b', request, re.I):
            latest = next((item for item in reversed(recent_results(state)) if item.status == 'done'), None)
            if latest and latest.capability not in {'matching.rank', 'matching.save_recommendations'}:
                return clarification('Do you want to save the ranked employee recommendations?'), None
        if 'matching.save_recommendations' not in visible:
            return clarification('Saving recommendations is unavailable in this workspace.'), None
        if receipt:
            return PlannerDecision(
                outcome='direct_response',
                response='These recommendations are already saved; no new records were written.',
            ), None
        return plan(request, PlannedTask(
            task_id='save_recommendations', capability='matching.save_recommendations',
            description='Save the verified ranking after human approval.', inputs={'ranking': ranking},
        )), ranking

    count = _count(assign['count'])
    if 'matching.assign_project_member' not in visible:
        return clarification('Team assignment is unavailable in this workspace.'), None
    project_id = ranking['metadata']['project_id'] if ranking else project_id
    if not project_id:
        return clarification('Select a project before assigning saved recommendations.'), None
    if ranking and count > len(ranking['candidates']):
        return clarification('The previous ranking does not contain that many employees.'), None
    saved = _saved_recommendations(context, project_id, ranking=ranking, receipt=receipt)
    if ranking and any(item is None for item in saved[:count]):
        return clarification(
            'Some ranked employees do not have a saved recommendation for this project. Save the ranking first.',
        ), None
    tasks, issue = _assignment_tasks(saved, project_id, count, visible)
    if issue:
        return clarification(issue), None
    if not tasks:
        return PlannerDecision(
            outcome='direct_response',
            response=f'The top {count} saved employees are already assigned; no changes were made.',
        ), None
    return plan(request, *tasks), None


def bind_explicit_assignments(plan, context, visible):
    """Resolve named assignments to existing recommendations before validation."""
    tasks = []
    handled = set()
    required_tasks = {dependency for task in plan.tasks for dependency in task.depends_on}
    for task in plan.tasks:
        if task.capability != 'matching.assign_project_member' or 'employee_id' not in task.inputs:
            tasks.append(task)
            continue
        project_id = task.inputs.get('project_id')
        employee_id = task.inputs['employee_id']
        if type(project_id) is not int or type(employee_id) is not int:
            tasks.append(task)
            continue
        pair = (project_id, employee_id)
        if pair in handled or ProjectMember.objects.filter(
            project_id=project_id,
            employee_id=employee_id,
            project__company_id=context.company_id,
        ).exists():
            if task.task_id not in required_tasks:
                continue
            return None, clarification('A dependent task requires an assignment that already exists. Review the current project team.')
        handled.add(pair)
        recommendations = list(Recommendation.objects.filter(
            project_id=project_id,
            project__company_id=context.company_id,
            employee_id=employee_id,
            status__in=('pending', 'approved'),
        ).order_by('rank', 'pk'))
        recommendation = next(
            (item for item in recommendations if item.status == 'approved'),
            recommendations[0] if recommendations else None,
        )
        if recommendation is None:
            return None, PlannerDecision(
                outcome='direct_response',
                response='No saved recommendation exists for that employee and project. Save one before assigning.',
            )
        dependencies = list(task.depends_on)
        if recommendation.status == 'pending':
            if 'matching.update_recommendation_status' not in visible:
                return None, PlannerDecision(
                    outcome='direct_response',
                    response='The saved recommendation must be approved before assignment.',
                )
            approval_task_id = f'approve_recommendation_{recommendation.pk}'
            tasks.append(PlannedTask(
                task_id=approval_task_id,
                capability='matching.update_recommendation_status',
                description='Approve the saved recommendation before assignment.',
                inputs={
                    'project_id': project_id,
                    'recommendation_id': recommendation.pk,
                    'status': 'approved',
                },
                depends_on=dependencies,
            ))
            dependencies = [approval_task_id]
        inputs = {
            'project_id': project_id,
            'recommendation_id': recommendation.pk,
        }
        if 'role' in task.inputs:
            inputs['role'] = task.inputs['role']
        tasks.append(task.model_copy(update={'inputs': inputs, 'depends_on': dependencies}))
    if not tasks:
        return None, PlannerDecision(
            outcome='direct_response',
            response='The requested employees are already assigned to this project; no changes were made.',
        )
    if len(tasks) == len(plan.tasks) and all(
        old.task_id == new.task_id and old.inputs == new.inputs and old.depends_on == new.depends_on
        for old, new in zip(plan.tasks, tasks)
    ):
        return plan, None
    return plan.model_copy(update={'tasks': tasks}), None
