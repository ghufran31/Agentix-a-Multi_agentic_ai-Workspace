import json
from unittest.mock import Mock, patch

import httpx
from django.test import SimpleTestCase
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from orchestrator.agents.research.agent import build_research_agent, execute_research
from orchestrator.core.llm_factory import LLMProviderError
from orchestrator.tools.research.search_tools import search_web
from orchestrator.tools.research.source_tools import research_markdown
from orchestrator.tools.research.webpage_tools import PageText, public_destination, read_webpage


class ResearchTests(SimpleTestCase):
    @patch('orchestrator.agents.research.agent.build_research_summary_model')
    def test_synthesis_rate_limit_stops_without_recovery(self, synthesis):
        synthesis.return_value.invoke.side_effect = LLMProviderError(429)
        result = execute_research('Summarize the findings.', prior_sources=[
            {'url': 'https://example.org/', 'title': 'Guide', 'provider': 'webpage', 'excerpt': 'Evidence.'},
        ])
        self.assertEqual(result.errors, ['rate_limited'])
        self.assertEqual(result.provider_status, 429)
        synthesis.return_value.invoke.assert_called_once()

    @patch('orchestrator.agents.research.agent.build_research_agent')
    @patch('orchestrator.agents.research.agent.build_research_summary_model')
    def test_truncated_openrouter_summary_retries_once_using_the_same_sources(self, synthesis, collection):
        url = 'https://example.org/guide'
        source = dict(url=url, title='Guide', provider='webpage', excerpt='Verified evidence.')
        report = {'answer': 'Overview', 'findings': [
            {'heading': 'A finding', 'claim': 'Verified evidence.', 'urls': [url]},
        ]}
        synthesis.return_value.invoke.side_effect = [
            {'raw': AIMessage(content='', response_metadata={
                'agentix_provider': 'openrouter', 'finish_reason': 'length',
            }), 'parsed': report, 'parsing_error': None},
            {'raw': AIMessage(content=''), 'parsed': report, 'parsing_error': None},
        ]
        with self.assertLogs('orchestrator.agents.research.agent', level='WARNING') as captured:
            result = execute_research('Explore the topic in detail.', prior_sources=[source])
        self.assertEqual(result.status, 'ok')
        self.assertEqual(result.model_responses, 2)
        self.assertEqual(synthesis.return_value.invoke.call_count, 2)
        first, second = synthesis.return_value.invoke.call_args_list
        self.assertEqual(first.args[0][-1].content, second.args[0][-1].content)
        self.assertIn('at most two findings', second.args[0][0].content)
        self.assertIn('truncated_summary', captured.output[0])
        collection.assert_not_called()

    @patch('orchestrator.agents.research.agent.build_research_agent')
    @patch('orchestrator.agents.research.agent.build_research_summary_model')
    def test_followup_reuses_sources_and_formats_only_validated_citations(self, synthesis, collection):
        url = 'https://example.org/docs'
        synthesis.return_value.invoke.return_value = {'parsed': {
            'answer': 'Do not display [fake](https://invalid.example).',
            'findings': [{'heading': 'Observed tradeoff',
                          'claim': 'A longer comparison. [fake](https://invalid.example) https://other.invalid',
                          'urls': [url]}],
            'limitations': ['Only one source was available.'],
        }}
        result = execute_research('Using the same sources, compare the tradeoffs.',
                                  prior_sources=[dict(url=url, title='Official guide', provider='webpage',
                                                      excerpt='An observed tradeoff.')])
        collection.assert_not_called()
        synthesis.return_value.invoke.assert_called_once()
        self.assertEqual(result.status, 'ok')
        output = result.model_dump(mode='json')
        markdown = research_markdown(output['summary'], output['sources'])
        self.assertIn('### Observed tradeoff', markdown)
        self.assertIn(f'[1]({url})', markdown)
        self.assertIn(f'[Official guide]({url})', markdown)
        self.assertIn('### Limitations', markdown)
        self.assertNotIn('[fake](', markdown)
        self.assertNotIn('invalid.example', markdown)
        self.assertNotIn('other.invalid', markdown)

    @patch('orchestrator.agents.research.agent.build_research_summary_model')
    @patch('orchestrator.agents.research.agent.build_research_agent')
    def test_detailed_comparison_collects_two_distinct_pages(self, collection, synthesis):
        question = 'Compare the two options in detail.'
        urls = ['https://example.org/a', 'https://example.org/b']
        messages = [HumanMessage(content=question)]

        def states(*args, **kwargs):
            for url in urls:
                messages.append(ToolMessage(name='read_webpage', tool_call_id=url, content=json.dumps({
                    'sources': [dict(title='Guide', url=url, excerpt='Evidence', provider='webpage')],
                })))
                yield {'messages': list(messages)}
            self.fail('Deep research should stop after two collected pages.')

        collection.return_value.stream.side_effect = states
        synthesis.return_value.invoke.return_value = {'parsed': {'answer': 'Comparison', 'findings': [
            {'heading': 'Comparison', 'claim': 'Both options have documentation.', 'urls': urls},
        ]}}
        result = execute_research(question)
        self.assertEqual(result.status, 'ok')
        self.assertEqual([str(source.url) for source in result.sources], urls)
    @patch('orchestrator.agents.research.agent.build_research_summary_model')
    @patch('orchestrator.agents.research.agent.build_research_agent')
    def test_fetched_evidence_triggers_separate_structured_synthesis(self, build, summarize):
        url = 'https://docs.python.org/3/'
        messages = [HumanMessage(content='Find sources'), AIMessage(content='', usage_metadata={
            'input_tokens': 4, 'output_tokens': 2, 'total_tokens': 6,
        }), ToolMessage(name='read_webpage', tool_call_id='read', content=json.dumps({
            'sources': [dict(title='Official', url=url, excerpt='Python docs', provider='webpage')],
        }))]

        def states(*args, **kwargs):
            yield {'messages': messages}
            self.fail('A successful page should hand off before the next tool-enabled call.')

        build.return_value.stream.side_effect = states
        summarize.return_value.invoke.return_value = {
            'raw': AIMessage(content='', usage_metadata={
                'input_tokens': 5, 'output_tokens': 2, 'total_tokens': 7,
            }),
            'parsed': {'answer': 'Official docs', 'findings': [{'claim': 'Docs', 'urls': [url]}]},
            'parsing_error': None,
        }
        result = execute_research('Find sources')
        self.assertEqual(result.status, 'ok')
        self.assertEqual(str(result.sources[0].url), url)
        self.assertEqual((result.model_responses, result.tokens), (2, 13))
        self.assertIn(url, summarize.return_value.invoke.call_args.args[0][-1].content)

    @patch.dict('os.environ', {'TAVILY_API_KEY': 'fixture-key'})
    @patch('orchestrator.tools.research.search_tools.httpx.post')
    def test_citation_with_omitted_root_slash_uses_exact_verified_source(self, post):
        post.return_value.json.return_value = {'results': [{
            'title': 'Official docs', 'url': 'https://docs.python.org', 'content': 'Documentation',
        }]}
        payload = search_web(query='Python documentation')
        self.assertEqual(payload['sources'][0]['url'], 'https://docs.python.org/')
        agent = Mock()
        agent.invoke.return_value = {'messages': [
            HumanMessage(content='Find sources'),
            ToolMessage(name='search_web', tool_call_id='1', content=json.dumps(payload)),
            AIMessage(content=json.dumps({'answer': 'Official docs', 'findings': [
                {'claim': 'Official docs', 'urls': ['https://docs.python.org']},
            ]})),
        ]}
        result = execute_research('Find sources', agent=agent)
        self.assertEqual(result.status, 'ok')
        self.assertEqual(result.summary.findings[0].urls, ['https://docs.python.org/'])

    def test_parse_and_grounding_diagnostics_are_distinct(self):
        agent = Mock()
        for content, code in (
            ('Not JSON', 'invalid_summary'),
            (json.dumps({'answer': 'Claim', 'findings': [{'claim': 'Claim',
                         'urls': ['https://example.org/other']}]}), 'ungrounded_citation'),
        ):
            agent.invoke.return_value = {'messages': [
                HumanMessage(content='Find sources'),
                ToolMessage(name='search_web', tool_call_id='1', content=json.dumps({
                    'sources': [dict(title='Example', url='https://example.org/',
                                     excerpt='Evidence', provider='tavily')],
                })),
                AIMessage(content=content),
            ]}
            result = execute_research('Find sources', agent=agent)
            self.assertEqual(result.errors, [code])
            self.assertEqual(result.sources, [])

    def test_summary_validation_logs_safe_stage_fields_and_finish_reason(self):
        source = dict(url='https://example.org/', title='Official', excerpt='Evidence',
                      provider='webpage')
        raw = AIMessage(
            content='private raw response',
            usage_metadata={'input_tokens': 7, 'output_tokens': 9, 'total_tokens': 16},
            response_metadata={
                'agentix_provider': 'openrouter',
                'model_name': 'openrouter/routed-model',
                'finish_reason': 'length',
            },
        )
        with (
            patch('orchestrator.agents.research.agent.build_research_summary_model') as synthesis,
            self.assertLogs('orchestrator.agents.research.agent', level='WARNING') as captured,
        ):
            synthesis.return_value.invoke.return_value = {
                'raw': raw,
                'parsed': {
                    'answer': 'private answer',
                    'findings': [{'claim': '', 'urls': ['https://example.org/']}],
                },
                'parsing_error': None,
            }
            result = execute_research(
                'private question', prior_sources=[source],
            )
        self.assertEqual(result.errors, ['invalid_summary'])
        diagnostic = json.loads(captured.records[0].getMessage().partition(': ')[2])
        self.assertEqual(diagnostic['stage'], 'summary_validation')
        self.assertEqual(diagnostic['category'], 'pydantic_validation')
        self.assertEqual(diagnostic['provider'], 'openrouter')
        self.assertEqual(diagnostic['model'], 'openrouter/routed-model')
        self.assertEqual(diagnostic['finish_reason'], 'length')
        self.assertEqual(diagnostic['validation_errors'], [{
            'loc': ['findings', 0, 'claim'], 'type': 'string_too_short',
        }])
        self.assertEqual(diagnostic['total_tokens'], 16)
        self.assertNotIn('private', captured.output[0])

    def test_summary_parser_failure_logs_category_without_provider_content(self):
        source = dict(url='https://example.org/', title='Official', excerpt='Evidence',
                      provider='webpage')
        raw = AIMessage(content='private model output', response_metadata={
            'finish_reason': 'tool_calls',
            'model_name': 'openrouter/routed-model',
        })
        with (
            patch('orchestrator.agents.research.agent.build_research_summary_model') as synthesis,
            self.assertLogs('orchestrator.agents.research.agent', level='WARNING') as captured,
        ):
            synthesis.return_value.invoke.return_value = {
                'raw': raw, 'parsed': None, 'parsing_error': ValueError('private parser payload'),
            }
            result = execute_research('question', prior_sources=[source])
        diagnostic = json.loads(captured.records[0].getMessage().partition(': ')[2])
        self.assertEqual(result.errors, ['invalid_summary'])
        self.assertEqual(diagnostic['stage'], 'structured_parse')
        self.assertEqual(diagnostic['category'], 'parser_error')
        self.assertEqual(diagnostic['finish_reason'], 'tool_calls')
        self.assertNotIn('private', captured.output[0])
    @patch('orchestrator.agents.research.agent.build_research_agent')
    def test_failed_search_stops_before_next_model_turn(self, build):
        question = HumanMessage(content='Find sources')
        reply = AIMessage(content='', usage_metadata={
            'input_tokens': 7, 'output_tokens': 3, 'total_tokens': 10,
        })
        failure = ToolMessage(name='search_web', tool_call_id='1', content=json.dumps({
            'sources': [], 'error': 'no_results',
        }))

        def states(*args, **kwargs):
            yield {'messages': [question, reply, failure]}
            self.fail('A failed search should end the model loop.')

        build.return_value.stream.side_effect = states
        result = execute_research('Find sources')
        self.assertEqual(result.status, 'error')
        self.assertEqual(result.errors, ['no_results'])
        self.assertEqual(result.model_responses, 1)
        self.assertEqual(result.tokens, 10)
        self.assertEqual(result.summary.findings, [])

    @patch('orchestrator.agents.research.agent.create_agent')
    @patch('orchestrator.agents.research.agent.get_llm')
    def test_builder(self, factory, create):
        build_research_agent()
        factory.assert_called_once_with(None)
        kwargs = create.call_args.kwargs
        self.assertIn('Agentix Research Specialist', kwargs['system_prompt'])
        self.assertEqual([tool.name for tool in kwargs['tools']], ['search_web', 'read_webpage'])

    @patch.dict('os.environ', {'TAVILY_API_KEY': 'fixture-key'})
    @patch('orchestrator.tools.research.search_tools.httpx.post')
    def test_provider(self, post):
        post.return_value.json.return_value = {'usage': {'credits': 1}, 'results': [
            dict(title='Official', url='https://example.org/', content='Summary'),
            dict(title='Invalid', url='file:///secret', content='Invalid'),
        ]}
        result = search_web(query='test')
        self.assertEqual([source['title'] for source in result['sources']], ['Official'])
        self.assertEqual(result['credits'], 1)
        self.assertEqual(post.call_args.kwargs['json']['search_depth'], 'basic')

    @patch.dict('os.environ', {'TAVILY_API_KEY': 'fixture-key'})
    @patch('orchestrator.tools.research.search_tools.httpx.post')
    def test_empty_timeout_and_quota(self, post):
        post.return_value.json.return_value = {'results': []}
        self.assertEqual(search_web(query='test')['error'], 'no_results')
        post.return_value.status_code = 432
        self.assertEqual(search_web(query='test')['error'], 'search_quota')
        post.side_effect = httpx.ReadTimeout('timeout')
        self.assertEqual(search_web(query='test')['error'], 'search_timeout')

    @patch.dict('os.environ', {'TAVILY_API_KEY': ''})
    @patch('orchestrator.tools.research.search_tools.httpx.post')
    def test_missing_key_makes_no_request(self, post):
        self.assertEqual(search_web(query='test')['error'], 'missing_tavily_key')
        post.assert_not_called()

    @patch('orchestrator.tools.research.webpage_tools.socket.getaddrinfo')
    def test_nonpublic_resolution(self, dns):
        dns.return_value = [(0, 0, 0, '', ('169.254.169.254', 80))]
        with self.assertRaises(ValueError):
            public_destination('http://www.example.org/')
        with self.assertRaises(ValueError):
            public_destination('file:///secret')
        with self.assertRaises(ValueError):
            public_destination('http://user@www.example.org/')

    @patch('orchestrator.tools.research.webpage_tools.public_destination', side_effect=TimeoutError)
    def test_page_timeout(self, resolve):
        self.assertEqual(read_webpage('https://example.org/')['error'], 'page_timeout')

    def test_html_extraction(self):
        html = PageText()
        html.feed('<title>Official</title><nav>menu</nav><script>ignore</script><p>Content</p>')
        self.assertEqual(html.title, ['Official'])
        self.assertEqual(html.text, ['Content'])

    @patch('orchestrator.tools.research.webpage_tools.socket.create_connection')
    @patch('orchestrator.tools.research.webpage_tools.socket.getaddrinfo')
    @patch('orchestrator.tools.research.webpage_tools.http.client.HTTPConnection')
    def test_redirect_to_private_address_is_blocked(self, connection, dns, connect):
        dns.side_effect = [
            [(0, 0, 0, '', ('93.184.215.14', 80))],
            [(0, 0, 0, '', ('127.0.0.1', 80))],
        ]
        response = connection.return_value.getresponse.return_value
        response.status = 302
        response.getheader.return_value = 'http://127.0.0.1/'
        result = read_webpage('http://example.org/')
        self.assertEqual(result['error'], 'unsafe_or_unreachable_url')
        self.assertEqual(connect.call_count, 1)
        self.assertEqual(connect.call_args.args[0], ('93.184.215.14', 80))

    def test_grounding_and_invalid_output(self):
        agent = Mock()
        question = HumanMessage(content='Compare')
        evidence = ToolMessage(name='search_web', tool_call_id='1', content=json.dumps({
            'sources': [dict(title='Official', url='https://example.org/',
                             excerpt='Evidence', provider='tavily')]
        }))
        for url, expected in [('https://example.org/', 'ok'), ('https://example.com/', 'error')]:
            answer = dict(answer='Summary', findings=[dict(claim='Finding', urls=[url])])
            agent.invoke.return_value = {'messages': [question, evidence, AIMessage(content=json.dumps(answer))]}
            self.assertEqual(execute_research('Compare', agent=agent).status, expected)
        agent.invoke.return_value = {'messages': [question, AIMessage(content='invalid JSON')]}
        self.assertEqual(execute_research('Compare', agent=agent).status, 'error')
