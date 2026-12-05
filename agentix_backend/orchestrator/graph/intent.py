"""Provider-free classification of conversation, information, actions, and follow-ups."""
import re
from difflib import SequenceMatcher, get_close_matches


GREETINGS = {
    'hi', 'hello', 'hey', 'hiya', 'howdy', 'good morning', 'good afternoon',
    'good evening',
}
GREETING_WORDS = {'hi', 'hello', 'hey', 'hiya', 'howdy'}
CANCEL = re.compile(
    r"(?:please )?(?:cancel(?: it| that| (?:that|this|the|my|pending) (?:request|operation))?|"
    r"cancel request|never ?mind|forget (?:it|that|this request)|start over|drop (?:it|that))"
)
NEW_TOPIC = re.compile(
    r'^(?:new\s+(?:topic|request|question)\b|instead\b|by\s+the\s+way\b|'
    r'separately\b|on\s+another\s+(?:topic|note)\b|switching\s+topics?\b|'
    r'changing\s+topics?\b)[,:]?\s*',
    re.I,
)
OPERATION = re.compile(
    r'^(?:(?:please|kindly)\s+)?(?:(?:(?:could|can|would|will) you(?: please)?|'
    r'i (?:want|need) (?:you )?to|i would like you to)\s+)?'
    r'(?:show|list|find|count|display|search|look up|get|rank|recommend|match|create|add|'
    r'plan|draft|build|update|edit|set|change|delete|remove|assign|save|send|reply|'
    r'research|explore|summari[sz]e|compare|analy[sz]e|upload|reindex|how many|what is|which)\s+\S',
    re.I,
)
ACTION_REQUEST = re.compile(
    r'^(?:(?:please|kindly)\s+)?(?:(?:(?:could|can|would|will)\s+you(?: please)?\s+)?'
    r'(?:help\s+(?:me|us)(?:\s+to)?\s+)?|'
    r'i\s+(?:want|need)\s+(?:(?:you\s+)?to\s+)|'
    r'i(?:\s+would|\'d)\s+like(?:\s+(?:(?:you\s+)?to))?\s+)'
    r'(?:show|list|find|count|display|search|look up|get|rank|recommend|match|create|add|'
    r'plan|draft|build|update|edit|set|change|delete|remove|assign|save|send|reply|'
    r'research|explore|summari[sz]e|compare|analy[sz]e|upload|reindex)\b',
    re.I,
)
ACTION_WORDS = {
    'add', 'analyze', 'assign', 'build', 'change', 'compare', 'count', 'create',
    'delete', 'display', 'draft', 'edit', 'explore', 'find', 'get', 'list', 'look', 'match',
    'plan', 'rank', 'recommend', 'reindex', 'remove', 'reply', 'research', 'save',
    'search', 'send', 'set', 'show', 'summarize', 'update', 'upload',
}
CAPABILITY_WORDS = {
    'ability', 'capabilities', 'capability', 'feature', 'features',
    'function', 'functionality', 'functions', 'help', 'offer', 'service', 'support',
    'tool', 'tools',
}
QUESTION_WORDS = {
    'can', 'could', 'describe', 'do', 'explain', 'how', 'is', 'tell', 'what',
    'which', 'who', 'why',
}
QUESTION_START = re.compile(
    r'^(?:what|which|who|where|when|why|how|is|are|do|does|can|could|would|'
    r'explain|describe|tell me|i want to know|i need to know)\b',
    re.I,
)
SOCIAL = re.compile(
    r'^(?:thanks?(?:\s+(?:a lot|so much))?|thank you(?:\s+(?:very much|so much))?|'
    r'thx|ok(?:ay)?|got it|understood|great|perfect|sounds good|nice)[.!?\s]*$',
    re.I,
)
SMALL_TALK = re.compile(
    r"^(?:how are you|how's it going|how is it going|how are things|"
    r"what's up|what is up|who are you)[.!?\s]*$",
    re.I,
)
FOLLOWUP = re.compile(
    r'^(?:(?:and\s+)?(?:what|how)\s+about\b|'
    r'(?:which|what|who|where|when)\s+(?:(?:of\s+)?(?:those|these|them)|one|ones|same|previous|above|earlier)\b|'
    r'(?:why|how so)[.!?\s]*$|'
    r'(?:tell me|explain|show|compare|expand|elaborate)\b.*\b'
    r'(?:it|that|those|these|them|one|ones|same|previous|above|more|again)\b|'
    r'(?:tell me more|expand on that|what happened next)[.!?\s]*$)',
    re.I,
)
ROUTE_WORDS = (
    'list', 'show', 'count', 'find', 'rank', 'recommend', 'employees', 'projects',
    'departments', 'department', 'dept', 'skills', 'requirements', 'matching', 'project', 'employee', 'skill',
    'available', 'availability', 'capability', 'capabilities', 'feature', 'features',
    'function', 'functionality', 'functions', 'support', 'supported', 'offer', 'offers',
    'tool', 'tools', 'service', 'services', 'explain', 'describe', 'question', 'topic',
    'instead', 'separately', 'previous', 'earlier', 'company', 'research', 'explore', 'search',
)


