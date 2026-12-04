from types import SimpleNamespace

from django.test import SimpleTestCase

from orchestrator.core.agent_registry import specialist_registry
from orchestrator.core.execution_context import ExecutionContext
from orchestrator.core.plan_schemas import TaskResult
from orchestrator.core.specialist_dispatch import ensure_real_adapters
from orchestrator.graph.suggested_actions import suggested_actions


def completed(capability, output):
    return TaskResult(task_id='task', agent=capability.split('.')[0], capability=capability, status='done', output=output)


class SuggestedActionsTests(SimpleTestCase):
    def setUp(self):
        self.registry = specialist_registry()
        ensure_real_adapters(self.registry)

    def actions(self, context, *tasks, status='done'):
        return suggested_actions({'execution_summary': SimpleNamespace(completed=tasks, status=status)},
                                 self.registry, context)

    def test_ranking_suggestions_respect_writer_grants_and_hide_private_values(self):
        caps = frozenset({'matching.rank', 'matching.save_recommendations', 'database.get_employee'})
        task = completed('matching.rank', {'structured_output': {'candidates': [
            {'employee_id': 7, 'name': 'A private personnel value'},
        ]}})
        read = self.actions(ExecutionContext(1, 2, caps, frozenset({'projects.read', 'workforce.read'})), task)
        self.assertEqual([action['kind'] for action in read], ['prompt', 'inspect'])
        self.assertEqual(read[0]['prompt'], 'Find employee #7.')
        writer_context = ExecutionContext(1, 2, caps, frozenset({
            'projects.read', 'workforce.read', 'projects.write', 'approvals.decide',
        }))
        writer = self.actions(writer_context, task)
        self.assertEqual(writer[1]['capability'], 'matching.save_recommendations')
        self.assertTrue(writer[1]['approval_required'])
        self.assertNotIn('private personnel', str(writer))
        self.assertEqual(self.actions(writer_context, task, status='partial'), read)

    def test_project_actions_derive_ids_and_deduplicate_without_repeating_writes(self):
        context = ExecutionContext(1, 2, frozenset({'database.create_project', 'project.list_requirements',
                                                    'project.list_team_members'}),
                                   frozenset({'projects.read', 'projects.write', 'approvals.decide'}))
        task = completed('database.create_project', {'project_id': 9})
        result = self.actions(context, task, task)
        self.assertEqual([item.get('prompt') for item in result], [
            'Show requirements for project #9.', 'Show team members for project #9.', None,
        ])

    def test_inspection_fallback_applies_to_every_capability_and_unknown_future_results(self):
        context = ExecutionContext(1, 2, frozenset(), frozenset())
        capabilities = set(self.registry._capabilities)
        self.assertEqual(len(capabilities), 56)
        for name in capabilities | {'future.analyze'}:
            with self.subTest(name=name):
                self.assertEqual(self.actions(context, completed(name, {})),
                                 [{'kind': 'inspect', 'label': 'Review execution details'}])
        self.assertEqual(self.actions(context), [])
