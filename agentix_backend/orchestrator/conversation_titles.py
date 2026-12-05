"""Deterministic version-one titles for workspace transcripts."""
import re
import unicodedata


DEFAULT_TITLE = 'New chat'
TITLE_LIMIT = 58
GREETING = re.compile(
    r'^(?:hi|hel+ow*|hey|salam|ass?alam(?:u)? alaikum|السلام علیکم|سلام)'
    r'(?: there| agentix| supervisor)?\b[\s,.!?:;–—-]*'
    r'|^good (?:morning|afternoon|evening)\b[\s,.!?:;–—-]*'
    r'|^(?:hor (?:sun|san)[ao]+)[\s,.!?:;–—-]*',
    re.I,
)
LEAD_IN = re.compile(
    r'^(?:please\b[\s,]+|(?:can|could|would|will) you\s+|'
    r'i (?:want|need|would like) (?:you )?to\s+|help me\s+(?:to\s+)?)',
    re.I,
)
NON_REQUEST = re.compile(
    r'(?:ok(?:ay)?|sure|yes|no|thanks(?: a lot)?|thank you|great|'
    r'how are you(?: doing)?|what\x27s up|nice to meet you|goodbye|bye|'
    r'whats\s*up|(?:ki[ay]|k[ye]a) ha+l\w* (?:ha|hai|he)|کیسے ہو|کی حال|'
    r'new chat|select entity \d+ [a-f0-9]{16})[\s.!?؟]*',
    re.I,
)


def title_from_request(message):
    text = ' '.join(message.split())
    while (stripped := GREETING.sub('', text, count=1).strip()) != text:
        text = stripped
    first, separator, rest = re.match(r'(.*?)([.!?؟]+\s+|$)(.*)', text).groups()
    if separator and NON_REQUEST.fullmatch(first):
        text = rest
    while (stripped := LEAD_IN.sub('', text, count=1)) != text:
        text = stripped
    if NON_REQUEST.fullmatch(text):
        return None
    text = re.split(r'(?<=[.!?])\s+', text, maxsplit=1)[0].strip(' .!?;,:–—-')
    if match := re.fullmatch(r'(?:write|generate|create|show)(?: me)? (?:the |a )?'
                             r'(Python|JavaScript|Java|Ruby|Go|Rust) (.+?) (?:code|program|script)', text, re.I):
        language = 'JavaScript' if match[1].casefold() == 'javascript' else match[1].capitalize()
        text = f'{language} {match[2].title() if match[2].islower() else match[2]}'
    text = re.sub(r'^(?:give me|show me|list) (?:all |the )?(projects|employees|departments|skills)$',
                  r'\1', text, flags=re.I)
    if NON_REQUEST.fullmatch(text) or not any(character.isalpha() for character in text):
        return None
    if len(text) > TITLE_LIMIT:
        head = text[:TITLE_LIMIT - 1]
        if not text[TITLE_LIMIT - 1].isspace() and ' ' in head:
            head = head.rsplit(' ', 1)[0]
        while head and unicodedata.combining(head[-1]):
            head = head[:-1]
        text = head.rstrip(' ,.;:–—-') + '…'
    return text[0].upper() + text[1:]


def title_pending(conversation):
    """Name a locked default conversation from its own earliest request."""
    if conversation.title != DEFAULT_TITLE or conversation.title_is_manual:
        return
    messages = conversation.messages.filter(role='user').order_by('pk').values_list('content', flat=True)
    for content in messages.iterator(chunk_size=64):
        if title := title_from_request(content):
            conversation.title = title
            conversation.save(update_fields=['title'])
            return
