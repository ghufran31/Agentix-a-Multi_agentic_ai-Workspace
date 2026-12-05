from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import SimpleTestCase
from langchain_core.messages import AIMessage

from orchestrator.core.agent_registry import specialist_registry
from orchestrator.core.execution_context import ExecutionContext
from orchestrator.core.plan_schemas import TaskResult
from orchestrator.core.plan_validator import PlanLimits
from orchestrator.core.specialist_dispatch import real_capabilities
from orchestrator.graph.builder import build_integrated_graph
from orchestrator.graph.planner import planning_node
from orchestrator.workspace_runs import completed_finding, summary_sections


class SupervisorGroundingTests(SimpleTestCase):
    def setUp(self):
        self.registry = specialist_registry()
        bindings = self.registry._capabilities
        self.context = ExecutionContext(
            7, 20, frozenset(bindings),
            frozenset(permission for _, cap in bindings.values() for permission in cap.permissions),
        )
        self.planner = Mock()
        self.node = planning_node(
            self.registry, PlanLimits(), self.planner, allow_approvals=True,
            capability_filter=real_capabilities,
        )

    def turn(self, prompt, **state):
        return self.node({'request': prompt, **state}, SimpleNamespace(context=self.context))

    def test_live_route_never_publishes_unexecuted_records_from_the_planner(self):
        capabilities = real_capabilities(self.registry, self.context)
        self.assertEqual(len(capabilities), 56)
        for capability in sorted(capabilities):
            with self.subTest(capability=capability):
                for outcome in ('direct_response', 'clarification', 'unsupported'):
                    self.planner.invoke.return_value = {'parsed': {
                        'outcome': outcome, 'response': 'I retrieved synthetic placeholder #999.',
                    }}
                    result = self.turn(f'Use {capability} with real workspace data.')
                    self.assertIsNone(result['plan'])
                    self.assertNotIn('placeholder', result['final_response'])
                    self.assertNotIn('placeholder', result['messages'][-1].content)

    def test_ungrounded_decision_records_stage_without_model_content(self):
        self.planner.invoke.return_value = {
            'parsed': {'outcome': 'direct_response', 'response': 'private response text'},
            'parsing_error': None,
            'raw': AIMessage(
                content='private provider output',
                response_metadata={
                    'agentix_provider': 'openrouter',
                    'model_name': 'deepseek/deepseek-v4.1-flash-1017',
                    'finish_reason': 'stop',
                },
            ),
        }
        with self.assertLogs('orchestrator.graph.planner', level='WARNING') as captured:
            result = self.turn('Explain a workspace operation that needs an authorized action.')
        diagnostic = result['metadata']['planner_diagnostic']
        self.assertEqual(result['errors'][0].code, 'ungrounded_decision')
        self.assertEqual(diagnostic['stage'], 'decision_grounding')
        self.assertEqual(diagnostic['category'], 'no_grounded_authorized_action')
        self.assertEqual(diagnostic['response_provider'], 'openrouter')
        self.assertEqual(diagnostic['finish_reason'], 'stop')
        self.assertNotIn('private', captured.output[0])

    def test_unambiguous_lookup_routes_through_graph_and_uses_adapter_totals(self):
        graph = build_integrated_graph(self.registry, planner=self.planner, mode='real')
        with patch('orchestrator.graph.nodes.dispatch_real', return_value=(
            {'employees': [], 'total': 0, 'limit': 10, 'offset': 0}, {},
        )) as dispatch:
            result = graph.invoke({'request': 'How many employees do we have?'}, context=self.context)
        self.planner.invoke.assert_not_called()
        dispatch.assert_called_once()
        self.assertEqual(dispatch.call_args.args[1], 'database.list_employees')
        self.assertEqual(summary_sections(result['execution_summary']), ['Total employees: 0.'])

    def test_project_list_lookup_uses_trusted_id(self):
        result = self.turn('Show requirements for project #12.', project_id=12)
        task = result['plan'].tasks[0]
        self.assertEqual((task.capability, task.inputs), ('project.list_requirements', {'project_id': 12}))
        self.assertIsNone(self.turn('Show requirements for project #12.', project_id=4)['plan'])
        count = self.turn('How many requirements are there for project #12?', project_id=12)['plan'].tasks[0]
        self.assertEqual(count.inputs, {'project_id': 12, 'limit': 1})
        self.planner.invoke.assert_not_called()

    def test_simple_directory_requests_distinguish_record_types(self):
        for prompt, capability in (
            ('Show all projects.', 'database.list_projects'),
            ('Show all projects with descriptions, statuses, priorities, and deadlines.',
             'database.list_projects'),
            ('Could you list our projects and include each description, status, priority, and due date?',
             'database.list_projects'),
            ('Give me a list of projects including descriptions and deadlines.',
             'database.list_projects'),
            ('List departments.', 'database.list_departments'),
            ('Show me our skills.', 'database.list_skills'),
            ('Could you show me our departmens?', 'database.list_departments'),
            ('What departments do we have?', 'database.list_departments'),
            ('List AI agents.', 'database.list_ai_agents'),
            ('Count employee skill assignments.', 'database.list_employee_skills'),
        ):
            with self.subTest(prompt=prompt):
                self.assertEqual(self.turn(prompt)['plan'].tasks[0].capability, capability)
        self.planner.invoke.assert_not_called()

    def test_topic_change_clears_pending_draft_before_routing_new_read(self):
        node = planning_node(
            self.registry, PlanLimits(), self.planner, allow_approvals=True,
            capability_filter=real_capabilities, remember_request=True,
        )
        pending = {
            'request': 'Create a project',
            'field': 'name',
            'question': 'What project name should I use?',
            'attempts': 1,
        }
        result = node(
            {'request': 'By the way, could you show me our departments?', 'pending_request': pending},
            SimpleNamespace(context=self.context),
        )
        self.assertEqual(result['metadata']['intent'], 'topic_change')
        self.assertEqual(result['decision'].outcome, 'plan')
        self.assertEqual(result['plan'].tasks[0].capability, 'database.list_departments')
        self.assertIsNone(result['pending_request'])
        self.planner.invoke.assert_not_called()

    def test_capability_question_clears_pending_draft_without_planning(self):
        node = planning_node(
            self.registry, PlanLimits(), self.planner, allow_approvals=True,
            capability_filter=real_capabilities, remember_request=True,
        )
        pending = {'request': 'Create a project', 'field': 'name'}
        result = node(
            {
                'request': 'What can you do for my company?',
                'pending_request': pending,
            },
            SimpleNamespace(context=self.context),
        )
        self.assertEqual(result['metadata']['intent'], 'capability_question')
        self.assertEqual(result['decision'].outcome, 'direct_response')
        self.assertIsNone(result['pending_request'])
        self.planner.invoke.assert_not_called()

    def test_greeting_prefix_does_not_swallow_a_read_or_multi_task_request(self):
        simple = self.turn('Hi, list departmens.')
        self.assertEqual(simple['plan'].tasks[0].capability, 'database.list_departments')
        self.planner.invoke.assert_not_called()
        self.planner.invoke.return_value = {'parsed': {'outcome': 'plan', 'response': 'Ready', 'plan': {
            'goal': 'Two reads', 'tasks': [
                {'task_id': name, 'capability': f'database.list_{name}', 'description': f'List {name}'}
                for name in ('departments', 'skills')
            ],
        }}}
        result = self.turn('Hello, list departments and show our skills.')
        self.assertEqual(len(result['plan'].tasks), 2)
        self.planner.invoke.assert_called_once()

    def test_general_ranking_uses_recorded_metrics_instead_of_model_project_matching(self):
        self.node = planning_node(self.registry, PlanLimits(), self.planner, allow_approvals=True,
                                  capability_filter=real_capabilities, remember_request=True)
        self.planner.invoke.return_value = {'parsed': {'outcome': 'plan', 'response': 'Ready', 'plan': {
            'goal': 'Rank employees', 'tasks': [{'task_id': 'rank', 'capability': 'matching.rank',
                                                'description': 'Rank employees', 'inputs': {'project_id': 4}}],
        }}}
        for prompt, order_by in (
            ('Find the highest performing employees.', 'performance_score'),
            ('Who are our top-performing employees?', 'performance_score'),
            ('List staff ranked by experience years.', 'experience_years'),
        ):
            with self.subTest(prompt=prompt):
                result = self.turn(prompt, project_id=4)
                self.assertEqual(result['plan'].tasks[0].capability, 'database.list_employees')
                self.assertEqual(result['plan'].tasks[0].inputs['order_by'], order_by)
        self.planner.invoke.assert_not_called()
        rejected = self.turn(
            'Rank the highest performing employees for the engineering group.',
            project_id=4,
        )
        self.assertIsNone(rejected['plan'])
        self.assertEqual(rejected['errors'][0].code, 'ranking_scope_mismatch')
        self.planner.invoke.assert_called_once()

    def test_public_research_verbs_route_without_a_planning_call(self):
        self.node = planning_node(self.registry, PlanLimits(), self.planner, allow_approvals=True,
                                  capability_filter=real_capabilities, remember_request=True)
        for request in (
            'Research Python release changes.',
            'Search for authoritative Python documentation.',
            'Find information about Python type hints.',
            'Look up the current Python release.',
            'Explore public Python packaging practices.',
        ):
            with self.subTest(request=request):
                result = self.turn(request)
                self.assertEqual(result['plan'].tasks[0].capability, 'research.search')
                self.assertEqual(result['plan'].tasks[0].inputs['question'], request)
        self.planner.invoke.assert_not_called()

    def test_research_router_leaves_internal_records_and_parallel_goals_to_workspace_routing(self):
        from orchestrator.graph.research_followups import research_lookup

        for request in (
            'Look up employee Noor.',
            'Search our Engineering department.',
            'Find information about our customer portal project.',
            'Research and plan independently',
            'Research Python. Independently prepare a project specification.',
        ):
            with self.subTest(request=request):
                self.assertIsNone(research_lookup(request, request, {'research.search': True}))

    def test_explicit_research_followup_is_not_consumed_as_an_entity_reply(self):
        self.node = planning_node(self.registry, PlanLimits(), self.planner, allow_approvals=True,
                                  capability_filter=real_capabilities, remember_request=True)
        pending = {'request': 'Get a project requirement', 'task_id': 'lookup', 'field': 'project_id',
                   'draft': {'goal': 'Read a requirement', 'tasks': [
                       {'task_id': 'lookup', 'capability': 'project.get_requirement',
                        'description': 'Read requirement', 'inputs': {'requirement_id': 3}},
                   ]}}
        result = self.turn('Based on the previous research, what should we try?', pending_request=pending,
                           recent_results=[TaskResult(task_id='report', agent='research', capability='research.search',
                                                      status='done', output={'status': 'completed'})])
        self.assertEqual(result['plan'].tasks[0].capability, 'research.search')
        self.assertIsNone(result['pending_request'])
        self.planner.invoke.assert_not_called()

    def test_model_plan_binds_omitted_project_id_but_does_not_replace_a_different_id(self):
        task = {'task_id': 'lookup', 'capability': 'project.list_team_members', 'description': 'Look up assignments'}
        self.planner.invoke.return_value = {'parsed': {
            'outcome': 'plan', 'response': 'I already retrieved synthetic placeholder #999.',
            'plan': {'goal': 'Get assigned team', 'tasks': [task]},
        }}
        result = self.turn('Find everyone assigned to the selected project.', project_id=12)
        self.assertEqual(result['plan'].tasks[0].inputs, {'project_id': 12})
        self.assertNotIn('placeholder', result['final_response'])
        task['inputs'] = {'project_id': 99}
        result = self.turn('Find everyone assigned to the selected project.', project_id=12)
        self.assertEqual(result['decision'].outcome, 'clarification')

    def test_unavailable_lookup_does_not_call_the_model(self):
        self.context = ExecutionContext(7, 20, frozenset(), frozenset())
        self.assertEqual(self.turn('List employees.')['decision'].outcome, 'unsupported')
        self.planner.invoke.assert_not_called()

    def test_trusted_project_id_does_not_fill_a_missing_write_target(self):
        self.planner.invoke.return_value = {'parsed': {
            'outcome': 'plan', 'response': 'Plan',
            'plan': {'goal': 'Delete a requirement', 'tasks': [{
                'task_id': 'delete', 'capability': 'project.delete_requirement',
                'description': 'Delete a requirement', 'inputs': {'requirement_id': 3},
            }]},
        }}
        result = self.turn('Delete requirement #3 from the selected project.', project_id=12)
        self.assertEqual(result['decision'].outcome, 'planning_error')
        self.assertEqual(result['errors'][0].code, 'invalid_plan')

    def test_result_text_uses_returned_values_and_excludes_private_fields(self):
        fixtures = (
            ('database.list_departments', {'departments': [{'id': 7}], 'total': 24}, '1 of 24 departments'),
            ('database.get_employee', {'employee': {'id': 12, 'email': 'private@example.test'}}, 'employee #12'),
            ('database.create_skill', {'skill': {'id': 4, 'name': 'Python'}}, 'Created skill #4 (Python)'),
            ('project.delete_requirement', {'project_id': 12, 'requirement_id': 5, 'deleted': True}, 'requirement #5'),
            ('matching.save_recommendations', {'project_id': 12, 'saved_count': 2}, 'Saved 2 recommendations'),
            ('matching.remove_project_member', {'project_id': 12, 'project_member_id': 3, 'removed': False}, 'no displayable result'),
            ('gmail.resolve_employees', {'addresses': [{'email': 'private@example.test'}]}, 'Resolved 1 employee'),
        )
        for capability, output, expected in fixtures:
            with self.subTest(capability=capability):
                finding = completed_finding(TaskResult(
                    task_id='fixture', agent=capability.split('.')[0], capability=capability,
                    status='done', output=output,
                ))
                self.assertIn(expected, finding)
                self.assertNotIn('private@example.test', finding)
