import re

from orchestrator.core.plan_schemas import ExecutionPlan, PlannedTask, PlannerDecision


FOLLOWUP = re.compile(
    r'^(?:(?:please\s+)?(?:expand on the research|tell me more about '
    r'(?:the research|the findings)|explain (?:the|your) findings)\b|'
    r'(?:using|based on) (?:the |your )?(?:same|previous) (?:research|sources|findings)\b|'
    r'(?:what|how|why|which|can you)\b.{0,180}\b(?:those sources|the previous research|'
    r'the research findings|the (?:first|second|third) finding)\b)',
    re.I,
)
GENERIC_FOLLOWUP = re.compile(r'(?:please\s+)?(?:elaborate|expand on that|tell me more(?: about that)?)[.!?]*', re.I)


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