def _stem(word):
    if word.endswith('ies') and len(word) > 4:
        return word[:-3] + 'y'
    if word.endswith('s') and len(word) > 4 and word not in {'business', 'status'}:
        return word[:-1]
    return word


def conversational_intent(request):
    value = ' '.join(request.casefold().strip(' .!?').split())
    if CANCEL.fullmatch(value):
        return 'cancel'
    if SOCIAL.fullmatch(value) or SMALL_TALK.fullmatch(value):
        return 'social'
    value = re.sub(r'[,!]?(?: how are you| how is it going| how are things)$', '', value).strip()
    greeting = re.sub(r',? (?:there|agentix|team|supervisor)$', '', value)
    if greeting in GREETINGS:
        return 'greeting'
    if len(greeting.split()) == 1 and get_close_matches(
        greeting, GREETING_WORDS, n=1, cutoff=.78,
    ):
        return 'greeting'
    return None


def routing_text(request):
    """Normalize only the routing prefix/keywords; keep entity names and briefs intact."""
    request = NEW_TOPIC.sub('', request)
    request = re.sub(
        r'^(?:actually[,:]?\s+|(?:hi|hello|hey|good morning|good afternoon|good evening)[,!]\s*)',
        '', request, flags=re.I,
    )
    project = re.search(r'\bfor\s+(?:(?:my|the)\s+)?project\b', request, re.I)
    prefix, suffix = (request[:project.end()], request[project.end():]) if project else (request, '')

    def correct(match):
        word = match[0].lower()
        if word in ROUTE_WORDS or len(word) < 5:
            return match[0]
        close = get_close_matches(word, ROUTE_WORDS, n=2, cutoff=.82)
        if close and (len(close) == 1 or
                      SequenceMatcher(None, word, close[0]).ratio()
                      - SequenceMatcher(None, word, close[1]).ratio() > .04):
            return close[0]
        return match[0]

    return re.sub(r'[A-Za-z]+', correct, prefix) + suffix


def _capability_question(value, words):
    has_capability_term = any(_stem(word) in CAPABILITY_WORDS for word in words)
    asks_about_assistant = re.search(
        r'\b(?:what|which)\b.{0,80}\b(?:you|agentix|assistant|system|supervisor|agent)\b.{0,80}\b'
        r'(?:do|offer|support)\b|\bhow\b.{0,80}\b(?:you|agentix|assistant|system|supervisor|agent)\b'
        r'.{0,80}\b(?:help|support)\b',
        value,
        re.I,
    )
    explanatory = words and words[0] in {'describe', 'explain', 'tell'}
    question = '?' in value or bool(words and words[0] in QUESTION_WORDS)
    return bool(asks_about_assistant or (
        has_capability_term and (question or explanatory)
    ))


def _workspace_terms(capability_names):
    terms = set()
    for name in capability_names:
        operation = name.rsplit('.', 1)[-1]
        words = re.findall(r'[a-z]+', operation.casefold())
        if words and words[0] in ACTION_WORDS:
            words = words[1:]
        terms.update(_stem(word) for word in words)
    return terms


def _workspace_question(words, capability_names):
    if not words or words[0] not in {
        'what', 'which', 'who', 'where', 'when', 'how', 'is', 'are', 'do', 'does',
    }:
        return False
    terms = _workspace_terms(capability_names)
    return bool(terms.intersection(_stem(word) for word in words[1:]))


def classify_intent(request, *, capability_names=(), has_context=False):
    """Classify a turn without a provider call; leave ambiguous requests to the planner."""
    value = ' '.join(routing_text(request).casefold().split())
    conversation = conversational_intent(request)
    if conversation in {'greeting', 'social'}:
        return 'general_conversation'
    if conversation == 'cancel':
        return 'cancel'
    words = re.findall(r"[a-z']+", value)
    if _capability_question(value, words):
        return 'capability_question'
    if NEW_TOPIC.match(request):
        return 'topic_change'
    if has_context and FOLLOWUP.search(value):
        return 'contextual_followup'
    if ACTION_REQUEST.match(routing_text(request)) or _workspace_question(words, capability_names):
        return 'business_request'
    if '?' in value or QUESTION_START.match(value):
        return 'informational_question'
    return 'ambiguous'


def is_new_request(request, pending, *, capability_names=()):
    if not pending:
        return True
    field = pending.get('field')
    if field and re.match(
        rf"^(?:{re.escape(field)}|{re.escape(field.replace('_', ' '))})\s*[:=]",
        request, re.I,
    ):
        return False
    intent = classify_intent(request, capability_names=capability_names, has_context=True)
    if intent in {'business_request', 'capability_question', 'informational_question', 'topic_change'}:
        return True
    if intent in {'contextual_followup', 'general_conversation'}:
        return False
    return bool(OPERATION.match(routing_text(request)))
