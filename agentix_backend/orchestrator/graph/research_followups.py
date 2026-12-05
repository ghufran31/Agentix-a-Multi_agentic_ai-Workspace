import re

from orchestrator.core.plan_schemas import ExecutionPlan, PlannedTask, PlannerDecision


FOLLOWUP = re.compile(
    r'^(?:(?:please\s+)?(?:expand on the research|tell me more about '
    r'(?:the research|the findings)|(?:explain|summari[sz]e) (?:the|your) findings)\b|'
    r'(?:using|based on) (?:the |your )?(?:same|previous) (?:research|sources|findings)\b|'
    r'(?:what|how|why|which|can you)\b.{0,180}\b(?:those sources|the previous research|'
    r'the research findings|the (?:first|second|third) finding)\b)',
    re.I,
)
GENERIC_FOLLOWUP = re.compile(r'(?:please\s+)?(?:elaborate|expand on that|tell me more(?: about that)?)[.!?]*', re.I)
WEB_REQUEST = re.compile(
    r'^(?:please\s+)?(?:(?:can|could|would) you\s+)?'
    r'(?P<verb>research|explore|search|look up|find information)\b\s+(?P<topic>.+)', re.I,
)
INTERNAL_SCOPE = re.compile(
    r'\b(?:(?:our|my|this|the company\x27s)\s+(?:[\w-]+\s+){0,2}(?:company|workspace|employees?|staff|projects?|'
    r'departments?|skills?|agents?|documents?|records?|team|emails?|database)|'
    r'(?:internal|company|workspace)\s+(?:records?|database|documents?|data|directory)|'
    r'(?:employees?|departments?|projects?|skills?|agents?)\s*(?:#\s*\d|id\b))', re.I,
)
OTHER_OPERATION = re.compile(
    r'\b(?:then|and|also|separately|independently)\s+'
    r'(?:create|prepare|draft|plan|assign|save|send|list|show|rank|delete|update)\b',
    re.I,
)


def research_lookup(request, routing_request, visible):
    match = WEB_REQUEST.fullmatch(routing_request)
    if not match or INTERNAL_SCOPE.search(request) or OTHER_OPERATION.search(request):
        return None
    topic = match['topic']
    if match['verb'].lower() in {'search', 'look up', 'find information'} and re.match(
        r'(?:for\s+|about\s+|the\s+)*(?:employee|department|project|skill|ai agent|document|email)s?\b',
        topic, re.I,
    ):
        return None
    if 'research.search' not in visible:
        return PlannerDecision(outcome='unsupported', response='Public web research is unavailable in this workspace.')
    return PlannerDecision(
        outcome='plan', response='I’ll look for public sources and verify the findings.',
        plan=ExecutionPlan(goal=request, tasks=[PlannedTask(
            task_id='research', capability='research.search',
            description='Research the request using verified public sources.', inputs={'question': request},
        )]),
    )


def latest_research(state):
    results = state.get('recent_results', list(state.get('previous_results', {}).values()))
    for task in reversed(results):
        if task.capability == 'research.search':
            return task.output if task.status == 'done' else None
    return None


def research_followup(state, request, visible):
    results = state.get('recent_results', list(state.get('previous_results', {}).values()))
    last = results[-1] if results else None
    generic = GENERIC_FOLLOWUP.fullmatch(request) and last and last.capability == 'research.search'
    if 'research.search' not in visible or not (generic or FOLLOWUP.search(request)):
        return None
    if not latest_research(state):
        return None
    return PlannerDecision(
        outcome='plan', response='I’ll use the evidence from the previous research.',
        plan=ExecutionPlan(goal=request, tasks=[PlannedTask(
            task_id='research_followup', capability='research.search',
            description='Answer the follow-up using verified research sources.',
            inputs={'question': request},
        )]),
    )
