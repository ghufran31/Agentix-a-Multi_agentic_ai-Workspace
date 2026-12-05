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
from django.utils.crypto import salted_hmac
from langchain_core.exceptions import OutputParserException
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.utils.function_calling import convert_to_openai_tool
from pydantic import ValidationError
from projects.models import Project

from orchestrator.core.execution_context import ExecutionContext
from orchestrator.core.llm_factory import (
    LLMProviderError, get_llm, resolve_llm_selection, structured_llm, supervisor_structured_method,
)
from orchestrator.core.llm_usage import safe_finish_reason
from orchestrator.core.plan_schemas import ExecutionError, ExecutionPlan, PlannerDecision
from orchestrator.core.plan_validator import (
    PlanValidationFailure, log_pydantic_validation_failure,
    validate_plan,
)
from orchestrator.core.supervisor_routing import (
    PROVIDER_EXCEPTIONS, invoke_with_fallback, provider_failure,
)
from .matching_followups import bind_explicit_assignments, followup_decision
from .clarifications import ENTITY_SELECTION, clarification_question, continue_draft, missing_input, specific_question
from .entities import (
    ENTITIES, MAX_PROJECT_ID, EntityClarification, entity_lookup, mentioned_project_ids, resolve_plan_entities,
)
from .intent import classify_intent, conversational_intent, is_new_request, routing_text
from .response_intent import STAFFING, count_request, reuse_staffing_evidence
from .research_followups import research_followup, research_lookup

PROMPT = Path(__file__).resolve().parents[1] / 'prompts' / 'supervisor.md'
logger = logging.getLogger(__name__)
READ_ONLY_REQUEST = re.compile(
    r'\bread[- ]only(?=[.!?,;]|\s+(?:mode|access|operations?)\b|$)|'
    r'\b(?:do not|don\x27t|never)\s+(?:write|modify|change|save|persist)\s+'
    r'(?:anything|any\s+(?:data|records)|(?:the\s+)?(?:database|workspace))\b|'
    r'\bwithout\s+(?:writing|modifying|changing|saving)\s+(?:anything|(?:the\s+)?database)\b',
    re.I,
)
SAVE_FORBIDDEN = re.compile(r"\b(?:do not|don't|never|without)\s+(?:save|saving|persist|persisting)\b", re.I)


def _connect_references(plan):
    """Make explicit data flow part of the scheduling graph before validation."""
    return plan.model_copy(update={'tasks': [
        task.model_copy(update={'depends_on': [
            *task.depends_on,
            *dict.fromkeys(ref.task_id for ref in task.references.values()
                           if ref.task_id not in task.depends_on),
        ]}) if task.references else task for task in plan.tasks
    ]})


def _bind_existing_project_lookup(plan, project_id, visible):
    """Remove a second binding only when the read already has the trusted target."""
    if type(project_id) is not int or project_id <= 0:
        return plan, False
    tasks = {task.task_id: task for task in plan.tasks}
    if any(task.capability == 'database.create_project' for task in plan.tasks):
        return plan, False
    updated = []
    repaired = False
    for task in plan.tasks:
        ref = task.references.get('project_id')
        source = tasks.get(ref.task_id) if ref else None
        if (task.capability not in PROJECT_ID_CAPABILITIES or task.capability not in visible
                or visible[task.capability][1].approval_required
                or task.inputs.get('project_id') != project_id
                or source is None or source.capability not in visible or visible[source.capability][1].approval_required):
            updated.append(task)
            continue
        source_id = source.inputs.get('project_id')
        source_ref = source.references.get('project_id')
        circular = source_ref is not None and source_ref.task_id == task.task_id
        declares_project_id = ref.field == 'project_id' and 'project_id' in (
            visible[source.capability][1].output_schema.model_fields
        )
        if (source_id not in (None, project_id) or source_ref and not circular
                or (source_id is None and (task.capability != 'database.get_project'
                                           or declares_project_id and not circular))):
            updated.append(task)
            continue
        remaining = {key: value for key, value in task.references.items() if key != 'project_id'}
        repaired = True
        updated.append(task.model_copy(update={
            'references': remaining,
            'depends_on': [
                key for key in task.depends_on
                if key != source.task_id or any(ref.task_id == key for ref in remaining.values())
            ],
        }))
    return (plan.model_copy(update={'tasks': updated}), True) if repaired else (plan, False)
