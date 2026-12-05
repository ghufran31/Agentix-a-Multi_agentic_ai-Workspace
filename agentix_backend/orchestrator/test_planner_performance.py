import json
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import SimpleTestCase
from langchain_core.messages import AIMessage, HumanMessage

from .core.agent_registry import specialist_registry
from .core.execution_context import ExecutionContext
from .core.plan_schemas import ExecutionPlan, TaskResult
from .core.plan_validator import PlanLimits
from .core.specialist_dispatch import real_capabilities
from .graph.nodes import begin_turn, resolve_inputs
from .graph.planner import detailed_capabilities, planning_node, simple_read_decision
from .graph.scheduling import route_tasks


class PlannerPerformanceTests(SimpleTestCase):
    def setUp(self):
        self.registry = specialist_registry()
        caps = [cap for agent in self.registry._agents.values() for cap in agent.capabilities]
        self.context = ExecutionContext(1, 2, frozenset(cap.name for cap in caps),
                                       frozenset(grant for cap in caps for grant in cap.permissions))

    def test_skill_search_preserves_the_literal_and_skips_complex_requests(self):
        visible = self.registry.visible(self.context)
        for request, expected in (
            ('Find employees who know Python.', 'Python'),
            ('Who knows .NET?', '.NET'),
            ('How many employees have Project Management skills?', 'Project Management'),
            ('Which employees are skilled in Python?', 'Python'),
        ):
            with self.subTest(request=request):
                result = simple_read_decision(request, visible, None)
                self.assertEqual(result.plan.tasks[0].inputs['skill'], expected)
        self.assertIsNone(simple_read_decision('Find employees who know Python and assign them.', visible, None))
        self.assertIsNone(simple_read_decision('Find employees with Python, Django.', visible, None))

    def test_model_backed_plan_gets_full_catalog_and_bounded_history(self):
        planner = Mock()
        planner.invoke.return_value = {'parsed': {'outcome': 'plan', 'response': 'Ready.', 'plan': {
            'goal': 'Find an assignment', 'tasks': [{
                'task_id': 'assignment', 'capability': 'database.list_employee_skills',
                'description': 'List matching skills', 'inputs': {},
            }],
        }}}
        node = planning_node(self.registry, PlanLimits(), planner, remember_request=True,
                             allow_approvals=True, capability_filter=real_capabilities)
        state = node({'request': 'Find the connected employee directory records.',
                      'messages': [AIMessage(content='Prior workflow context.')]},
                     SimpleNamespace(context=self.context))
        self.assertIsNotNone(state['plan'])
        planner.invoke.assert_called_once()
        messages = planner.invoke.call_args.args[0]
        context = json.loads(messages[-2].content.split('\n', 1)[1])
        self.assertEqual(len(context['capabilities']), 56)
        self.assertIn('Prior workflow context.', [item.content for item in messages])

    def test_detailed_schemas_include_authorized_producers_of_required_outputs(self):
        visible = self.registry.visible(self.context, allow_approvals=True)
        detailed = detailed_capabilities(visible, 'Create Flutter Commerce with deadline 2027-03-30.')
        self.assertIn('database.create_project', detailed)
        self.assertIn('project.plan', detailed)

    @patch('orchestrator.graph.planner.structured_llm')
    @patch('orchestrator.graph.planner.get_llm')
    def test_openrouter_session_is_stable_and_isolated(self, get_llm, structured):
        from django.test import override_settings

        structured.return_value.invoke.return_value = {'parsed': {
            'outcome': 'unsupported', 'response': 'Unavailable.',
        }}
        node = planning_node(self.registry, PlanLimits(), None)
        with override_settings(SUPERVISOR_FALLBACK_ENABLED=False,
                               SUPERVISOR_LLM_PROVIDER='openrouter', SUPERVISOR_LLM_MODEL='test/explicit'):
            for user in (1, 1, 7):
                context = ExecutionContext(user, 2, frozenset())
                node({'request': 'Investigate an unknown operation.', 'thread_id': 'fixture-thread'},
                     SimpleNamespace(context=context))
        calls = get_llm.return_value.model_copy.call_args_list
        first, repeated, other_user = [call.kwargs['update']['session_id'] for call in calls]
        self.assertEqual(first, repeated)
        self.assertNotEqual(first, other_user)
        self.assertNotIn('fixture-thread', first)

    def test_real_worker_receives_only_referenced_data_and_checkpoint_keeps_followups(self):
        rank = TaskResult(task_id='rank', capability='matching.rank', agent='matching',
                          status='done', output={'structured_output': {'sample': 'fixture'}})
        report = TaskResult(task_id='source', capability='research.search', agent='research',
                            status='done', output={'question': 'Evidence', 'sources': ['fixture' * 1000]})
        plan = ExecutionPlan.model_validate({'goal': 'Fixture', 'tasks': [
            {'task_id': 'consume', 'capability': 'research.search', 'description': 'Use question',
             'depends_on': ['source', 'rank'], 'references': {'question': {'task_id': 'source', 'field': 'question'}}},
        ]})
        state = {'plan': plan, 'ready': ['consume'], 'results': {'source': report, 'rank': rank}}
        full, = route_tasks(state)
        compact, = route_tasks(state, references_only=True)
        self.assertEqual(set(full.arg['prerequisites']), {'source', 'rank'})
        self.assertEqual(compact.arg['prerequisites']['source'].output, {'question': 'Evidence'})
        self.assertEqual(resolve_inputs(plan.tasks[0], self.registry.lookup('research.search')[1],
                                        compact.arg['prerequisites']).question, 'Evidence')
        history = begin_turn({'results': state['results'], 'messages': [HumanMessage(content='Question')]}, compact=True)
        self.assertEqual(history['previous_results']['source'].output, {})
        self.assertEqual(history['recent_results'][0].output, report.output)

    @patch('orchestrator.graph.entities.resolve_entity')
    def test_same_scoped_entity_is_resolved_once_per_plan(self, resolve):
        from .graph.entities import resolve_plan_entities

        resolve.return_value = ({'id': 7, 'deadline': None}, [])
        plan = ExecutionPlan.model_validate({'goal': 'Fixture', 'tasks': [
            {'task_id': task_id, 'capability': capability, 'description': 'Fixture',
             'inputs': {'project_id': 'Portal'}}
            for task_id, capability in (('project', 'database.get_project'), ('requirements', 'project.list_requirements'))
        ]})
        result, unresolved, _ = resolve_plan_entities(plan, self.registry.visible(self.context), self.context)
        self.assertIsNone(unresolved)
        self.assertEqual([task.inputs['project_id'] for task in result.tasks], [7, 7])
        resolve.assert_called_once_with('project_id', 'Portal', self.context)
