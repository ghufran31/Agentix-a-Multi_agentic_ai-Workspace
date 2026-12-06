"""Bounded, prompt-relevant projections of the persisted Workspace transcript."""
import json
import re


HISTORY_TURNS = 16
STOP_WORDS = frozenset(
    'about after also above could compare does explain first from have into more only '
    'previous second show that their them these they this those what when where which with would'.split()
)
HISTORICAL_REFERENCE = re.compile(
    r'\b(?:earlier|previous|prior|preceding|above|last)\s+'
    r'(?:\w+\s+){0,2}(?:results?|findings?|reports?|rankings?|shortlists?|records?|responses?)\b',
    re.I,
)
# Keep history useful for analysis without sending internal metadata, contacts,
# mailbox content, document excerpts, file paths, or opaque provider payloads.
EVIDENCE_FIELDS = frozenset('''
    project projects employees employee departments department skills skill candidates
    requirements members profile profiles recommendations records items rows results
    assignments assignment ai_agent ai_agents
    id project_id employee_id name title description status priority start_date deadline total
    offset limit employee_name employee_code department_name job_title experience_years
    current_workload workload availability_status performance_score proficiency_level role
    required_skill required_skills skill_name rank model_score matched_skills missing_skills
    explanation records_count requirement_count member_count source_count cited_sources url
    code availability_level years_of_experience performance_rating employee_count
    research_markdown answer citations page specification milestones
'''.split())


def terms(text):
    words = set(re.findall(r'[^\W_]{3,}', text.casefold())) - STOP_WORDS
    # Retain the original terms for multilingual and exact matches.
    return words | {word[:-1] for word in words if len(word) > 3 and word.isascii()
                    and word.isalpha() and word.endswith('s') and not word.endswith(('ss', 'us', 'is'))}


def json_size(value):
    return len(json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode())


def select_history(prompt, turns):
    """Keep the immediate exchange and add older exchanges when they share terms."""
    query = terms(prompt)
    scored = [(len(query & terms(' '.join(content for _, content in turn))), -index, turn)
              for index, turn in enumerate(turns)]
    selected = []
    for overlap, index, turn in sorted(scored, key=lambda item: (item[1] == 0, *item[:2]), reverse=True):
        if not overlap and index < -1:
            continue
        if json_size([entry[1] for entry in selected] + [turn]) <= 5500:
            selected.append((index, turn))
        if len(selected) >= 5:
            break
    return [message for _, turn in sorted(selected) for message in turn]


def project_evidence(value, sanitize, depth=0):
    if depth > 5:
        return None
    if isinstance(value, dict):
        return {key: project_evidence(item, sanitize, depth + 1)
                for key, item in value.items() if key in EVIDENCE_FIELDS}
    if isinstance(value, list):
        return [project_evidence(item, sanitize, depth + 1) for item in value[:8]]
    if isinstance(value, str):
        return sanitize(value, limit=700)
    return value


def select_evidence(prompt, rows, sanitize, *, immediate):
    query = terms(prompt)
    ranked = []
    latest_run = None
    for row in rows:
        payload = {**(row.data.get('result') or {}), **(row.data.get('presentation') or {})}
        facts = project_evidence(payload, sanitize)
        facts = {key: value for key, value in facts.items() if value not in ({}, [], None, '')}
        if not facts:
            continue
        latest_run = latest_run or row.run_id
        origin = sanitize(row.run.prompt, limit=360)
        overlap = len(query & terms(origin + ' ' + json.dumps(facts, ensure_ascii=False)))
        if overlap or (immediate and row.run_id == latest_run):
            ranked.append((overlap, row.pk, {'capability': row.data['capability'],
                                            'recorded_at': row.created_at.isoformat(), 'facts': facts}))
    selected = []
    seen = set()
    for _, _, evidence in sorted(ranked, key=lambda row: row[:2], reverse=True):
        signature = json.dumps(evidence['facts'], sort_keys=True)
        if signature in seen:
            continue
        if json_size([*selected, evidence]) <= 7600:
            selected.append(evidence)
            seen.add(signature)
        if len(selected) >= 4:
            break
    return selected
