"""Conservative, provider-free recognition of request and reply boundaries."""
import re
from difflib import SequenceMatcher, get_close_matches


GREETINGS = {'hi', 'hello', 'hey', 'hiya', 'howdy', 'good morning', 'good afternoon', 'good evening'}
CANCEL = re.compile(
    r"(?:please )?(?:cancel(?: it| that| (?:that|this|the|my|pending) (?:request|operation))?|"
    r"cancel request|never ?mind|forget (?:it|that|this request)|start over|drop (?:it|that))"
)
NEW_TOPIC = re.compile(r'^(?:new (?:topic|request)\b[,:]?|instead(?:[,:]|\s))\s*', re.I)
OPERATION = re.compile(
    r'^(?:please\s+)?(?:(?:could|can|would) you\s+|i (?:want|need) (?:you )?to\s+)?'
    r'(?:show|list|find|count|display|search|look up|get|rank|recommend|match|create|add|'
    r'plan|draft|build|update|edit|set|change|delete|remove|assign|save|send|reply|'
    r'research|summari[sz]e|compare|explain|analy[sz]e|upload|reindex|how many|what is|which)\s+\S',
    re.I,
)
ROUTE_WORDS = ('list', 'show', 'count', 'find', 'rank', 'recommend', 'employees', 'projects',
               'departments', 'skills', 'requirements', 'matching', 'project', 'employee', 'skill')


def conversational_intent(request):
    value = ' '.join(request.casefold().strip(' .!?').split())
    if CANCEL.fullmatch(value):
        return 'cancel'
    value = re.sub(r'[,!]?(?: how are you| how is it going| how are things)$', '', value)
    greeting = re.sub(r',? (?:there|agentix|team|supervisor)$', '', value)
    if greeting in GREETINGS or greeting in {'helo', 'helllo', 'hii', 'heyy'}:
        return 'greeting'
    return None


def routing_text(request):
    """Normalize only the routing prefix/keywords; keep entity names and briefs intact."""
    request = NEW_TOPIC.sub('', request)
    request = re.sub(r'^(?:actually[,:]?\s+|(?:hi|hello|hey|good morning|good afternoon|good evening)[,!]\s*)',
                     '', request, flags=re.I)
    project = re.search(r'\bfor\s+(?:(?:my|the)\s+)?project\b', request, re.I)
    prefix, suffix = (request[:project.end()], request[project.end():]) if project else (request, '')

    def correct(match):
        word = match[0].lower()
        if word in ROUTE_WORDS or len(word) < 5:
            return match[0]
        close = get_close_matches(word, ROUTE_WORDS, n=2, cutoff=.82)
        if close and (len(close) == 1 or
                      SequenceMatcher(None, word, close[0]).ratio() - SequenceMatcher(None, word, close[1]).ratio() > .04):
            return close[0]
        return match[0]

    return re.sub(r'[A-Za-z]+', correct, prefix) + suffix


def is_new_request(request, pending):
    if not pending:
        return True
    if NEW_TOPIC.match(request):
        return True
    field = pending.get('field')
    if field and re.match(rf"^(?:{re.escape(field)}|{re.escape(field.replace('_', ' '))})\s*[:=]", request, re.I):
        return False
    return bool(OPERATION.match(routing_text(request)))
