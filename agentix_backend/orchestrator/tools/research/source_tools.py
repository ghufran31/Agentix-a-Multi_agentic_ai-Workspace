import re
from urllib.parse import quote

from orchestrator.agents.research.schemas import Source


class UngroundedCitation(ValueError):
    pass


def ground_summary(summary, evidence):
    citations = {}
    findings = []
    for finding in summary.findings:
        urls = []
        for url in finding.urls:
            # HTTP origin URLs with and without the root slash address the same page.
            # Do not normalize paths, queries, fragments, or scheme changes.
            if url not in evidence and re.fullmatch(r'https?://[^/?#]+', url):
                url += '/'
            if url not in evidence:
                raise UngroundedCitation('Citation did not match observed evidence.')
            source = Source.model_validate(evidence[url])
            if source.url.username or source.url.password:
                raise UngroundedCitation('Citation contains credentials.')
            citations[str(source.url)] = source
            urls.append(str(source.url))
        findings.append(finding.model_copy(update={'urls': urls}))
    return (summary.model_copy(update={'findings': findings}),
            list(citations.values()))


def research_markdown(summary, sources):
    """Build links only from observed sources, never from model-authored Markdown."""
    def plain(value):
        value = re.sub(r'<think\b[^>]*>.*?(?:</think>|$)', '', value, flags=re.I | re.S)
        value = re.sub(r'\[([^\]\n]+)\]\([^\n)]*\)', r'\1', value)
        value = re.sub(r'(?i)\b(?:https?://|www\.)[^\s<>()]+', '', value)
        return ' '.join(value.split()).translate(str.maketrans('[]<>', '［］‹›'))

    references = {}
    cited = {url for finding in summary.get('findings', []) for url in finding['urls']}
    for source in sources:
        if source['url'] not in cited:
            continue
        verified = Source.model_validate(source)
        if verified.url.username or verified.url.password:
            continue
        url = str(verified.url)
        target = url.replace('(', quote('(')).replace(')', quote(')'))
        references[url] = f'[{len(references) + 1}]({target})', plain(verified.title), target
    blocks = []
    for index, finding in enumerate(summary.get('findings', []), 1):
        links = [references[url][0] for url in dict.fromkeys(finding['urls']) if url in references]
        if links:
            heading = plain(finding.get('heading') or f'Finding {index}')
            blocks.append(f"### {heading}\n\n{plain(finding['claim'])} {' '.join(links)}")
    if not blocks:
        return ''
    limitations = summary.get('limitations', [])
    if limitations:
        blocks.append('### Limitations\n\n' + '\n'.join(f'- {plain(item)[:300]}' for item in limitations))
    blocks.append('### Sources\n\n' + '\n'.join(
        f'{index}. [{title or "Source"}]({target})'
        for index, (_, title, target) in enumerate(references.values(), 1)
    ))
    return '\n\n'.join(blocks)
