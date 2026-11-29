from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse
from unittest.mock import Mock, patch

from cryptography.fernet import Fernet
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase, override_settings
from langchain_core.messages import AIMessage
from rest_framework.test import APIClient

from companies.models import Company, CompanyUser
from integrations import google_oauth as oauth
from integrations.google_models import GoogleGrant
from orchestrator.core.agent_registry import specialist_registry
from orchestrator.core.gmail_agent import SendRequest, approval_review, send
from orchestrator.core.specialist_dispatch import DispatchFailure, dispatch_real


@override_settings(
    GOOGLE_OAUTH_CLIENT_ID='synthetic-client', GOOGLE_OAUTH_CLIENT_SECRET='synthetic-secret',
    GOOGLE_OAUTH_REDIRECT_URI='http://localhost:8000/api/v1/integrations/google/callback/',
    GOOGLE_OAUTH_TOKEN_ENCRYPTION_KEY=Fernet.generate_key().decode(),
)
class GoogleOAuthTests(TestCase):
    def setUp(self):
        users = get_user_model()
        self.user = users.objects.create_user(username='google-owner')
        self.other = users.objects.create_user(username='google-other')
        self.company = Company.objects.create(name='Test', created_by_user=self.user)
        CompanyUser.objects.create(user=self.user, company=self.company, role=CompanyUser.Role.OWNER)
        CompanyUser.objects.create(user=self.other, company=self.company)
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.base = '/api/v1/integrations/google/'
        self.query = {'company_id': self.company.pk}

    @patch.object(oauth, '_account', return_value='demo@example.com')
    @patch.object(oauth, '_exchange')
    def test_authorize_callback_encryption_isolation_and_replay(self, exchange, account):
        exchange.return_value = {'access_token': 'synthetic-access', 'refresh_token': 'synthetic-refresh',
                                 'expires_in': 3600, 'scope': oauth.GMAIL_READ}
        result = self.client.post(self.base + 'authorize/', self.query, format='json')
        self.assertEqual(result.status_code, 200)
        params = parse_qs(urlparse(result.data['authorization_url']).query)
        self.assertEqual(params['scope'], [f'openid email {oauth.GMAIL_READ}'])
        self.assertEqual(params['code_challenge_method'], ['S256'])
        state = params['state'][0]
        self.assertEqual(self.client.get(self.base + 'callback/', {'state': 'bad', 'code': 'test'}).status_code, 400)
        self.client.cookies['agentix_google_oauth_state'] = state
        self.assertEqual(self.client.get(self.base + 'callback/', {'state': state, 'code': 'test'}).status_code, 200)
        stored = bytes(GoogleGrant.objects.get().encrypted_tokens)
        self.assertNotIn(b'synthetic-refresh', stored)
        self.client.cookies['agentix_google_oauth_state'] = state
        self.assertEqual(self.client.get(self.base + 'callback/', {'state': state, 'code': 'test'}).status_code, 400)
        exchange.assert_called_once()
        self.assertEqual(self.client.get(self.base + 'connection/', self.query).data['email'], 'demo@example.com')
        self.client.force_authenticate(self.other)
        self.assertFalse(self.client.get(self.base + 'connection/', self.query).data['connected'])

    @patch.object(oauth.httpx, 'post')
    @patch.object(oauth, '_exchange')
    def test_refresh_and_disconnect(self, exchange, post):
        GoogleGrant.objects.create(user=self.user, company=self.company, encrypted_tokens=oauth._store({
            'access_token': 'old', 'refresh_token': 'refresh', 'scopes': [oauth.GMAIL_READ],
            'expires_at': 0, 'email': 'demo@example.com',
        }))
        exchange.return_value = {'access_token': 'new', 'expires_in': 3600}
        self.assertEqual(oauth.access_token(self.user.pk, self.company.pk, oauth.GMAIL_READ), 'new')
        post.return_value.status_code = 200
        response = self.client.delete(self.base + f'connection/?company_id={self.company.pk}')
        self.assertEqual(response.data, {'connected': False, 'revoked': True})
        self.assertFalse(GoogleGrant.objects.exists())

    @patch('orchestrator.core.gmail_agent.send_credentials', return_value=('test', 'from@example.com'))
    @patch('orchestrator.core.gmail_agent._request')
    def test_send_receipt_and_uncertain_outcome(self, request, credentials):
        context = SimpleNamespace(user_id=self.user.pk, company_id=self.company.pk)
        draft = SendRequest(to=['to@example.com'], subject='Test', body='Synthetic test.')
        request.return_value = {'id': 'message1'}
        self.assertFalse(send(draft, context, 'one').recovered)
        self.assertTrue(send(draft, context, 'one').recovered)
        request.assert_called_once()
        request.side_effect = oauth.GoogleError('gmail_request_unavailable')
        for _ in range(2):
            with self.assertRaisesMessage(oauth.GoogleError, 'gmail_delivery_unconfirmed'):
                send(draft, context, 'two')
        self.assertEqual(request.call_count, 2)

    @patch('orchestrator.core.specialist_dispatch.gmail.send')
    def test_dispatch_requires_matching_approval(self, send_mail):
        from orchestrator.core.execution_context import ExecutionContext

        context = ExecutionContext(self.user.pk, self.company.pk, frozenset({'gmail.send'}),
                                   permissions=frozenset({'gmail.send'}))
        draft = SendRequest(to=['to@example.com'], bcc=['blind@example.com'],
                            subject='Test', body='Synthetic test.')
        registry = specialist_registry()
        with self.assertRaises(DispatchFailure) as error:
            dispatch_real(registry, 'gmail.send', draft, context)
        self.assertEqual(error.exception.error.code, 'approval_required')
        send_mail.assert_not_called()
        self.assertEqual(approval_review(draft.model_dump())['bcc'], ['blind@example.com'])

