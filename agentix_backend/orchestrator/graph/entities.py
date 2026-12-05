"""Resolve registered entity input fields without sending company records to the planner."""
import re
from difflib import SequenceMatcher

from django.db.models import Q, Value
from django.db.models.functions import Concat

from agents.models import AIAgent
from projects.models import Project
from workforce.models import Department, Employee, Skill
from orchestrator.core.plan_schemas import ExecutionPlan, PlannerDecision

ENTITIES = {
    'employee_id': (Employee, 'department__company_id', 'workforce.read', 'employee',
                    ('display_name', 'employee_code', 'ai_profile__job_title', 'first_name', 'last_name'),
                    ('employee_code', 'department__name', 'ai_profile__job_title')),
    'project_id': (Project, 'company_id', 'projects.read', 'project', ('name',), ('status',)),
    'department_id': (Department, 'company_id', 'workforce.read', 'department', ('name',), ()),
    'skill_id': (Skill, 'company_id', 'workforce.read', 'skill', ('name',), ('category',)),
    'ai_agent_id': (AIAgent, 'company_id', 'agents.read', 'AI agent', ('name', 'agent_type'), ('agent_type',)),
}
MAX_CHOICES = 8
LOOKUP = re.compile(r'(?:please\s+)?(?:find|show(?: me)?|look up|get)\s+(?:the\s+)?'
                    r'(employee|project|department|skill|ai agent)\s+(?:named\s+|called\s+)?([^\n;!?]{1,255})[!?]?',
                    re.I)


_PROJECT_REFERENCE = re.compile(
    r'\b(?P<noun>projects?)(?:\s+(?P<label>ids?)\b\s*[:=#]?\s*|\s*#\s*|\s+)'
    r'(?P<number>[+-]?[0-9]+)(?![\w-]|[.,][0-9])',
    re.IGNORECASE,
)
_ADDITIONAL_PROJECT_REFERENCE = re.compile(
    r'\s*(?:,|/|\bor\b|\band\b)\s*#?\s*([+-]?[0-9]+)(?![\w-]|[.,][0-9])'
    r'(?=\s*(?:[,/!.?;)]|\b(?:and|or|please)\b|$))',
    re.IGNORECASE,
)
MAX_PROJECT_ID = 2**63 - 1


def mentioned_project_ids(request, *, allow_plural=False):
    """Read explicit project identifiers from the current user turn only."""
    values = []
    for match in _PROJECT_REFERENCE.finditer(request):
        if not allow_plural and any((match.group(name) or '').lower().endswith('s') for name in ('noun', 'label')):
            return {None}
        values.append(match.group('number'))
        end = match.end()
        while (additional := _ADDITIONAL_PROJECT_REFERENCE.match(request, end)) is not None:
            values.append(additional.group(1))
            end = additional.end()
    return {
        int(value) if len(value) <= 20 else None
        for value in values
    }


class EntityClarification(Exception):
    """Stop plan validation until the user identifies a record."""


def entity_lookup(request, visible):
    match = LOOKUP.fullmatch(request)
    if not match:
        return None
    noun = match[1].lower()
    label = match[2].rstrip('.')
    if re.match(r'^(?:profiles?|requirements?|team|members?|details?|recommendations?)(?:\s|$)', label, re.I):
        return None
    if re.search(r'\b(?:and|then)\s+(?:show|list|create|update|delete|save|assign|rank|send)\b', label, re.I):
        return None
    capability = 'database.get_' + noun.replace(' ', '_')
    if capability not in visible:
        return None
    return PlannerDecision(outcome='plan', response='I’ll look up that record.',
                           plan=ExecutionPlan(goal=request, tasks=[{
                               'task_id': 'entity_lookup', 'capability': capability,
                               'description': f'Look up the {noun}.',
                               'inputs': {noun.replace(' ', '_') + '_id': label},
                           }]))


def resolve_entity(field, reference, context):
    model, scope, permission, noun, fields, details = ENTITIES[field]
    term = ' '.join(reference.strip().strip('"\'').split())
    if permission not in context.permissions or not term or len(term) > 255:
        return None, []
    query = model.objects.filter(**{scope: context.company_id}).order_by('pk')
    if model is Employee:
        query = query.annotate(display_name=Concat('first_name', Value(' '), 'last_name'))
    columns = tuple(dict.fromkeys(('id', *fields, *details) + (('deadline',) if model is Project else ())))

    def matches(lookup):
        condition = Q()
        for name in fields:
            condition |= Q(**{f'{name}__{lookup}': term})
        return list(query.filter(condition).values(*columns)[:MAX_CHOICES])

    qualifier = rf'^{re.escape(noun)}\s+(?:(?:named|called)\s+)?'
    identifier_text = re.sub(qualifier, '', term, flags=re.I)
    identifier = re.fullmatch(r'(?:id\s*[:=]?\s*)?#?([1-9][0-9]{0,18})', identifier_text, re.I)
    if identifier and int(identifier[1]) < 2**63:
        row = query.filter(pk=int(identifier[1])).values(*columns).first()
        if row or identifier_text.startswith('#') or identifier_text.lower().startswith('id'):
            return row, []
    exact = matches('iexact')
    if not exact and identifier_text != term:
        term = identifier_text
        exact = matches('iexact')
    if len(exact) == 1:
        return exact[0], []
    candidates = exact or matches('icontains')
    if not candidates and len(term) >= 3:
        # Bound typo matching; exact and partial matches query the entire company.
        scored = []
        for row in query.values(*columns)[:2000].iterator(chunk_size=250):
            score = max(SequenceMatcher(None, term.casefold(), str(row[name] or '').casefold()).ratio()
                        for name in fields)
            if score >= .62:
                scored.append((score, row))
        candidates = [row for _, row in sorted(scored, key=lambda pair: (-pair[0], pair[1]['id']))[:MAX_CHOICES]]
    if field == 'department_id' and len(candidates) == 1:
        return candidates[0], []
    return None, [{'id': row['id'], 'label': row[fields[0]],
                   'detail': ' · '.join(str(row[key]) for key in details if row[key])}
                  for row in candidates]


def resolve_plan_entities(plan, visible, context):
    tasks = []
    projects = {}
    resolved = {}
    for task in plan.tasks:
        inputs = dict(task.inputs)
        if task.capability in visible:
            fields = visible[task.capability][1].input_schema.model_fields
            for field, value in task.inputs.items():
                if field not in ENTITIES or field not in fields or not isinstance(value, str):
                    continue
                key = (field, value)
                if key not in resolved:
                    resolved[key] = resolve_entity(field, value, context)
                row, choices = resolved[key]
                if row is None:
                    inputs.pop(field)
                    draft = task.model_copy(update={'inputs': inputs})
                    rest = plan.tasks[len(tasks) + 1:]
                    return plan.model_copy(update={'tasks': [*tasks, draft, *rest]}), (task, field, choices), projects
                inputs[field] = row['id']
                if field == 'project_id':
                    projects[row['id']] = row['deadline']
        tasks.append(task.model_copy(update={'inputs': inputs}))
    return plan.model_copy(update={'tasks': tasks}), None, projects
