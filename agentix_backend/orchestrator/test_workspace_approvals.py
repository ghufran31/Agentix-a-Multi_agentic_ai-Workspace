from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from threading import Barrier
from unittest.mock import Mock, patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.db import connections
from django.urls import reverse
from langchain_core.messages import AIMessage
from rest_framework.test import APIClient, APITransactionTestCase

from companies.models import Company, CompanyUser
from projects.models import Project
from .agents.project.schemas import ProjectAgentOutput, ProjectAgentResult
from .graph.checkpoints import open_postgres_checkpoints
from .graph.conversations import SupervisorConversations
from .models import ProjectCreationReceipt, WorkspaceConversation, WorkspaceRun
from .test_project_creation_workflow import specification
from .workspace_runs import claim_next_run, execute_claimed_run


class WorkspaceApprovalTests(APITransactionTestCase):
    def setUp(self):
        owner = get_user_model().objects.create_user(username='approval-owner')
        self.peer = get_user_model().objects.create_user(username='approval-peer')
        self.company = Company.objects.create(name='Approval company', created_by_user=owner)
        self.membership = CompanyUser.objects.create(company=self.company, user=owner, role=CompanyUser.Role.OWNER)
        CompanyUser.objects.create(company=self.company, user=self.peer, role=CompanyUser.Role.ADMIN)
        self.chat = WorkspaceConversation.objects.create(user=owner, company=self.company, title='Approvals')
        self.client.force_authenticate(owner)
        self.submission_url = reverse('workspace-runs', args=[self.company.pk, self.chat.pk])
        with open_postgres_checkpoints(setup=True):
            pass
        self.deadline = date.today() + timedelta(days=30)
        self.planner = Mock()
        self.planner.invoke.return_value = {
            'parsed': {'outcome': 'plan', 'response': 'Review this plan.', 'plan': {
                'goal': 'Create a project', 'tasks': [
                    {'task_id': 'draft', 'capability': 'project.plan', 'description': 'Draft project',
                     'inputs': {'task': 'Draft the Flutter app'}},
                    {'task_id': 'save', 'capability': 'database.create_project', 'description': 'Save project',
                     'depends_on': ['draft'], 'references': {
                         'specification': {'task_id': 'draft', 'field': 'structured_output'},
                     }},
                ],
            }},
            'raw': AIMessage(content=''),
        }
        draft = ProjectAgentResult(answer='Draft ready.', structured_output=ProjectAgentOutput(
            outcome='specification', response='Draft ready.', specification=specification(self.deadline),
        ))
        for target, options in (
            ('orchestrator.workspace_runs.SupervisorConversations', {
                'side_effect': lambda *args, **kwargs: SupervisorConversations(*args, planner=self.planner, **kwargs),
            }),
            ('orchestrator.core.specialist_dispatch.execute_project_task', {'return_value': draft}),
        ):
            replacement = patch(target, **options)
            replacement.start()
            self.addCleanup(replacement.stop)

    def submit(self):
        response = self.client.post(self.submission_url, {
            'request_id': uuid4(), 'message': f'Create Flutter Commerce with deadline {self.deadline.isoformat()}',
        }, format='json')
        self.assertEqual(response.status_code, 202, response.data)
        return WorkspaceRun.objects.get(pk=response.data['run_id'])

    def act(self, run, action, **data):
        url = reverse('workspace-run-actions', args=[self.company.pk, self.chat.pk, run.pk])
        return self.client.post(url, {'action': action, **data}, format='json')

    def pause(self):
        run = self.submit()
        execute_claimed_run(claim_next_run())
        run.refresh_from_db()
        self.assertEqual(run.status, WorkspaceRun.Status.WAITING, list(run.events.values('event_type', 'data')))
        event = run.events.get(event_type='approval_requested')
        self.assertEqual(event.data['approval_id'], run.approval_id)
        self.assertEqual(event.data['review']['project_name'], 'Flutter Commerce')
        self.assertNotIn('inputs', event.data)
        detail = reverse('workspace-run', args=[self.company.pk, self.chat.pk, run.pk])
        self.assertEqual(self.client.get(detail).data['pending_approval'], event.data)
        self.assertFalse(Project.objects.filter(company=self.company).exists())
        self.assertFalse(run.events.filter(event_type='response.delta').exists())
        return run

    def test_approval_resumes_saved_checkpoint_and_writes_exactly_once(self):
        run = self.pause()
        self.assertEqual(self.act(run, 'approve', approval_id='unknown').status_code, 409)
        endpoint = reverse('workspace-run-actions', args=[self.company.pk, self.chat.pk, run.pk])
        owner = self.chat.user
        barrier = Barrier(2)

        def approve():
            client = APIClient()
            client.force_authenticate(owner)
            try:
                barrier.wait(timeout=5)
                return client.post(endpoint, {'action': 'approve', 'approval_id': run.approval_id},
                                   format='json').status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            approvals = [pool.submit(approve) for _ in range(2)]
            self.assertEqual([approval.result(timeout=15) for approval in approvals], [200, 200])
        self.assertEqual(run.events.filter(event_type='approval.decision_queued').count(), 1)
        self.assertEqual(self.act(run, 'reject', approval_id=run.approval_id).status_code, 409)
        execute_claimed_run(claim_next_run())
        self.assertIsNone(claim_next_run())
        run.refresh_from_db()
        self.assertEqual(run.status, WorkspaceRun.Status.COMPLETED)
        self.assertEqual(run.events.get(event_type='approval_resolved').data['status'], 'approved')
        project = Project.objects.get(company=self.company)
        self.assertEqual(ProjectCreationReceipt.objects.filter(company=self.company).count(), 1)
        self.assertEqual(self.planner.invoke.call_count, 1)
        results = list(run.events.filter(event_type='agent_result').order_by('id').values_list('data', flat=True))
        self.assertEqual(
            [row['capability'] for row in results], ['project.plan', 'database.create_project'],
        )
        self.assertGreater(results[0]['result']['milestone_count'], 0)
        self.assertEqual(results[1]['result']['project_id'], project.pk)
        deltas = list(run.events.filter(event_type='response.delta').order_by('id').values_list('data', flat=True))
        self.assertGreater(len(deltas), 1)
        reply = run.conversation.messages.get(role='assistant').content
        self.assertEqual(''.join(delta['text'] for delta in deltas), reply)
        self.assertIn('Prepared a project specification for Flutter Commerce', reply)
        self.assertIn(f'Project #{project.pk} was saved.', reply)

    def test_rejection_checks_scope_and_blocks_write(self):
        run = self.pause()
        other_company = Company.objects.create(name='Other company', created_by_user=self.peer)
        CompanyUser.objects.create(company=other_company, user=self.chat.user, role=CompanyUser.Role.ADMIN)
        other_url = reverse('workspace-run-actions', args=[other_company.pk, self.chat.pk, run.pk])
        other_detail = reverse('workspace-run', args=[other_company.pk, self.chat.pk, run.pk])
        self.assertEqual(self.client.post(other_url, {'action': 'cancel'}, format='json').status_code, 404)
        self.assertEqual(self.client.get(other_detail).status_code, 404)
        self.client.force_authenticate(self.peer)
        self.assertEqual(self.act(run, 'approve', approval_id=run.approval_id).status_code, 404)
        detail = reverse('workspace-run', args=[self.company.pk, self.chat.pk, run.pk])
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.client.force_authenticate(self.chat.user)
        self.membership.role = CompanyUser.Role.MEMBER
        self.membership.save(update_fields=['role'])
        self.assertEqual(self.act(run, 'reject', approval_id=run.approval_id).status_code, 403)
        self.membership.role = CompanyUser.Role.OWNER
        self.membership.save(update_fields=['role'])
        self.assertEqual(self.act(run, 'reject', approval_id=run.approval_id).status_code, 200)
        execute_claimed_run(claim_next_run())
        self.assertFalse(Project.objects.filter(company=self.company).exists())
        self.assertEqual(run.events.get(event_type='approval_resolved').data['status'], 'rejected')
        reply = run.conversation.messages.get(role='assistant').content
        self.assertIn('approval rejected', reply)
        self.assertNotIn('was saved', reply)

    def test_cancelling_paused_run_leaves_no_resumable_action(self):
        run = self.pause()
        self.assertEqual(self.act(run, 'cancel').data['status'], 'cancelled')
        self.assertEqual(self.act(run, 'cancel').status_code, 200)
        self.assertEqual(self.act(run, 'approve', approval_id=run.approval_id).status_code, 409)
        self.assertIsNone(claim_next_run())
        self.assertEqual(run.events.filter(event_type='run.cancelled').count(), 1)
        next_run = self.submit()
        execute_claimed_run(claim_next_run())
        next_run.refresh_from_db()
        self.assertEqual(next_run.status, WorkspaceRun.Status.WAITING)
        self.assertFalse(Project.objects.filter(company=self.company).exists())

    def test_running_cancellation_prevents_dispatch_after_approved_resume(self):
        run = self.pause()
        self.assertEqual(self.act(run, 'approve', approval_id=run.approval_id).status_code, 200)
        claimed = claim_next_run()
        self.assertEqual(self.act(run, 'cancel').data['status'], 'running')
        execute_claimed_run(claimed)
        run.refresh_from_db()
        self.assertEqual(run.status, WorkspaceRun.Status.CANCELLED)
        self.assertFalse(Project.objects.filter(company=self.company).exists())

    def test_queued_run_cancels_without_planning(self):
        run = self.submit()
        self.assertEqual(self.act(run, 'cancel').data['status'], 'cancelled')
        self.assertIsNone(claim_next_run())
        self.planner.invoke.assert_not_called()
