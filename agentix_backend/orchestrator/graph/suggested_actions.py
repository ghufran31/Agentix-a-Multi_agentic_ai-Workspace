"""Choose short follow-ups from completed, authorized execution results."""

from .matching_followups import last_ranking


DIRECTORY_ACTIONS = (
    ('employee_profile', 'database.list_employees', 'Browse employees'),
    ('employee_skill', 'database.list_employee_skills', 'List employee skill assignments'),
    ('employee', 'database.list_employees', 'Browse employees'),
    ('department', 'database.list_departments', 'List departments'),
    ('skill', 'database.list_skills', 'List skills'),
    ('ai_agent', 'database.list_ai_agents', 'List AI agents'),
    ('project', 'database.list_projects', 'List projects'),
)


def _record_id(record):
    value = record.get('id') if isinstance(record, dict) else None
    return value if type(value) is int and value > 0 else None


def _lookup_id(output, singular, plural):
    record = output.get(singular)
    rows = output.get(plural) or []
    return _record_id(record or (rows[0] if rows else None))


def _suggestions(task, state):
    name = task.capability
    output = task.output or {}
    if name == 'research.search' and output.get('sources'):
        yield 'research.search', 'Explain the findings', 'Using the same sources, explain the main findings.'
    if name == 'rag.answer' and output.get('citations'):
        yield 'rag.answer', 'Ask about the evidence', 'What evidence in our indexed documents supports the previous answer?'
    if name.startswith('gmail.') and name != 'gmail.search':
        yield 'gmail.search', 'Find unread mail', 'Search my Gmail for unread messages.'

    if name == 'matching.rank':
        ranking = output.get('structured_output') or {}
        candidates = ranking.get('candidates') or []
        if candidates:
            employee = candidates[0].get('employee_id')
            if type(employee) is int and employee > 0:
                yield 'database.get_employee', 'View top employee', f'Find employee #{employee}.'
            if not any(item.capability == 'matching.save_recommendations' for item in state['execution_summary'].completed):
                yield 'matching.save_recommendations', 'Save recommendations', 'Save recommendations.'
    if name == 'matching.save_recommendations' and output.get('saved_count'):
        ranking, receipt = last_ranking(
            {'recent_results': [*state.get('recent_results', []), *state['execution_summary'].completed]},
            output.get('project_id'),
        )
        if ranking and receipt:
            count = min(3, len(ranking['candidates']), output['saved_count'])
            yield 'matching.assign_project_member', f'Assign top {count}', f'Assign the top {count} employees.'

    employee = _lookup_id(output, 'employee', 'employees')
    if employee:
        if name != 'database.get_employee':
            yield 'database.get_employee', 'View employee record', f'Find employee #{employee}.'
        yield 'database.get_employee_profile', 'View AI profile', f'Show the AI profile for employee #{employee}.'
    department = _lookup_id(output, 'department', 'departments')
    if department:
        yield 'database.list_employees', 'View department employees', f'List employees in department #{department}.'
    skill = _lookup_id(output, 'skill', 'skills')
    if skill:
        yield 'database.list_employee_skills', 'View skill assignments', f'List employee skill assignments for skill #{skill}.'
    agent = _lookup_id(output, 'ai_agent', 'agents')
    if agent and name != 'database.get_ai_agent':
        yield 'database.get_ai_agent', 'View AI agent record', f'Find AI agent #{agent}.'

    project = output.get('project_id') or _lookup_id(output, 'project', 'projects')
    if name == 'database.get_project' and output.get('execution_results'):
        project = _record_id(output['execution_results'][0].get('data', {}).get('project'))
    if type(project) is int and project > 0 and not output.get('deleted'):
        if name != 'project.list_requirements':
            yield 'project.list_requirements', 'View requirements', f'Show requirements for project #{project}.'
        if name != 'project.list_team_members':
            yield 'project.list_team_members', 'View project team', f'Show team members for project #{project}.'

    if name.startswith('database.'):
        operation = name.partition('.')[2]
        for suffix, target, label in DIRECTORY_ACTIONS:
            if operation.endswith('_' + suffix) and target != name:
                resource = target.split('.list_', 1)[1].replace('_', ' ')
                yield target, label, f'List {resource}.'
                break


def suggested_actions(state, registry, context):
    """Build a bounded journal payload without adding reads or model requests."""
    summary = state['execution_summary']
    passed = summary.completed
    visible = registry.visible(context, allow_approvals='approvals.decide' in context.permissions)
    completed_capabilities = {task.capability for task in passed}
    output = []
    existing = set()
    for task in passed:
        if task.capability not in visible or task.status != 'done':
            continue
        for name, label, prompt in _suggestions(task, state):
            if name not in visible or prompt in existing:
                continue
            capability = visible[name][1]
            if capability.real_adapter is None:
                continue
            if capability.approval_required and (summary.status != 'done' or name in completed_capabilities):
                continue
            if name == 'matching.assign_project_member' and 'matching.update_recommendation_status' not in visible:
                continue
            output.append({'kind': 'prompt', 'label': label, 'prompt': prompt,
                           'capability': name, 'approval_required': capability.approval_required})
            existing.add(prompt)
            if len(output) == 3:
                break
        if len(output) == 3:
            break
    if passed:
        output.append({'kind': 'inspect', 'label': 'Review execution details'})
    return output