class GmailGraphTests(SimpleTestCase):
    def test_gmail_send_approval_preview_and_rejection(self):
        from orchestrator.core.permissions import DatabaseExecutionContext
        from orchestrator.graph.checkpoints import memory_checkpoints
        from orchestrator.graph.conversations import SupervisorConversations
        from orchestrator.graph.console_contract import execution_state

        user = SimpleNamespace(pk=42, is_authenticated=True)
        scope = DatabaseExecutionContext(user, SimpleNamespace(pk=7), 'member')
        inputs = {'to': ['to@example.com'], 'cc': ['cc@example.com'],
                  'bcc': ['bcc@example.com'], 'subject': 'Approval fixture', 'body': 'Exact body.',
                  'attachments': [{'filename': 'demo.txt', 'content_type': 'text/plain',
                                   'content_base64': 'ZGVtbw=='}]}
        planner = Mock()
        planner.invoke.return_value = {
            'parsed': {'outcome': 'plan', 'response': 'Review the message.', 'plan': {
                'goal': 'Review email', 'tasks': [{'task_id': 'mail', 'capability': 'gmail.send',
                                                  'description': 'Review the email', 'inputs': inputs}]}},
            'raw': AIMessage(content=''),
        }
        with patch('orchestrator.graph.conversations._authenticated_scope', return_value=scope), patch(
            'orchestrator.core.specialist_dispatch.gmail.send',
        ) as sender:
            app = SupervisorConversations(specialist_registry(), memory_checkpoints(), mode='real',
                                          grants=lambda _: ({'gmail.send'}, {'gmail.send', 'approvals.decide'}),
                                          planner=planner)
            thread = app.create_thread(user, 7)
            state = app.turn(thread, user, 7, 'Send the fixture email.')
            proposal, = execution_state(state, False, 'real')['pending_approvals']
            self.assertEqual(proposal['review']['to'], inputs['to'])
            self.assertEqual(proposal['review']['cc'], inputs['cc'])
            self.assertEqual(proposal['review']['bcc'], inputs['bcc'])
            self.assertEqual(proposal['review']['subject'], inputs['subject'])
            self.assertEqual(proposal['review']['body'], inputs['body'])
            self.assertEqual(proposal['review']['attachments'][0]['filename'], 'demo.txt')
            sender.assert_not_called()
            result = app.resume(thread, user, 7, approval_id=proposal['approval_id'],
                                execution_id=proposal['execution_id'], approved=False)
            self.assertEqual(result['results']['mail'].error.code, 'approval_rejected')
            sender.assert_not_called()

    @patch('orchestrator.core.gmail_agent.structured_llm')
    @patch('orchestrator.core.gmail_agent.get_llm')
    def test_compose_returns_validated_draft(self, factory, structured):
        from orchestrator.core.gmail_agent import ComposeRequest, compose

        structured.return_value.invoke.return_value = {'subject': 'Welcome', 'body': 'Welcome aboard.'}
        result = compose(ComposeRequest(brief='Welcome the new teammate.'), 42, 7)
        self.assertEqual(result.subject, 'Welcome')
        factory.assert_called_once_with(provider='groq')

    @patch('orchestrator.core.gmail_agent._get')
    @patch('orchestrator.core.gmail_agent.access_token', return_value='synthetic')
    def test_reply_contains_original_thread_headers_and_attachment(self, token, get_message):
        import base64
        from email.message import EmailMessage
        from email import policy
        from email.parser import BytesParser

        from orchestrator.core.gmail_agent import _mime

        original = EmailMessage()
        original['Message-ID'] = '<demo@example.com>'
        get_message.return_value = original, SimpleNamespace(subject='Original', thread_id='thread1')
        draft = SendRequest(to=['to@example.com'], subject='Re: Original', body='Thank you.',
                            reply_to_message_id='message1', attachments=[
                                {'filename': 'demo.txt', 'content_type': 'text/plain', 'content_base64': 'ZGVtbw=='},
                            ])
        payload = _mime(draft, 42, 7, 'sender@example.com')
        message = BytesParser(policy=policy.default).parsebytes(base64.urlsafe_b64decode(payload['raw']))
        self.assertEqual(payload['threadId'], 'thread1')
        self.assertEqual(str(message['In-Reply-To']), '<demo@example.com>')
        self.assertEqual(str(message['From']), 'sender@example.com')
        self.assertEqual(next(message.iter_attachments()).get_payload(decode=True), b'demo')
