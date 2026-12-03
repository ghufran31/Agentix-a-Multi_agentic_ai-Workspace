import re


def count_request(request):
    """Recognize count-only prompts without dropping results from mixed requests."""
    return bool(
        re.match(r'^(?:please\s+)?(?:how many\b|count\b|(?:what is|give me|show me)\s+the\s+(?:total|number|count)\b)',
                 request.strip(), re.I)
        and not re.search(r'\b(?:and|then|also)\s+(?:list|show|display|give|find|include|rank|assign|save)\b', request, re.I)
    )
