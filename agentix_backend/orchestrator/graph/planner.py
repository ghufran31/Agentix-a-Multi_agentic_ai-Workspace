import json
import logging
import re
from functools import lru_cache
from secrets import token_hex
from datetime import date, datetime
from hashlib import sha256
from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured
from langchain_core.exceptions import OutputParserException
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.utils.function_calling import convert_to_openai_tool
from pydantic import ValidationError

from orchestrator.core.execution_context import ExecutionContext
from orchestrator.core.llm_factory import (
    LLMProviderError, get_llm, resolve_llm_selection, structured_llm, supervisor_structured_method,
)
from orchestrator.core.plan_schemas import ExecutionError, ExecutionPlan, PlannerDecision
from orchestrator.core.plan_validator import (
    PlanValidationFailure, log_pydantic_validation_failure,
    validate_plan,
)
from orchestrator.core.supervisor_routing import (
    PROVIDER_EXCEPTIONS, invoke_with_fallback, provider_failure,
)
from .matching_followups import followup_decision
from .clarifications import ENTITY_SELECTION, clarification_question, continue_draft, missing_input, specific_question
from .entities import ENTITIES, EntityClarification, entity_lookup, resolve_plan_entities
from .intent import conversational_intent, is_new_request, routing_text
from .response_intent import count_request
from .research_followups import research_followup

PROMPT = Path(__file__).resolve().parents[1] / 'prompts' / 'supervisor.md'
logger = logging.getLogger(__name__)
CAPABILITY_HELP = re.compile(r'(?:help|what can you do|how can you help)[.!?\s]*', re.IGNORECASE)
SIMPLE_LIST = re.compile(
    r'(?:please\s+)?(?:list|show(?: me)?|display|count|how many|'
    r'(?:what is|give me|show me) the (?:total number|number|count) of)\s+'
    r'(?:(?:all|my|our|the)\s+)?'
    r'(projects|employees|departments|skills|ai agents|employee skill assignments)'
    r'(?:\s+(?:are there|(?:do we|do i) have|(?:are )?in (?:my|our|the) company))?[.!?\s]*',
    re.IGNORECASE,
)
LIST_CAPABILITIES = {
    'projects': 'database.list_projects',
    'employees': 'database.list_employees',
    'departments': 'database.list_departments',
    'skills': 'database.list_skills',
    'ai agents': 'database.list_ai_agents',
    'employee skill assignments': 'database.list_employee_skills',
}
PROJECT_READ = re.compile(
    r'(?:please\s+)?(?:list|show(?: me)?|count|how many)\s+'
    r'(?:the\s+)?(requirements|team members|saved recommendations)\s+'
    r'(?:are there\s+)?(?:for|of)\s+project(?:\s+id)?(?:\s+|\s*#\s*)([0-9]{1,19})[.!?\s]*',
    re.IGNORECASE,
)
PROJECT_LIST_CAPABILITIES = {
    'requirements': 'project.list_requirements',
    'team members': 'project.list_team_members',
    'saved recommendations': 'matching.list_recommendations',
}


def simple_read_decision(request, visible, project_id):
    inputs = {}
    if match := SIMPLE_LIST.fullmatch(request):
        resource = match[1].lower()
        capability = LIST_CAPABILITIES[resource]
    elif match := PROJECT_READ.fullmatch(request):
        resource = match[1].lower()
        capability = PROJECT_LIST_CAPABILITIES[resource]
        if capability in visible and (type(project_id) is not int or project_id != int(match[2]) or project_id <= 0):
            return PlannerDecision(outcome='clarification', response='Which authorized project should I use?')
        inputs = {'project_id': project_id}
    else:
        return None
    if capability not in visible:
        return PlannerDecision(outcome='unsupported', response='This lookup is unavailable in your workspace.')
    if count_request(request):
        inputs['limit'] = 1
    return PlannerDecision(
        outcome='plan', response='I’ll look up the records in your workspace.',
        plan=ExecutionPlan(goal=request, tasks=[{
            'task_id': 'lookup', 'capability': capability, 'description': f'Look up {resource}.',
            'inputs': inputs,
        }]),
    )


