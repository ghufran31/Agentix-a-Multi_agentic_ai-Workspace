from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from .core.plan_schemas import ExecutionPlan, TaskResult
from .graph.response_intent import reuse_staffing_evidence
from .graph.synthesis import prioritize_findings, staffing_summary
from .workspace_runs import final_analysis


class WorkflowSynthesisTests(SimpleTestCase):
    def test_staffing_uses_ranked_workloads_availability_and_collective_skill_gaps(self):
        report = staffing_summary({'metadata': {'project_id': 7}, 'candidates': [
            {'employee_id': 1, 'employee_name': 'Noor', 'availability_status': 'available',
             'current_workload': '20.00', 'matched_skills': ['Python'], 'missing_skills': ['SQL', 'Django']},
            {'employee_id': 2, 'availability_status': 'limited', 'current_workload': '70.00',
             'matched_skills': ['SQL'], 'missing_skills': ['Python', 'Django']},
        ]})
        self.assertIn('1 of 2 ranked candidates are marked available', report)
        self.assertIn('20.00 to 70.00', report)
        self.assertIn('returned candidates: Django.', report)
        self.assertNotIn('SQL', report)

    def test_staffing_plan_skips_only_unrequested_independent_employee_rankings(self):
        plan = ExecutionPlan.model_validate({'goal': 'Assess staffing', 'tasks': [
            {'task_id': 'rank', 'capability': 'matching.rank', 'description': 'Rank candidates'},
            {'task_id': 'list', 'capability': 'database.list_employees', 'description': 'Rank workforce',
             'inputs': {'order_by': 'experience_years'}},
        ]})
        self.assertEqual(len(reuse_staffing_evidence(plan, 'Assess staffing risks.').tasks), 1)
        self.assertEqual(len(reuse_staffing_evidence(plan, 'Assess staffing risks and rank all employees.').tasks), 2)

    @patch('orchestrator.graph.synthesis.structured_llm')
    @patch('orchestrator.graph.synthesis.get_llm')
    def test_complex_reasoning_can_select_only_verified_facts_once(self, get_llm, structured):
        class FakeModel:
            model_fields = {'max_tokens': None}
            max_tokens = 1024
            model_copy = Mock()

        model = FakeModel()
        get_llm.return_value = model
        structured.return_value.invoke.return_value = {'findings': [2, 0]}
        summary = SimpleNamespace(request='Compare the evidence and give a final recommendation.', status='done', completed=[
            TaskResult(task_id='research', capability='research.search', agent='research',
                       status='done', output={'summary': {'findings': [
                           {'claim': 'Public evidence A'}, {'claim': 'Public evidence B'},
                       ]}}),
            TaskResult(task_id='rag', capability='rag.answer', agent='rag',
                       status='done', output={'status': 'ok', 'answer': 'Document evidence C'}),
        ])
        text, = final_analysis(summary, allow_model=True)
        self.assertIn('- Document evidence C\n- Public evidence A', text)
        self.assertNotIn('evidence B', text)
        structured.return_value.invoke.assert_called_once()
        model.model_copy.assert_called_once_with(update={'max_tokens': 512})
        structured.return_value.invoke.return_value = {'findings': [50]}
        self.assertEqual(prioritize_findings('Compare three facts.', ['A', 'B', 'C']), ['A', 'B', 'C'])
