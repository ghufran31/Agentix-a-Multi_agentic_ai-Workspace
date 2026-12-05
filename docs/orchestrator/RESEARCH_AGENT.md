# Agent 05 Research Agent

Set `TAVILY_API_KEY` in the repository-root `.env` loaded by Django.
Keep credentials in that ignored file or in the process environment. The
Research Agent uses the centralized specialist model configuration. OpenRouter
uses a structured-output tool with Pydantic validation.

`search_web` requests 3–5 results through Tavily Basic, with optional domain
and freshness filters. Search diagnostics show requests and credits when
reported. Missing credentials, exhausted quota, and unavailable search produce
structured errors. `read_webpage` checks public addresses and redirects and
returns bounded HTML or text excerpts. A cited search snippet and a fetched
page are identified separately.

The existing structured synthesis call produces headings and substantive
findings, each with at least one verified source URL. Brief requests can
finish after one fetched page. Comparisons and detailed requests can collect
two distinct pages under the existing four-tool limit. The Workspace builds
inline citation links and titled references from the validated sources. It
streams the complete report and saves it with the assistant message.

In the same conversation, try “Using the same sources, explain the second
finding.” The Supervisor reuses cited checkpoint evidence for this kind of
follow-up. It normally makes one synthesis call and skips fresh search and
page reads. Malformed, incomplete, or truncated output can trigger one
shorter synthesis attempt using the same evidence. A provider rate limit stops
recovery. Report citations still require a match to the collected evidence.
Ask for fresh research when the existing evidence does not cover the question.

From `agentix_backend`:

```powershell
..\.venv-ml\Scripts\python.exe manage.py test_research_agent
..\.venv-ml\Scripts\python.exe manage.py test orchestrator.agents.research.tests
```

Use `:reset` to clear console history or `:quit` to exit. Use
`--question` for a scripted turn. The console uses no business database data.