def compact_json(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'))


@lru_cache(maxsize=128)
def capability_schema(input_schema):
    return input_schema.model_json_schema()


def capability_context(visible, request):
    # Every authorized operation remains selectable. Expand field types and enums
    # only for the handful whose names best match this turn.
    def words(value):
        return {word.removesuffix('s') for word in re.findall(r'[a-z]+', value.lower())}

    terms = words(request)
    ranked = sorted(
        visible, key=lambda name: len(words(name.partition('.')[2]) & terms), reverse=True,
    )
    detailed = {name for name in ranked[:8] if words(name.partition('.')[2]) & terms}
    entries = []
    for name, (_, cap) in visible.items():
        schema = capability_schema(cap.input_schema)
        required = set(schema.get('required', ()))
        inputs = {key: ('required' if key in required else 'optional')
                  for key in schema.get('properties', {})}
        if name in detailed:
            for key, field in schema.get('properties', {}).items():
                variants = field.get('anyOf', [field])
                kinds = [variant.get('type', 'object') for variant in variants]
                choices = next((variant['enum'] for variant in variants if 'enum' in variant), None)
                inputs[key] += ': ' + ('|'.join(map(str, choices)) if choices else '|'.join(kinds))
        entries.append({'name': name, 'inputs': inputs, 'output_fields': list(cap.output_schema.model_fields),
                        **({'approval': True} if cap.approval_required else {})})
    return entries


def planner_history(messages):
    remaining = 2400
    history = []
    for message in reversed(messages):
        if type(message) not in (HumanMessage, AIMessage) or not isinstance(message.content, str):
            continue
        content = message.content.encode()[:min(remaining, 600)].decode(errors='ignore')
        if content:
            history.append(type(message)(content=content))
            remaining -= len(content.encode())
        if not remaining:
            break
    return list(reversed(history))

PROJECT_CAPABILITIES = {
    'database.get_project',
    'database.create_project',
    'matching.rank',
}
PROJECT_ID_CAPABILITIES = {
    'database.get_project',
    'matching.rank',
    'matching.list_recommendations',
    'matching.update_recommendation_status',
    'matching.assign_project_member',
    'matching.remove_project_member',
    'project.list_requirements',
    'project.get_requirement',
    'project.list_team_members',
    'project.analyze_existing',
    'project.create_requirement',
    'project.update_requirement',
    'project.delete_requirement',
}
EXPLICIT_DEADLINE = re.compile(
    r'\b(?:deadline|due\s+date|due\s+by)\s*(?:(?:is|of)\s+|:\s*)?'
    r'(\d{4}-\d{2}-\d{2}|[A-Za-z]+\s+\d{1,2},?\s+\d{4})\b',
    re.IGNORECASE,
)
MATCHING_TERMS = re.compile(
    r'\b(?:recommend|match(?:ing)?|rank(?:ing)?)\b',
    re.IGNORECASE,
)
EMPLOYEE_TERMS = re.compile(r'\b(?:employees?|candidates?|team\s+members?)\b', re.IGNORECASE)
NEGATED_MATCHING = re.compile(
    r"\b(?:do\s+not|don't|never|avoid)\s+(?:recommend|match(?:ing)?|rank(?:ing)?)\b",
    re.IGNORECASE,
)


def _requested_deadline(request):
    matches = EXPLICIT_DEADLINE.findall(request)
    if not matches:
        return None, False
    dates = set()
    for value in matches:
        try:
            parsed = date.fromisoformat(value)
        except ValueError:
            parsed = None
            for format_string in ('%B %d, %Y', '%B %d %Y', '%b %d, %Y', '%b %d %Y'):
                try:
                    parsed = datetime.strptime(value, format_string).date()
                    break
                except ValueError:
                    continue
        if parsed is None:
            return None, True
        dates.add(parsed)
    if len(dates) != 1:
        return None, True
    return dates.pop(), False


def _requests_employee_matching(request):
    return (
        MATCHING_TERMS.search(request) is not None
        and EMPLOYEE_TERMS.search(request) is not None
        and NEGATED_MATCHING.search(request) is None
    )


CREATE_AND_MATCH = {'project.plan', 'database.create_project', 'matching.rank'}
CREATE_PROJECT_INTENT = re.compile(
    r'\b(?:create|plan|draft|start|build|design)\b[^.!?\n]{0,100}\bproject\b'
    r'|\bnew\s+project\b',
    re.IGNORECASE,
)
SAVE_RECOMMENDATIONS = re.compile(
    r'\b(?:save|persist|store)\b[^.!?\n]{0,80}\b(?:recommendations?|matches|rankings?)\b'
    r'|\b(?:recommendations?|matches|rankings?)\b[^.!?\n]{0,80}\b(?:save|persist|store)\b',
    re.IGNORECASE,
)
NO_SAVE = re.compile(r"\b(?:do\s+not|don't|never|without|avoid|no)\b[^.!?\n]{0,60}\b(?:save|saving|persist|write|creat\w*)\b", re.IGNORECASE)
DATE_REPLY = re.compile(r'\d{4}-\d{2}-\d{2}')
RANK_LOOKUP = re.compile(
    r'(?:please\s+)?(?:(?:can|could|would) you\s+)?(?:find|show(?: me)?|recommend|rank|match)\s+'
    r'(?:the\s+)?(?:(?:best|top)\s+)?(?:(?P<limit>[0-9]{1,3})\s+)?(?:employees|candidates|team members)'
    r'\s+for\s+(?:(?:my|the)\s+)?project(?:[\s#]+(?P<project>[^.!?;\n]{1,255}))?[.!?]*',
    re.I,
)
EMPLOYEE_RANKING = re.compile(
    r'(?:please\s+)?(?:(?:can|could|would) you\s+)?(?:(?:find|show(?: me)?|list|give me|rank)\s+)?'
    r'(?:the\s+)?(?:(?:top|best)\s+)?(?:(?P<limit>[0-9]{1,3})\s+)?(?:employees|team members)'
    r'(?:\s+(?:ranked\s+)?by\s+(?P<metric>performance(?: score)?|experience(?: years)?|completed projects))?[.!?]*',
    re.I,
)


def general_employee_ranking(request):
    return (EMPLOYEE_TERMS.search(request) is not None
            and re.search(r'\b(?:rank|top|best|highest)\b', request, re.I) is not None
            and re.search(r'\b(?:project|fit|match(?:es|ing)?|same|that|it)\b', request, re.I) is None)


def rank_lookup(request, visible, project_id):
    match = RANK_LOOKUP.fullmatch(request)
    if not match or re.search(
        r'\b(?:(?:and|then|also)\s+(?:show|list|rank|assign|save|create|send)|with|who|using|excluding)\b',
        match['project'] or '', re.I,
    ):
        return None
    if 'matching.rank' not in visible:
        return PlannerDecision(outcome='unsupported', response='Project matching is unavailable in your workspace.')
    inputs = {}
    if match['project']:
        inputs['project_id'] = match['project'].strip()
    elif project_id is not None:
        inputs['project_id'] = project_id
    if match['limit']:
        inputs['top_n'] = min(25, max(1, int(match['limit'])))
    return PlannerDecision(outcome='plan', response='I’ll rank employees for the project.',
                           plan=ExecutionPlan(goal=request, tasks=[{
                               'task_id': 'rank', 'capability': 'matching.rank',
                               'description': 'Rank company employees for the project.',
                               'inputs': inputs,
                           }]))


def employee_ranking(request, visible):
    match = EMPLOYEE_RANKING.fullmatch(request)
    if not match or not (match['metric'] or re.search(r'\b(?:top|best|rank)\b', request, re.I)):
        return None
    capability = 'database.list_employees'
    if capability not in visible:
        return PlannerDecision(outcome='unsupported', response='Employee rankings are unavailable in your workspace.')
    metric = (match['metric'] or 'performance').lower()
    order_by = 'completed_projects' if metric.startswith('completed') else (
        'experience_years' if metric.startswith('experience') else 'performance_score'
    )
    return PlannerDecision(outcome='plan', response='I’ll rank employees using their recorded company profile metrics.',
                           plan=ExecutionPlan(goal=request, tasks=[{
                               'task_id': 'employee_ranking', 'capability': capability,
                               'description': f"Rank employees by {order_by.replace('_', ' ')}.",
                               'inputs': {'order_by': order_by, 'limit': min(25, max(1, int(match['limit'] or 5)))},
                           }]))


def _create_and_match(request, visible):
    required = CREATE_AND_MATCH | (
        {'matching.save_recommendations'}
        if SAVE_RECOMMENDATIONS.search(request) else set()
    )
    return (required <= visible.keys() and CREATE_PROJECT_INTENT.search(request)
            and not NO_SAVE.search(request) and _requests_employee_matching(request))


def _workflow_plan(brief, *, save_recommendations=False):
    instruction = (
        'Draft the specification only. Saving and employee matching are separate workflow tasks. '
        'Use this user brief for requirements:\n'
    )
    draft_task = instruction + brief if len(instruction) + len(brief) <= 4000 else brief
    tasks = [
        {'task_id': 'draft', 'capability': 'project.plan', 'description': 'Draft the specification.',
         'inputs': {'task': draft_task}},
        {'task_id': 'save', 'capability': 'database.create_project', 'description': 'Save the approved project.',
         'depends_on': ['draft'], 'references': {'specification': {
             'task_id': 'draft', 'field': 'structured_output',
         }}},
        {'task_id': 'rank', 'capability': 'matching.rank', 'description': 'Rank employees for the new project.',
         'depends_on': ['save'], 'references': {'project_id': {
             'task_id': 'save', 'field': 'project_id',
         }}},
    ]
    if save_recommendations:
        tasks.append({
            'task_id': 'save_recommendations',
            'capability': 'matching.save_recommendations',
            'description': 'Save the verified ranking after human approval.',
            'depends_on': ['rank'],
            'references': {'ranking': {
                'task_id': 'rank', 'field': 'structured_output',
            }},
        })
    return ExecutionPlan.model_validate({
        'goal': 'Prepare the project specification, review creation, then rank employees.',
        'tasks': tasks,
    })


def _pending_context(state, request, visible):
    """Read only checkpoint-owned context, never assistant text or model deadlines."""
    pending = state.get('pending_request')
    if not pending or _create_and_match(request, visible):
        deadline, invalid = _requested_deadline(request)
        return request, request, deadline, invalid
    original = pending['request']
    saved = date.fromisoformat(pending['deadline']) if pending.get('deadline') else None
    supplied, invalid = _requested_deadline(request)
    if DATE_REPLY.fullmatch(request):
        supplied, invalid = _requested_deadline(f'deadline: {request}')
    if saved and supplied and saved != supplied:
        return original, original, saved, True
    replies = [*pending.get('replies', [])[-2:], request[:700]]
    effective = original if DATE_REPLY.fullmatch(request) else (
        original + '\nClarification replies: ' + ' | '.join(replies)
    )
    return original, effective, saved or supplied, invalid


def _bind_deadline_inputs(plan, deadline):
    value = deadline.isoformat() if deadline is not None else None
    tasks = []
    for task in plan.tasks:
        inputs = dict(task.inputs)
        references = dict(task.references)
        if task.capability == 'project.plan':
            inputs['explicit_deadline'] = value
            references.pop('explicit_deadline', None)
        elif task.capability == 'database.create_project':
            inputs['trusted_deadline'] = value
            references.pop('trusted_deadline', None)
        tasks.append(task.model_copy(update={'inputs': inputs, 'references': references}))
    return plan.model_copy(update={'tasks': tasks})


def planning_node(registry, limits, planner, *, execute_mock=False, capability_filter=None,
                  allow_approvals=False, use_previous_results=False, remember_request=False):
    def plan_turn(state, runtime):
        context = runtime.context
        if not isinstance(context, ExecutionContext):
            raise ValueError('Trusted execution context required.')
        request = state.get('request', '').strip()
        project_id = state.get('project_id')
        user_message = HumanMessage(content=request)
        error = None
        pending_update = None
        stage = 'request'
        metadata = {'phase': 2, 'mode': 'planning_only', 'model_responses': 0, 'invocations': 0}

        def failure(code, response):
            return (PlannerDecision(outcome='planning_error', response=response),
                    ExecutionError(code=code, message=response))

        def record_failure(code, category, exc=None):
            detail = {'stage': stage, 'code': code, 'category': category}
            if exc is not None:
                detail['exception_type'] = type(exc).__name__
            for key in ('provider', 'requested_model', 'model', 'structured_output_method',
                        'finish_reason', 'provider_status', 'input_tokens', 'output_tokens', 'total_tokens',
                        'plan_validation', 'request_size', 'same_payload_suppressed'):
                if key in metadata:
                    detail[key] = metadata[key]
            metadata['planner_diagnostic'] = detail
            logger.warning('Supervisor decision rejected: %s', json.dumps(detail, sort_keys=True))

        def configure_attempt(provider, model):
            metadata.update(provider=provider, requested_model=model,
                            structured_output_method=supervisor_structured_method(provider))

        if not request or len(request) > 4000:
            decision, error = failure('invalid_request', 'Provide a request of 1 to 4,000 characters.')
        elif conversational_intent(request) == 'greeting':
            decision = PlannerDecision(outcome='direct_response', response='Hello! How can I help with your workspace?')
            pending_update = state.get('pending_request')
        elif CAPABILITY_HELP.fullmatch(request):
            decision = PlannerDecision(
                outcome='direct_response',
                response='Ask me to look up workspace records, prepare a plan, or use a specialist available to you.',
            )
            pending_update = state.get('pending_request')
        elif remember_request and conversational_intent(request) == 'cancel':
            decision = PlannerDecision(outcome='direct_response', response='Pending request cleared.')
        else:
            visible = registry.visible(context, allow_approvals=allow_approvals)
            if capability_filter is not None:
                allowed = capability_filter(registry, context)
                visible = {name: item for name, item in visible.items() if name in allowed}
            pending = state.get('pending_request') if remember_request else None
            if is_new_request(request, pending):
                pending = None
            normalized = routing_text(request)
            original, effective, requested_deadline, invalid_deadline = _pending_context(
                {'pending_request': pending}, request, visible,
            )
            workflow = remember_request and _create_and_match(effective, visible)
            trusted_deadline = context.project_deadline
            def invoke(provider, model):
                configure_attempt(provider, model)
                payload = [message.content for message in messages]
                fingerprint = sha256(compact_json([context.company_id, context.user_id, provider,
                                                   model, payload]).encode()).hexdigest()
                cache_key = f'agentix:planner:413:{fingerprint}'
                metadata['request_size'] = {
                    'capability_count': len(visible),
                    'capability_bytes': len(compact_json(evidence['capabilities']).encode()),
                    'history_bytes': sum(len(message.content.encode()) for message in history),
                    'message_bytes': len(compact_json(payload).encode()),
                    'decision_tool_bytes': len(compact_json(convert_to_openai_tool(PlannerDecision)).encode()),
                }
                if cache.get(cache_key):
                    metadata['same_payload_suppressed'] = True
                    metadata['invocations'] -= 1
                    raise LLMProviderError(413)
                try:
                    return structured_llm(
                        get_llm(model, provider=provider, role='supervisor'),
                        PlannerDecision, include_raw=True,
                    ).invoke(messages)
                except PROVIDER_EXCEPTIONS as exc:
                    if provider_failure(exc)[0] == 413:
                        wire_request = getattr(exc, 'request', None)
                        if wire_request is not None:
                            metadata['request_size']['wire_bytes'] = len(wire_request.content)
                        cache.set(cache_key, True, timeout=60)
                    raise

            try:
                verified_ranking = None
                contextual = None
                draft = continue_draft(pending, request, visible, project_id)
                if remember_request:
                    contextual, verified_ranking = followup_decision(state, request, visible, context, project_id)
                if capability_filter is not None and (lookup := simple_read_decision(request, visible, project_id)
                                                      or simple_read_decision(normalized, visible, project_id)):
                    decision = lookup
                elif contextual is not None:
                    decision = contextual
                    if verified_ranking is not None:
                        metadata['checkpoint_ranking_save'] = True
                    if project_id is None and decision.plan:
                        project_id = decision.plan.tasks[-1].inputs.get('project_id')
                elif remember_request and (lookup := rank_lookup(request, visible, project_id)
                                           or rank_lookup(normalized, visible, project_id)
                                           or employee_ranking(normalized, visible)):
                    decision = lookup
                    original = request
                    requested_deadline, invalid_deadline = _requested_deadline(request)
                elif remember_request and (followup := research_followup(state, request, visible)):
                    decision = followup
                    metadata['checkpoint_research_followup'] = True
                elif draft is not None:
                    decision = draft
                    if decision.outcome == 'clarification':
                        pending_update = pending
                elif remember_request and ENTITY_SELECTION.fullmatch(request):
                    decision = PlannerDecision(outcome='direct_response', response='That selection is no longer active.')
                elif remember_request and (lookup := entity_lookup(request, visible)):
                    decision = lookup
                    original = request
                elif remember_request and pending and (lookup := rank_lookup(original, visible, project_id)):
                    decision = lookup
                elif workflow and (requested_deadline is None or invalid_deadline):
                    decision = PlannerDecision(
                        outcome='clarification',
                        response='Please provide one valid project deadline in YYYY-MM-DD format before saving and matching.',
                    )
                else:
                    evidence = {
                        'capabilities': capability_context(visible, effective),
                        'limits': {'max_tasks': limits.max_tasks, 'max_depth': limits.max_depth},
                        'project_id': project_id,
                        'trusted_project_deadline': context.project_deadline,
                        'explicit_request_deadline': requested_deadline.isoformat() if requested_deadline else None,
                        'project_requirements': compact_json(state.get('project_requirements', {}))[:1000],
                        'previous_results': [
                            {'task_id': item.task_id, 'capability': item.capability, 'status': item.status}
                            for item in list(state.get(
                                'previous_results' if execute_mock or use_previous_results else 'results', {}
                            ).values())[-20:]
                        ],
                    }
                    history_limit = settings.LLM_PLANNER_HISTORY_MESSAGES
                    recent_messages = state.get('messages', [])[-history_limit:] if history_limit else ()
                    history = planner_history(recent_messages)
                    messages = [
                        SystemMessage(content=PROMPT.read_text(encoding='utf-8')),
                        *history,
                        HumanMessage(content='Server-provided planning context as JSON:\n' + compact_json(evidence)),
                        HumanMessage(content=effective),
                    ]
                    stage = 'provider_request'
                    if planner is None and settings.SUPERVISOR_FALLBACK_ENABLED:
                        result = invoke_with_fallback(invoke, metadata)
                    else:
                        metadata['invocations'] = 1
                        if planner is None:
                            result = invoke(*resolve_llm_selection(role='supervisor'))
                        else:
                            result = planner.invoke(messages)
                    stage = 'response_envelope'
                    if not isinstance(result, dict):
                        raise TypeError('Expected a structured response envelope.')
                    raw = result.get('raw')
                    if isinstance(raw, AIMessage):
                        metadata['model_responses'] = 1
                        usage = raw.usage_metadata or {}
                        metadata.update({key: usage[key] for key in
                                         ('input_tokens', 'output_tokens', 'total_tokens') if type(usage.get(key)) is int and usage[key] >= 0})
                        model = raw.response_metadata.get('model_name') or raw.response_metadata.get('model')
                        if isinstance(model, str) and re.fullmatch(r'[A-Za-z0-9/_.:-]{1,120}', model):
                            metadata['model'] = model
                        finish_reason = raw.response_metadata.get('finish_reason')
                        if finish_reason in ('stop', 'length', 'content_filter', 'tool_calls', 'function_call'):
                            metadata['finish_reason'] = finish_reason
                    stage = 'structured_parse'
                    parsing_error = result.get('parsing_error')
                    validation = (parsing_error if isinstance(parsing_error, ValidationError)
                                  else getattr(parsing_error, '__cause__', None))
                    if isinstance(validation, ValidationError):
                        metadata['plan_validation'] = log_pydantic_validation_failure(
                            'planner_decision_schema', validation, error_code='invalid_model_output',
                        )
                    invalid_calls = isinstance(raw, AIMessage) and bool(raw.invalid_tool_calls)
                    multiple_calls = isinstance(raw, AIMessage) and len(raw.tool_calls) > 1
                    if invalid_calls or multiple_calls or parsing_error is not None or result.get('parsed') is None:
                        cause = getattr(parsing_error, '__cause__', None)
                        category = ('pydantic_validation' if isinstance(validation, ValidationError)
                                    else 'malformed_json' if isinstance(cause or parsing_error, json.JSONDecodeError)
                                    else 'malformed_tool_arguments' if invalid_calls
                                    else 'multiple_decisions' if multiple_calls
                                    else 'parser_error' if parsing_error is not None else 'missing_decision')
                        record_failure('invalid_model_output', category, parsing_error)
                        decision, error = failure('invalid_model_output', 'The planner returned an invalid decision.')
                    else:
                        stage = 'decision_validation'
                        parsed = result['parsed']
                        decision = PlannerDecision.model_validate(
                            parsed.model_dump() if isinstance(parsed, PlannerDecision) else parsed
                        )
                        if capability_filter is not None and decision.outcome == 'unsupported':
                            decision = PlannerDecision(
                                outcome='unsupported',
                                response='That request is unavailable through the authorized workspace tools.',
                            )
                    if (workflow and decision.outcome == 'clarification'
                            and re.search(r'\b(?:approv\w*|confirm\w*|deadline)\b',
                                          decision.response, re.IGNORECASE)):
                        decision = PlannerDecision(
                            outcome='plan', response='Prepared a workflow with approval before saving.',
                            plan=_workflow_plan(
                                effective if len(effective) <= 4000 else original,
                                save_recommendations=bool(
                                    SAVE_RECOMMENDATIONS.search(effective)
                                ),
                            ),
                        )
                    elif capability_filter is not None and decision.outcome in {'direct_response', 'clarification'}:
                        question = specific_question(decision.response) if decision.outcome == 'clarification' else None
                        if question:
                            decision = PlannerDecision(outcome='clarification', response=question)
                        else:
                            decision, error = failure('ungrounded_decision', 'I couldn’t identify an authorized action. Please name the operation and record you want.')
                if decision.plan is not None:
                    stage = 'plan_validation'
                    if (remember_request and general_employee_ranking(original)
                            and any(task.capability == 'matching.rank' for task in decision.plan.tasks)):
                        decision, error = failure(
                            'ranking_scope_mismatch',
                            'I couldn’t validate the general employee ranking. Specify a recorded metric such as performance or experience.',
                        )
                if decision.plan is not None:
                    plan = _bind_deadline_inputs(decision.plan, requested_deadline)
                    if remember_request:
                        plan, unresolved, resolved_projects = resolve_plan_entities(plan, visible, context)
                        if len(resolved_projects) == 1:
                            project_id, deadline = next(iter(resolved_projects.items()))
                            trusted_deadline = deadline.isoformat() if deadline else None
                        if unresolved:
                            task, field, choices = unresolved
                            pending_update = {
                                'draft': plan.model_dump(mode='json'), 'task_id': task.task_id, 'field': field,
                            }
                            if choices:
                                pending_update['entity_choices'] = {
                                    'token': token_hex(8), 'kind': ENTITIES[field][3], 'records': choices,
                                }
                            decision = PlannerDecision(
                                outcome='clarification',
                                response=(f"Which {ENTITIES[field][3]} did you mean? Choose a record."
                                          if choices else f"No matching {ENTITIES[field][3]} was found in your company. Try another name or ID."),
                            )
                    if decision.plan is None:
                        # An entity choice must be resolved before validation or dispatch.
                        raise EntityClarification
                    if capability_filter is not None:
                        if type(project_id) is int and project_id > 0:
                            plan = plan.model_copy(update={'tasks': [
                                task.model_copy(update={'inputs': {**task.inputs, 'project_id': project_id}})
                                if task.capability in PROJECT_ID_CAPABILITIES
                                and task.capability in visible and not visible[task.capability][1].approval_required
                                and 'project_id' not in task.inputs and 'project_id' not in task.references
                                else task for task in plan.tasks
                            ]})
                        decision = decision.model_copy(update={'response': 'I’ll run the validated workspace tasks.'})
                    decision = decision.model_copy(update={'plan': plan})
                    validate_plan(decision.plan, registry, context, limits, require_mock=False,
                                  allow_approvals=allow_approvals, verified_ranking=verified_ranking)
                    for task in decision.plan.tasks:
                        if task.capability in PROJECT_ID_CAPABILITIES and (
                            'project_id' not in task.references
                            and (
                                type(project_id) is not int or project_id <= 0
                                or task.inputs.get('project_id') != project_id
                            )
                        ):
                            if remember_request:
                                draft_tasks = [
                                    item.model_copy(update={'inputs': {
                                        key: value for key, value in item.inputs.items() if key != 'project_id'
                                    }}) if item.task_id == task.task_id else item for item in plan.tasks
                                ]
                                pending_update = {
                                    'draft': plan.model_copy(update={'tasks': draft_tasks}).model_dump(mode='json'),
                                    'task_id': task.task_id, 'field': 'project_id',
                                }
                            decision = PlannerDecision(
                                outcome='clarification',
                                response='Which authorized project should I use?',
                            )
                            break
                    if decision.outcome == 'plan':
                        capabilities = {task.capability for task in decision.plan.tasks}
                        creates_project = 'database.create_project' in capabilities
                        ranks_employees = 'matching.rank' in capabilities
                        requests_matching = (
                            ranks_employees or (
                                creates_project and _requests_employee_matching(effective)
                            )
                        )
                        if invalid_deadline and (creates_project or ranks_employees):
                            decision = PlannerDecision(
                                outcome='clarification',
                                response=(
                                    'Please provide one valid project deadline in YYYY-MM-DD '
                                    'format before I save the project or rank employees.'
                                ),
                            )
                        elif creates_project and requests_matching and requested_deadline is None:
                            decision = PlannerDecision(
                                outcome='clarification',
                                response=(
                                    'What is the project deadline? Please provide it as '
                                    'YYYY-MM-DD before I save the project or rank employees.'
                                ),
                            )
                        elif ranks_employees and not creates_project:
                            requested_text = (
                                requested_deadline.isoformat()
                                if requested_deadline is not None else None
                            )
                            if trusted_deadline is None:
                                decision = PlannerDecision(
                                    outcome='clarification',
                                    response=(
                                        'The selected project has no saved deadline. Update '
                                        'its deadline before requesting employee matching.'
                                    ),
                                )
                            elif requested_text and requested_text != trusted_deadline:
                                decision = PlannerDecision(
                                    outcome='clarification',
                                    response=(
                                        'The requested deadline differs from the selected '
                                        "project's saved deadline. Update the project before "
                                        'requesting employee matching.'
                                    ),
                                )
                elif decision.outcome == 'planning_error' and error is None:
                    decision, error = failure('model_planning_error', 'The planner could not produce a decision.')
            except EntityClarification:
                pass
            except PROVIDER_EXCEPTIONS as exc:
                status, category, _ = provider_failure(exc)
                metadata['provider_status'] = status
                code = 'rate_limited' if status == 429 else 'request_too_large' if status == 413 else 'provider_error'
                response = ('The planner is rate limited. Try again later.' if status == 429
                            else 'The planning request was too large. Try a shorter request or start a new conversation.' if status == 413
                            else 'The planning provider is unavailable.')
                record_failure(code, category, exc)
                decision, error = failure(code, response)
            except ImproperlyConfigured as exc:
                record_failure('provider_configuration', 'configuration_error', exc)
                decision, error = failure('provider_configuration', 'The planning provider is not configured.')
            except ValidationError as exc:
                metadata['plan_validation'] = log_pydantic_validation_failure(
                    'planner_decision_schema', exc, error_code='invalid_model_output',
                )
                record_failure('invalid_model_output', 'pydantic_validation', exc)
                decision, error = failure('invalid_model_output', 'The planner returned an invalid decision.')
            except OutputParserException as exc:
                stage = 'structured_parse'
                record_failure('invalid_model_output', 'parser_error', exc)
                decision, error = failure('invalid_model_output', 'The planner returned an invalid decision.')
            except (TypeError, AttributeError) as exc:
                category = 'invalid_envelope' if stage == 'response_envelope' else 'planner_internal_error'
                record_failure('invalid_model_output', category, exc)
                decision, error = failure('invalid_model_output', 'The planner returned an invalid decision.')
            except PlanValidationFailure as exc:
                metadata['plan_validation'] = exc.diagnostic
                omitted = missing_input(plan, exc.diagnostic) if remember_request else None
                if omitted:
                    task, field = omitted
                    pending_update = {'draft': plan.model_dump(mode='json'), 'task_id': task.task_id, 'field': field}
                    decision = PlannerDecision(outcome='clarification', response=clarification_question(task, field))
                else:
                    record_failure('invalid_plan', 'plan_validation', exc)
                    decision, error = failure('invalid_plan', 'The proposed plan did not pass validation.')
            except ValueError:
                decision, error = failure('invalid_plan', 'The proposed plan did not pass validation.')

            repeated = pending and (
                pending.get('question') == decision.response
                or ('draft' not in pending and not (pending_update or {}).get('draft'))
            )
            attempts = (pending.get('attempts', 0) + 1) if repeated else 0
            if (remember_request and decision.outcome == 'clarification' and attempts >= 3
                    and not (pending_update or {}).get('entity_choices') and not ENTITY_SELECTION.fullmatch(request)):
                decision = PlannerDecision(outcome='direct_response', response=(
                    f'{decision.response} Please include that information when restating the operation.'
                ))
                pending_update = None
            if remember_request and decision.outcome == 'clarification' and contextual is None:
                pending_update = {**(pending_update or {}), 'request': original, 'deadline': (
                    requested_deadline.isoformat() if requested_deadline else None
                ), 'question': decision.response, 'attempts': attempts,
                    'replies': [*(pending or {}).get('replies', [])[-2:], request[:700]] if pending else []}
            elif remember_request and error and pending:
                pending_update = pending

        return {
            **({'project_id': project_id} if remember_request else {}),
            **({'pending_request': pending_update} if remember_request else {}),
            'decision': decision, 'plan': decision.plan, 'errors': [error] if error else [],
            'final_response': decision.response, 'metadata': metadata,
            'user_id': context.user_id, 'company_id': context.company_id,
            'messages': ([] if error and error.code == 'request_too_large'
                         else [user_message] if execute_mock and decision.outcome == 'plan'
                         else [user_message, AIMessage(content=decision.response)]),
        }

    return plan_turn
