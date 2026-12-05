import re


SYNTHESIS = re.compile(
    r'\b(?:compar(?:e|ison)|analy[sz](?:e|is)|trade[- ]?offs?|staffing risks?|'
    r'(?:final|overall) recommendations?|recommendations? based on)\b', re.I,
)
STAFFING = re.compile(
    r'\b(?:staffing (?:risks?|analysis|recommendations?|plan)|'
    r'(?:recommended|ranked) (?:employees|candidates|people)\b.{0,65}\b(?:workload|availability|skills?)|'
    r'(?:workload|availability|skills?)\b.{0,65}\b(?:recommended|ranked) (?:employees|candidates|people))\b',
    re.I,
)
WORKFORCE_RANKING = re.compile(
    r'\b(?:company[- ]wide|across (?:our |the )?company|all employees|highest performing|'
    r'top[- ]performing|most experienced|employees? (?:ranked|by)\b)', re.I,
)


def reuse_staffing_evidence(plan, request):
    if not STAFFING.search(request) or WORKFORCE_RANKING.search(request) or not any(
        task.capability == 'matching.rank' for task in plan.tasks
    ):
        return plan
    prerequisites = {dependency for task in plan.tasks for dependency in task.depends_on}
    prerequisites.update(ref.task_id for task in plan.tasks for ref in task.references.values())
    tasks = [task for task in plan.tasks if not (
        task.capability == 'database.list_employees' and task.task_id not in prerequisites
        and task.inputs.get('order_by') in {'performance_score', 'experience_years', 'completed_projects'}
        and set(task.inputs) <= {'order_by', 'limit', 'offset', 'direction'}
    )]
    return plan.model_copy(update={'tasks': tasks})


def count_request(request):
    """Recognize count-only prompts without dropping results from mixed requests."""
    return bool(
        re.match(r'^(?:please\s+)?(?:how many\b|count\b|(?:what is|give me|show me)\s+the\s+(?:total|number|count)\b)',
                 request.strip(), re.I)
        and not re.search(r'\b(?:and|then|also)\s+(?:list|show|display|give|find|include|rank|assign|save)\b', request, re.I)
    )
