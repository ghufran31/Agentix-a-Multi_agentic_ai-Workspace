"""Checkpoint-owned clarification drafts and schema-driven questions."""
import json
import re

from pydantic import TypeAdapter, ValidationError

from orchestrator.core.plan_schemas import ExecutionPlan, PlannerDecision
from .entities import ENTITIES

ENTITY_SELECTION = re.compile(r'Select entity ([1-9][0-9]{0,18}) ([a-f0-9]{16})', re.I)


def missing_input(plan, diagnostic):
    if diagnostic.get('error_code') != 'required_input_missing':
        return None
    task_id, = diagnostic['task_ids']
    field = diagnostic['field']
    task = next(task for task in plan.tasks if task.task_id == task_id)
    return task, field


def clarification_question(task, field):
    if field == 'project_id':
        return 'What is the project name or ID in your active company?'
    if field in ENTITIES:
        return f"What is the {ENTITIES[field][3]} name, code, or ID?"
    label = field.replace('_', ' ')
    operation = task.capability.split('.', 1)[-1].replace('_', ' ')
    return f'What {label} should I use to {operation}?'


def project_reply_id(request):
    match = re.fullmatch(r'(?:use\s+)?(?:project(?:\s+id)?\s*[:=]?\s*)?#?\s*([0-9]{1,19})[.!?]*',
                         request.strip(), re.I)
    return int(match[1]) if match and 0 < int(match[1]) < 2**63 else None


def continue_draft(pending, request, visible, project_id):
    if not pending or 'draft' not in pending:
        return None
    plan = ExecutionPlan.model_validate(pending['draft'])
    task = next(item for item in plan.tasks if item.task_id == pending['task_id'])
    field = pending['field']
    if any(item.capability not in visible for item in plan.tasks):
        return PlannerDecision(outcome='unsupported', response='The pending operation is no longer available.')
    if selection := ENTITY_SELECTION.fullmatch(request):
        choices = pending.get('entity_choices', {})
        if (selection[2] != choices.get('token')
                or int(selection[1]) not in {row['id'] for row in choices.get('records', [])}):
            return PlannerDecision(outcome='clarification', response='Choose a record from the latest results.')
        value = f'#{selection[1]}'
    elif field in ENTITIES:
        name = ENTITIES[field][3]
        value = re.sub(r"^(?:actually[,:]?|use|i meant|it(?:'s| is))\s+", '', request, flags=re.I)
        value = re.sub(rf'^{name}\s+(?=(?:id\b|#|[0-9]+[.!?]*$))', '', value, flags=re.I)
        value = re.sub(r'^id\s*[:=#]?\s*', '', value, flags=re.I)
        value = value.rstrip('.!?').strip()
        if not value or len(value) > 255 or re.fullmatch(r'(?:ok(?:ay)?|yes|sure|approve|confirm)', value, re.I):
            value = None
        if field == 'project_id' and project_id and project_reply_id(request) == project_id:
            value = project_id
    else:
        value = _parse_reply(request, field, visible[task.capability][1].input_schema.model_fields[field])
    if value is not None:
        tasks = [
            item.model_copy(update={'inputs': {**item.inputs, field: value}})
            if item.task_id == task.task_id else item for item in plan.tasks
        ]
        plan = plan.model_copy(update={'tasks': tasks})
    return PlannerDecision(outcome='plan', response='I’ll resume the pending operation.', plan=plan)


def _parse_reply(request, field, model_field):
    if re.fullmatch(r'(?:ok(?:ay)?|yes|sure|approve|confirm)[.!?]*', request.strip(), re.I):
        return None
    label = re.escape(field.replace('_', ' ')).replace(r'\ ', r'[ _]+')
    value = re.sub(rf'^{label}(?:\s*[:=#]\s*|\s+)', '', request.strip(), flags=re.I)
    adapter = TypeAdapter(model_field.rebuild_annotation())
    if field.endswith('_id') and adapter.json_schema().get('type') == 'integer':
        noun = re.escape(field[:-3].replace('_', ' ')).replace(r'\ ', r'[ _]+')
        identifier = re.fullmatch(rf'(?:{noun}\s*(?:id\s*)?)?#?\s*([1-9]\d{{0,18}})[.!?]?', value, re.I)
        if not identifier or int(identifier[1]) > 2**63 - 1:
            return None
        value = identifier[1]
    try:
        decoded = json.loads(value)
    except ValueError:
        decoded = value
    for candidate in (decoded, value):
        try:
            return adapter.dump_python(adapter.validate_python(candidate, strict=True), mode='json')
        except ValidationError:
            continue
    return None


def specific_question(value):
    # Allow a bounded question, while excluding arbitrary model prose and links.
    if (re.fullmatch(r'(?:which|what|when|where|how many)\b[^?<>\[\]\n]{1,165}\?', value, re.I)
            and '://' not in value
            and not re.match(r'(?:what (?:record or input|workspace record or action|would you like|do you want)|'
                             r'which (?:record or input|workspace record or action))\b', value, re.I)):
        return value
    return None