SIMPLE_LIST = re.compile(
    r'(?:please\s+)?(?:list|show(?: me)?|give me|display|count|how many|'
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
PROJECT_DETAIL_LIST = re.compile(
    r'(?:please\s+)?(?:(?:can|could|would) you\s+)?'
    r'(?:list|show(?:\s+me)?|display|view|get|retrieve|'
    r'give me(?:\s+(?:a\s+)?list of)?|(?:provide|send)\s+(?:me\s+)?(?:a\s+)?list of)\s+'
    r'(?:(?:all|my|our|the)\s+){0,2}projects?\b(?P<tail>.*)',
    re.I,
)
PROJECT_DETAIL_FIELDS = re.compile(
    r'\b(?:descriptions?|statuses?|priorit(?:y|ies)|deadlines?|due\s+dates?)\b',
    re.I,
)
PROJECT_DETAIL_MUTATIONS = re.compile(
    r'\b(?:create|update|delete|modify|change|set|edit|assign|rank|match|plan|analy[sz]e)\b',
    re.I,
)
ACTIVE_PROJECTS = re.compile(
    r'(?:please\s+)?(?:list|show(?: me)?|display|count|how many|give me (?:a list of|the number of))\s+'
    r'(?:(?:all|our|my|the)\s+){0,2}'
    r'(?:(?:active|ongoing|in[-_ ]progress)\s+projects|projects\s+(?:that are|with (?:an? )?status of)\s+'
    r'(?:active|ongoing|in[-_ ]progress))'
    r'(?:\s+(?:do we have|are there|in (?:our|my|the) company))?[.!?]*',
    re.I,
)
EMPLOYEE_SKILL_SEARCH = re.compile(
    r'(?:please\s+)?(?:(?:list|find|show(?: me)?|count|how many|which|what)\s+'
    r'(?:(?:our|my|the)\s+)?(?:employees|staff|team members)\s+'
    r'(?:(?:who|that)\s+(?:know|have)\s+|(?:know|have|with|(?:are )?skilled in)\s+)|'
    r'who\s+(?:knows|has)\s+)(?P<skill>[^;!?\n]{1,150}?)(?:\s+skills?)?[.!?]*$',
    re.I,
)


def _simple_read_variants(request):
    normalized = routing_text(request).strip()
    normalized = re.sub(
        r'^(?:(?:please|kindly)\s+)?(?:(?:could|can|would|will)\s+you(?:\s+please)?|'
        r'i\s+(?:need|want)(?:\s+(?:(?:you\s+)?to))?|'
        r'i(?:\s+would|\'d)\s+like(?:\s+(?:(?:you\s+)?to))?)\s+',
        '', normalized, flags=re.I,
    )
    normalized = re.sub(r'^(?:see|view)\b', 'show', normalized, flags=re.I)
    variants = [request, routing_text(request), normalized]
    query = re.sub(r'^how many\b', 'count', normalized, flags=re.I)
    query = re.sub(r'^(?:what|which)\b', 'list', query, flags=re.I)
    query = re.sub(
        r'\s+(?:do (?:we|i) have|does (?:the|my|our) company have|are there|'
        r'are available|are in (?:my|our|the) company|in (?:my|our|the) company)[.!?]*$',
        '', query, flags=re.I,
    )
    variants.append(query)
    return tuple(dict.fromkeys(value.strip() for value in variants if value.strip()))


def simple_read_decision(request, visible, project_id):
    inputs = {}
    resource = capability = None
    candidates = _simple_read_variants(request)
    for candidate in candidates:
        if skill_match := EMPLOYEE_SKILL_SEARCH.fullmatch(candidate):
            skill = skill_match['skill'].strip().strip('"\'').strip()
            if skill and not re.search(
                r',|^(?:how|why|where|when|what)\b|\b(?:and|or|not|without|available|in our|for project)\b',
                skill, re.I,
            ):
                resource, capability = 'employees with that skill', 'database.list_employees'
                inputs = {'skill': skill}
                break
        if ACTIVE_PROJECTS.fullmatch(candidate):
            resource, capability = 'active projects', 'database.list_projects'
            inputs = {'status': 'active'}
            break
        detail_match = PROJECT_DETAIL_LIST.fullmatch(candidate)
        if (detail_match and PROJECT_DETAIL_FIELDS.search(detail_match['tail'])
                and not PROJECT_DETAIL_MUTATIONS.search(detail_match['tail'])):
            resource = 'projects'
            capability = 'database.list_projects'
            break
        if match := SIMPLE_LIST.fullmatch(candidate):
            resource = match[1].lower()
            capability = LIST_CAPABILITIES[resource]
            break
        if match := PROJECT_READ.fullmatch(candidate):
            resource = match[1].lower()
            capability = PROJECT_LIST_CAPABILITIES[resource]
            if capability in visible and (
                type(project_id) is not int or project_id != int(match[2]) or project_id <= 0
            ):
                return PlannerDecision(outcome='clarification', response='Which authorized project should I use?')
            inputs = {'project_id': project_id}
            break
    if capability is None:
        return None
    if capability not in visible:
        return PlannerDecision(outcome='unsupported', response='This lookup is unavailable in your workspace.')
    if count_request(request) or any(count_request(candidate) for candidate in candidates):
        inputs['limit'] = 1
    return PlannerDecision(
        outcome='plan', response='I’ll look up the records in your workspace.',
        plan=ExecutionPlan(goal=request, tasks=[{
            'task_id': 'lookup', 'capability': capability, 'description': f'Look up {resource}.',
            'inputs': inputs,
        }]),
    )


def capability_inventory_response(visible):
    groups = {}
    for name, (agent, capability) in visible.items():
        group = groups.setdefault(agent.identifier, {'agent': agent, 'operations': []})
        group['operations'].append(name.partition('.')[2].replace('_', ' '))
    if not groups:
        return 'No company workspace operations are available with your current permissions.'

    lines = ['For your company, I can help with these currently available capabilities:']
    for group in groups.values():
        agent = group['agent']
        operations = group['operations']
        examples = ', '.join(operations[:3])
        more = len(operations) - min(len(operations), 3)
        if more:
            examples += f', and {more} more'
        lines.append(f'- {agent.name}: {agent.description} (for example: {examples}).')
    if any(capability.approval_required for _, capability in visible.values()):
        lines.append('Some changes require approval before execution.')
    return '\n'.join(lines)


def compact_json(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'))


@lru_cache(maxsize=128)
def capability_schema(input_schema):
    return input_schema.model_json_schema()


def capability_words(value):
    return {word.removesuffix('s') for word in re.findall(r'[a-z]+', value.lower())}


def detailed_capabilities(visible, request):
    terms = capability_words(request)
    synonyms = {
        'specification': {'plan', 'project'}, 'research': {'search', 'research'},
        'staffing': {'rank', 'recommendation', 'matching'}, 'workload': {'profile', 'employee'},
        'document': {'rag', 'answer'}, 'mail': {'gmail', 'message'},
    }
    for term in terms & synonyms.keys():
        terms.update(synonyms[term])
    weights = {
        name: 3 * len(capability_words(name.partition('.')[2]) & terms)
        + len(capability_words(name.partition('.')[0]) & terms)
        for name in visible
    }
    ranked = sorted(weights, key=weights.__getitem__, reverse=True)
    staffing = ('database.get_project', 'project.list_requirements', 'project.list_team_members', 'matching.rank')
    relevant = [name for name in staffing if name in visible] if STAFFING.search(request) else []
    candidates = list(dict.fromkeys([*relevant, *(name for name in ranked if weights[name])]))[:10]
    for consumer, producer in (
        ('database.create_project', 'project.plan'),
        ('matching.save_recommendations', 'matching.rank'),
    ):
        if consumer in candidates and producer in visible and producer not in candidates:
            relevant.extend((producer, consumer))
    candidates = list(dict.fromkeys([*relevant, *candidates]))[:10]
    return set(candidates)

def capability_context(visible, request):
    detailed = detailed_capabilities(visible, request)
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
                description = '|'.join(map(str, choices)) if choices else '|'.join(kinds)
                constraints = []
                for constraint in (
                    'minimum', 'maximum', 'exclusiveMinimum', 'exclusiveMaximum',
                    'minLength', 'maxLength', 'minItems', 'maxItems',
                    'minProperties', 'maxProperties',
                ):
                    value = next((variant[constraint] for variant in variants
                                  if type(variant.get(constraint)) in (int, float)), None)
                    if value is not None:
                        constraints.append(f'{constraint}={value}')
                pattern = next((variant.get('pattern') for variant in variants
                                if isinstance(variant.get('pattern'), str)
                                and len(variant['pattern']) <= 80), None)
                if pattern:
                    constraints.append(f'pattern={pattern}')
                if constraints:
                    description += ' [' + ', '.join(constraints) + ']'
                inputs[key] += ': ' + description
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


@lru_cache(maxsize=1)
def system_prompt():
    return PROMPT.read_text(encoding='utf-8')


@lru_cache(maxsize=1)
def decision_tool_bytes():
    return len(compact_json(convert_to_openai_tool(PlannerDecision)).encode())


def invalid_structured_decision(result):
    if not isinstance(result, dict) or result.get('parsing_error') is not None:
        return True
    raw = result.get('raw')
    if isinstance(raw, AIMessage) and (
        safe_finish_reason(raw.response_metadata.get('finish_reason')) == 'length'
        or raw.invalid_tool_calls or len(raw.tool_calls) > 1
    ):
        return True
    parsed = result.get('parsed')
    try:
        PlannerDecision.model_validate(parsed.model_dump() if isinstance(parsed, PlannerDecision) else parsed)
    except ValidationError:
        return True
    return False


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
EMPLOYEE_TERMS = re.compile(r'\b(?:employees?|candidates?|staff|team\s+members?)\b', re.IGNORECASE)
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
    r'(?:the\s+)?(?:(?:best|top)\s+)?(?:(?P<limit>[0-9]{1,3})\s+)?'
    r'(?:(?:most suitable|best suited|best matching|suitable)\s+)?(?:employees|candidates|team members)'
    r'\s+for\s+(?:(?:my|the|this)\s+)?(?:project(?:[\s#]+(?P<project>[^.!?;\n]{1,255}))?'
    r'|(?P<project_title>[^.!?;\n]{1,255}?)\s+project)[.!?]*',
    re.I,
)
EMPLOYEE_RANKING = re.compile(
    r'(?:please\s+)?(?:(?:can|could|would) you\s+)?'
    r'(?:(?:who are|which are|find|show(?: me)?|list|give me|rank)\s+)?'
    r'(?:(?:the|my|our)\s+)?'
    r'(?:(?P<descriptor>top(?:[-\s]+performing)?|best(?:[-\s]+performing)?|'
    r'highest[-\s]+performing|most\s+experienced)\s+)?'
    r'(?:(?P<limit>[0-9]{1,3})\s+)?(?:employees|team members|staff)\b'
    r'(?P<tail>.*?)[.!?\s]*',
    re.I,
)
RANKING_METRIC_CLAUSE = re.compile(
    r'\b(?:based\s+on|according\s+to|ranked\s+by|sorted\s+by|ordered\s+by|by|using|with|having)\s+'
    r'(?:(?:their|the|recorded|employees?\'s)\s+)?'
    r'(?:(?:highest|top|best)\s+)?'
    r'(?P<metric>performance(?:\s+scores?)?|scores?|experience(?:\s+years?)?|'
    r'years?\s+of\s+experience|completed\s+projects?|project\s+completions?)\b',
    re.I,
)
RANKING_DEPARTMENT = re.compile(
    r'\b(?:(?:based|located)\s+in|in|within|from)\s+(?P<department>.+?)\s*$',
    re.I,
)


def general_employee_ranking(request):
    return (EMPLOYEE_TERMS.search(request) is not None
            and re.search(r'\b(?:rank|top|best|highest)\b', request, re.I) is not None
            and re.search(r'\b(?:project|fit|match(?:es|ing)?|same|that|it)\b', request, re.I) is None)


def _employee_ranking_filters(tail):
    metric_match = RANKING_METRIC_CLAUSE.search(tail)
    metric = metric_match['metric'] if metric_match else None
    remaining = RANKING_METRIC_CLAUSE.sub(' ', tail)
    department_match = RANKING_DEPARTMENT.search(remaining)
    if department_match:
        prefix = remaining[:department_match.start()].strip(' \t,.;:&')
        if prefix.lower() not in {'', 'and', 'then', 'also'}:
            return None
        department = department_match['department'].strip(' \t,.;:&')
        department = re.sub(r'\s+(?:and|then|also)$', '', department, flags=re.I).strip()
        department = re.sub(r'^(?:the|my|our|this)\s+', '', department, flags=re.I)
        department = re.sub(r'^(?:named|called)\s+', '', department, flags=re.I)
        department = re.sub(
            r'^(?:departments?|dept\.?)\s+(?=(?:id\b|#?\d+\b))',
            '', department, flags=re.I,
        )
        department = re.sub(r'\s+(?:departments?|dept\.?)$', '', department, flags=re.I).strip()
        if re.fullmatch(r'(?:company|workspace|organization|business)', department, re.I):
            department = ''
        return metric, department or None
    if remaining.strip(' \t,.;:&').lower() not in {'', 'and', 'then', 'also'}:
        return None
    return metric, None


def rank_lookup(request, visible, project_id):
    match = RANK_LOOKUP.fullmatch(request)
    if not match:
        return None
    project = match['project'] or match['project_title']
    if re.search(
        r'\b(?:(?:and|then|also)\s+(?:show|list|rank|assign|save|create|send)|with|who|using|excluding)\b',
        project or '', re.I,
    ):
        return None
    if 'matching.rank' not in visible:
        return PlannerDecision(outcome='unsupported', response='Project matching is unavailable in your workspace.')
    inputs = {}
    if project:
        inputs['project_id'] = project.strip()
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


PROJECT_COMPARISON = re.compile(
    r'(?:please\s+)?compare\s+projects?\s+(?:ids?\s*)?\#?\d+'
    r'(?:\s*(?:,\s*(?:and\s+)?|and\s+|versus\s+|vs\.?\s+)'
    r'(?:project\s+)?\#?\d+)+[.!?\s]*', re.I,
)
STAFFING_REVIEW = re.compile(
    r'(?:please\s+)?analy[sz]e\s+(?:the\s+)?staffing risks?\s+for\s+'
    r'(?:project\s+(?:id\s+)?\#?(?P<id>\d+)|the\s+(?P<name>[^,;.!?]{1,120})\s+project)'
    r'(?:,\s*compare (?:candidate )?workloads?(?:\s+and|,\s*and))?'
    r'(?:\s+and\s+|\s+)recommend\s+(?:suitable\s+)?(?:employees|candidates)[.!?\s]*', re.I,
)


def predictable_project_decision(request, visible, limits):
    """Build read-only plans for requests with an explicit, bounded scope."""
    if len(request) > 4000:
        return None
    staffing = STAFFING_REVIEW.fullmatch(request)
    if staffing:
        target = staffing['id'] or staffing['name'].strip()
        capabilities = ('database.get_project', 'project.list_requirements',
                        'project.list_team_members', 'matching.rank')
        steps = [(capability, target) for capability in capabilities]
    elif PROJECT_COMPARISON.fullmatch(request):
        targets = list(dict.fromkeys(re.findall(r'\d+', request)))
        if len(targets) < 2:
            return None
        steps = [('database.get_project', target) for target in targets]
    else:
        return None
    if len(steps) > limits.max_tasks or any(capability not in visible for capability, _ in steps):
        return None
    return PlannerDecision(outcome='plan', response='I’ll review the requested project records.',
                           plan=ExecutionPlan(goal=request, tasks=[
                               {'task_id': f'project_step_{index}', 'capability': capability,
                                'description': capability.split('.')[1].replace('_', ' ').capitalize(),
                                'inputs': {'project_id': target}}
                               for index, (capability, target) in enumerate(steps, start=1)
                           ]))


def employee_ranking(request, visible):
    match = EMPLOYEE_RANKING.fullmatch(request)
    if not match:
        return None
    filters = _employee_ranking_filters(match['tail'])
    if (filters is None
            or not (filters[0] or match['descriptor']
                    or re.search(r'\b(?:top|best|rank)\b', request, re.I))
            or re.search(r'\b(?:project|fit|match(?:es|ing)?|same|that|it)\b', request, re.I)):
        return None
    capability = 'database.list_employees'
    if capability not in visible:
        return PlannerDecision(outcome='unsupported', response='Employee rankings are unavailable in your workspace.')
    metric = (filters[0] or ('experience' if match['descriptor'] and
                             match['descriptor'].lower().startswith('most experienced')
                             else 'performance')).lower()
    if 'experience' in metric or 'year' in metric:
        order_by = 'experience_years'
    elif 'completed' in metric or 'completion' in metric:
        order_by = 'completed_projects'
    else:
        order_by = 'performance_score'
    department = filters[1]
    inputs = {
        'order_by': order_by,
        'limit': min(25, max(1, int(match['limit'] or 5))),
    }
    if department:
        inputs['department_id'] = department
    return PlannerDecision(outcome='plan', response='I’ll rank employees using their recorded company profile metrics.',
                           plan=ExecutionPlan(goal=request, tasks=[{
                               'task_id': 'employee_ranking', 'capability': capability,
                               'description': f"Rank employees by {order_by.replace('_', ' ')}.",
                               'inputs': inputs,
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
                        'response_provider', 'finish_reason', 'provider_status',
                        'input_tokens', 'output_tokens', 'total_tokens',
                        'plan_validation', 'request_size', 'same_payload_suppressed', 'structured_fallback'):
                if key in metadata:
                    detail[key] = metadata[key]
            metadata['planner_diagnostic'] = detail
            logger.warning('Supervisor decision rejected: %s', json.dumps(detail, sort_keys=True))

        def configure_attempt(provider, model):
            metadata.update(provider=provider, requested_model=model,
                            structured_output_method=supervisor_structured_method(provider))

        if not request or len(request) > 4000:
            decision, error = failure('invalid_request', 'Provide a request of 1 to 4,000 characters.')
        elif classify_intent(request) == 'general_conversation':
            pending = state.get('pending_request')
            social = conversational_intent(request) == 'social'
            if remember_request and pending and social:
                acknowledgements = pending.get('acknowledgements', 0) + 1
                if acknowledgements >= 3:
                    decision = PlannerDecision(
                        outcome='direct_response',
                        response=(
                            'I cleared the pending request because it still needs a required detail. '
                            'Include that information when you restate the operation.'
                        ),
                    )
                    pending_update = None
                else:
                    question = pending.get('question')
                    response = (
                        f'I still need that detail to continue: {question}'
                        if question else 'I still need the requested detail to continue.'
                    )
                    if pending.get('entity_choices'):
                        response = 'Please select one of the listed records to continue.'
                    pending_update = {**pending, 'acknowledgements': acknowledgements}
                    decision = PlannerDecision(outcome='direct_response', response=response)
            else:
                response = (
                    'Hello! How can I help with your company workspace?'
                    if conversational_intent(request) == 'greeting'
                    else "I'm here and ready to help with your company workspace."
                )
                decision = PlannerDecision(outcome='direct_response', response=response)
                pending_update = (
                    {**pending, 'acknowledgements': 0}
                    if remember_request and pending else pending
                )
            metadata['intent'] = 'general_conversation'
        elif classify_intent(request) == 'capability_question':
            visible = registry.visible(context, allow_approvals=allow_approvals)
            if capability_filter is not None:
                allowed = capability_filter(registry, context)
                visible = {name: item for name, item in visible.items() if name in allowed}
            decision = PlannerDecision(outcome='direct_response',
                                       response=capability_inventory_response(visible))
            pending = state.get('pending_request')
            pending_update = None if is_new_request(request, pending) else pending
            metadata['intent'] = 'capability_question'
        elif remember_request and conversational_intent(request) == 'cancel':
            decision = PlannerDecision(outcome='direct_response', response='Pending request cleared.')
            metadata['intent'] = 'cancel'
        else:
            visible = registry.visible(context, allow_approvals=allow_approvals)
            if capability_filter is not None:
                allowed = capability_filter(registry, context)
                visible = {name: item for name, item in visible.items() if name in allowed}
            intent = classify_intent(
                request,
                capability_names=visible,
                has_context=bool(
                    state.get('messages') or state.get('recent_results')
                    or state.get('pending_request')
                ),
            )
            metadata['intent'] = intent
            pending = state.get('pending_request') if remember_request else None
            if is_new_request(request, pending, capability_names=visible):
                pending = None
            normalized = routing_text(request)
            original, effective, requested_deadline, invalid_deadline = _pending_context(
                {'pending_request': pending}, request, visible,
            )
            read_only = bool(READ_ONLY_REQUEST.search(effective))
            save_forbidden = bool(SAVE_FORBIDDEN.search(effective))
            workflow = remember_request and not read_only and _create_and_match(effective, visible)
            trusted_deadline = context.project_deadline
            def invoke(provider, model, *, single_model=False):
                configure_attempt(provider, model)
                payload = [message.content for message in messages]
                fingerprint = sha256(compact_json([context.company_id, context.user_id, provider,
                                                   model, payload]).encode()).hexdigest()
                cache_key = f'agentix:planner:413:{fingerprint}'
                if cache.get(cache_key):
                    metadata['same_payload_suppressed'] = True
                    metadata['invocations'] -= 1
                    raise LLMProviderError(413)
                try:
                    llm = get_llm(model, provider=provider, role='supervisor')
                    if single_model:
                        llm = llm.model_copy(update={
                            'independent_fallback': False,
                            'model_kwargs': {key: value for key, value in llm.model_kwargs.items() if key != 'models'},
                        })
                    thread_id = state.get('thread_id')
                    if provider == 'openrouter' and thread_id and not model.startswith('openrouter/'):
                        session_id = salted_hmac(
                            'agentix-supervisor-cache', f'{context.company_id}:{context.user_id}:{thread_id}',
                        ).hexdigest()
                        llm = llm.model_copy(update={'session_id': session_id})
                    return structured_llm(
                        llm, PlannerDecision, include_raw=True,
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
                failed_followup = (
                    remember_request and pending is None and state.get('last_workflow_failed')
                    and intent == 'contextual_followup' and not mentioned_project_ids(request)
                )
                if remember_request and not failed_followup:
                    contextual, verified_ranking = followup_decision(state, request, visible, context, project_id)
                if failed_followup:
                    decision = PlannerDecision(outcome='direct_response', response=(
                        'The previous workflow did not complete, so there are no verified results for this follow-up. '
                        'Submit the original request again to get a fresh result.'
                    ))
                elif capability_filter is not None and (lookup := simple_read_decision(request, visible, project_id)
                                                      or simple_read_decision(normalized, visible, project_id)):
                    decision = lookup
                elif contextual is not None:
                    decision = contextual
                    if verified_ranking is not None:
                        metadata['checkpoint_ranking_save'] = True
                    if project_id is None and decision.plan:
                        project_id = decision.plan.tasks[-1].inputs.get('project_id')
                elif remember_request and pending is None and (lookup := predictable_project_decision(original, visible, limits)):
                    decision = lookup
                elif remember_request and (lookup := rank_lookup(request, visible, project_id)
                                           or rank_lookup(normalized, visible, project_id)
                                           or employee_ranking(normalized, visible)):
                    decision = lookup
                    original = request
                    requested_deadline, invalid_deadline = _requested_deadline(request)
                elif remember_request and (followup := research_followup(state, request, visible)):
                    decision = followup
                    metadata['checkpoint_research_followup'] = True
                elif remember_request and (lookup := research_lookup(request, normalized, visible)):
                    decision = lookup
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
                        'company_id': context.company_id,
                        'intent': intent,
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
                        SystemMessage(content=system_prompt()), *history,
                        HumanMessage(content='Server-provided planning context as JSON:\n' + compact_json(evidence)),
                        HumanMessage(content=effective),
                    ]
                    encoded = len(compact_json([msg.content for msg in messages]).encode())
                    tool_bytes = decision_tool_bytes()
                    metadata['request_size'] = {
                        'capability_count': len(evidence['capabilities']),
                        'capability_bytes': len(compact_json(evidence['capabilities']).encode()),
                        'history_bytes': sum(len(message.content.encode()) for message in history),
                        'message_bytes': encoded, 'decision_tool_bytes': tool_bytes,
                        'estimated_input_tokens': (encoded + tool_bytes + 3) // 4,
                    }
                    stage = 'provider_request'
                    if planner is None and settings.SUPERVISOR_FALLBACK_ENABLED:
                        result = invoke_with_fallback(invoke, metadata)
                    else:
                        metadata['invocations'] += 1
                        result = invoke(*resolve_llm_selection(role='supervisor')) if planner is None else planner.invoke(messages)
                    fallback = settings.SUPERVISOR_OPENROUTER_DECISION_FALLBACK_MODEL
                    raw = result.get('raw') if isinstance(result, dict) else None
                    response_meta = raw.response_metadata if isinstance(raw, AIMessage) else {}
                    requested_model = metadata.get('requested_model')
                    parsed = result.get('parsed') if isinstance(result, dict) else None
                    if isinstance(parsed, dict):
                        parsed = PlannerDecision.model_validate(parsed) if not invalid_structured_decision(result) else None
                    needs_grounded_plan = (
                        capability_filter is not None and isinstance(parsed, PlannerDecision)
                        and (parsed.outcome == 'direct_response' or (
                            parsed.outcome == 'clarification' and not specific_question(parsed.response)
                        ))
                    )
                    if (planner is None and metadata.get('provider') == 'openrouter'
                            and metadata['invocations'] == 1
                            and re.fullmatch(r'(?!openrouter/)[\w.-]+/[\w.:-]+', fallback, re.ASCII)
                            and fallback not in (requested_model, response_meta.get('model_name'), response_meta.get('model'))
                            and response_meta.get('agentix_provider', 'openrouter') == 'openrouter'
                            and (invalid_structured_decision(result) or needs_grounded_plan)):
                        metadata['structured_fallback'] = {
                            'model': fallback, 'initial_finish_reason': safe_finish_reason(response_meta.get('finish_reason')),
                            'reason': 'ungrounded_decision' if needs_grounded_plan else 'invalid_model_output',
                        }
                        metadata['invocations'] += 1
                        try:
                            result = invoke('openrouter', fallback, single_model=True)
                        except PROVIDER_EXCEPTIONS as exc:
                            status, category, _ = provider_failure(exc)
                            metadata['structured_fallback'].update(status=category, provider_status=status)
                            configure_attempt('openrouter', requested_model)
                        else:
                            metadata['structured_fallback']['status'] = 'response_received'
                    stage = 'response_envelope'
                    if not isinstance(result, dict):
                        raise TypeError('Expected a structured response envelope.')
                    raw = result.get('raw')
                    if isinstance(raw, AIMessage):
                        metadata['model_responses'] = 1
                        usage = raw.usage_metadata or {}
                        metadata.update({key: usage[key] for key in
                                         ('input_tokens', 'output_tokens', 'total_tokens') if type(usage.get(key)) is int and usage[key] >= 0})
                        response_metadata = raw.response_metadata or {}
                        response_provider = response_metadata.get('agentix_provider')
                        if response_provider in {'groq', 'gemini', 'openrouter', 'cerebras'}:
                            metadata['response_provider'] = response_provider
                        model = response_metadata.get('model_name') or response_metadata.get('model')
                        if isinstance(model, str) and re.fullmatch(r'[A-Za-z0-9/_.:-]{1,120}', model):
                            metadata['model'] = model
                        finish_reason = safe_finish_reason(response_metadata.get('finish_reason'))
                        if finish_reason:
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
                    truncated = metadata.get('finish_reason') == 'length'
                    if truncated or invalid_calls or multiple_calls or parsing_error is not None or result.get('parsed') is None:
                        cause = getattr(parsing_error, '__cause__', None)
                        category = ('truncated_decision' if truncated
                                    else 'pydantic_validation' if isinstance(validation, ValidationError)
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
                            stage = 'decision_grounding'
                            record_failure('ungrounded_decision', 'no_grounded_authorized_action')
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
                        plan = reuse_staffing_evidence(plan, original)
                    if any(
                        (read_only and task.capability in visible and visible[task.capability][1].approval_required)
                        or (save_forbidden and task.capability in {
                            'database.create_project', 'matching.save_recommendations',
                        })
                        for task in plan.tasks
                    ):
                        decision, error = failure(
                            'read_only_conflict',
                            'The proposed workflow conflicts with your instructions about changes. No tasks were run.',
                        )
                        raise EntityClarification
                    resolved_projects = {}
                    if remember_request:
                        plan, unresolved, resolved_projects = resolve_plan_entities(plan, visible, context)
                        explicit_ids = mentioned_project_ids(original, allow_plural=True)
                        requested_ids = {pk for pk in explicit_ids if pk is not None and 0 < pk <= MAX_PROJECT_ID}
                        planned_ids = {task.inputs.get('project_id') for task in plan.tasks
                                       if type(task.inputs.get('project_id')) is int}
                        if len(explicit_ids) == len(requested_ids) > 1 and requested_ids <= planned_ids:
                            authorized = dict(Project.objects.filter(
                                company_id=context.company_id, pk__in=requested_ids,
                            ).values_list('pk', 'deadline'))
                            if authorized.keys() == requested_ids:
                                resolved_projects.update(authorized)
                        if len(resolved_projects) == 1:
                            project_id, deadline = next(iter(resolved_projects.items()))
                            trusted_deadline = deadline.isoformat() if deadline else None
                        elif len(resolved_projects) > 1:
                            project_id = None
                        if unresolved is None:
                            plan, repaired = _bind_existing_project_lookup(plan, project_id, visible)
                            if repaired:
                                metadata['project_binding_repaired'] = True
                        plan = _connect_references(plan)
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
                    if remember_request:
                        plan, assignment_decision = bind_explicit_assignments(
                            plan, context, visible,
                        )
                        if assignment_decision is not None:
                            decision = assignment_decision
                            raise EntityClarification
                    if capability_filter is not None:
                        if type(project_id) is int and project_id > 0 and len(resolved_projects) < 2:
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
                            and task.inputs.get('project_id') not in resolved_projects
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
                            rank_tasks = [task for task in decision.plan.tasks if task.capability == 'matching.rank']
                            deadlines = [
                                resolved_projects[task.inputs['project_id']].isoformat()
                                if resolved_projects[task.inputs['project_id']] else None
                                for task in rank_tasks if task.inputs.get('project_id') in resolved_projects
                            ]
                            if any('project_id' not in task.references
                                   and task.inputs.get('project_id') not in resolved_projects for task in rank_tasks):
                                deadlines.append(trusted_deadline)
                            if None in deadlines:
                                decision = PlannerDecision(
                                    outcome='clarification',
                                    response=(
                                        'The selected project has no saved deadline. Update '
                                        'its deadline before requesting employee matching.'
                                    ),
                                )
                            elif requested_text and (
                                any(deadline != requested_text for deadline in deadlines)
                                or any('project_id' in task.references for task in rank_tasks)
                            ):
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
                code = {402: 'insufficient_credits', 404: 'model_unavailable', 413: 'request_too_large',
                        429: 'rate_limited', 460: 'workflow_budget'}.get(status, 'provider_error')
                response = ('The planner is rate limited. Try again later.' if status == 429
                            else 'The planning request was too large. Try a shorter request or start a new conversation.' if status == 413
                            else 'The planning provider has insufficient credits.' if status == 402
                            else 'The configured planning model is unavailable.' if status == 404
                            else 'The planning request exceeds the configured workflow budget.' if status == 460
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
            except ValueError as exc:
                if stage == 'plan_validation':
                    record_failure('invalid_plan', 'plan_validation_error', exc)
                    decision, error = failure('invalid_plan', 'The proposed plan did not pass validation.')
                elif stage == 'provider_request':
                    record_failure('provider_request_error', 'invalid_request_parameters', exc)
                    decision, error = failure(
                        'provider_request_error', 'The planning request could not be submitted with the configured provider parameters.',
                    )
                elif stage in {'response_envelope', 'structured_parse', 'decision_validation'}:
                    record_failure('invalid_model_output', 'invalid_decision_value', exc)
                    decision, error = failure('invalid_model_output', 'The planner returned an invalid decision.')
                else:
                    record_failure('planner_internal_error', 'unexpected_value_error', exc)
                    decision, error = failure('planner_internal_error', 'The planner could not complete this request.')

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
