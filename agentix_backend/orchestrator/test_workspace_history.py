from uuid import uuid4

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from companies.models import Company, CompanyUser
from .models import WorkspaceConversation, WorkspaceMessage


class WorkspaceHistoryTests(APITestCase):
    def setUp(self):
        users = get_user_model()
        self.owner = users.objects.create_user(username='workspace-owner')
        self.peer = users.objects.create_user(username='workspace-peer')
        self.outsider = users.objects.create_user(username='workspace-outsider')
        self.company = Company.objects.create(name='Workspace', created_by_user=self.owner)
        self.other = Company.objects.create(name='Other', created_by_user=self.outsider)
        for user, company in [(self.owner, self.company), (self.peer, self.company), (self.owner, self.other)]:
            CompanyUser.objects.create(user=user, company=company)
        self.list_url = reverse('workspace-conversations', args=[self.company.pk])
        self.authenticate(self.owner)

    def authenticate(self, user):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {RefreshToken.for_user(user).access_token}')

    def create_chat(self):
        response = self.client.post(self.list_url, {}, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['title'], 'New chat')
        chat_id = response.data['id']
        return (reverse('workspace-conversation', args=[self.company.pk, chat_id]),
                reverse('workspace-messages', args=[self.company.pk, chat_id]), chat_id)

    def test_crud_and_message_persistence_across_auth_sessions(self):
        detail, messages, chat = self.create_chat()
        self.assertEqual(self.client.patch(detail, {'title': 'Planning'}, format='json').status_code, 200)
        for role in ['user', 'assistant']:
            data = {'client_id': str(uuid4()), 'role': role, 'content': f'Synthetic {role}'}
            self.assertEqual(self.client.post(messages, data, format='json').status_code, 201)
            self.assertEqual(self.client.post(messages, data, format='json').status_code, 200)
            self.assertEqual(self.client.post(messages, dict(data, content='Changed'), format='json').status_code, 409)
        self.client.credentials()
        self.assertEqual(self.client.get(messages).status_code, 401)
        self.authenticate(self.owner)
        self.assertEqual(self.client.get(self.list_url).data['results'][0]['title'], 'Planning')
        self.assertEqual([item['role'] for item in self.client.get(messages).data['results']], ['assistant', 'user'])
        self.assertEqual(self.client.delete(detail).status_code, 204)
        self.assertFalse(WorkspaceMessage.objects.filter(conversation_id=chat).exists())

    def test_membership_owner_and_company_scope(self):
        detail, messages, chat = self.create_chat()
        foreign_url = reverse('workspace-messages', args=[self.other.pk, chat])
        self.assertEqual(self.client.get(foreign_url).status_code, 404)
        self.authenticate(self.peer)
        self.assertEqual(self.client.get(self.list_url).data['results'], [])
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(self.client.patch(detail, {'title': 'Peer'}, format='json').status_code, 404)
        self.assertEqual(self.client.delete(detail).status_code, 404)
        self.assertEqual(self.client.post(messages, {}, format='json').status_code, 404)
        self.authenticate(self.outsider)
        self.assertEqual(self.client.get(self.list_url).status_code, 404)
        self.assertEqual(self.client.post(self.list_url, {}, format='json').status_code, 404)
        self.authenticate(self.owner)
        CompanyUser.objects.filter(company=self.company, user=self.owner).delete()
        self.assertEqual(self.client.get(messages).status_code, 404)

    def test_cursor_paginates_conversations_and_messages(self):
        _, messages, chat = self.create_chat()
        WorkspaceConversation.objects.bulk_create([
            WorkspaceConversation(user=self.owner, company=self.company, title=str(i)) for i in range(26)
        ])
        WorkspaceMessage.objects.bulk_create([
            WorkspaceMessage(conversation_id=chat, client_id=uuid4(), role='user', content=str(i)) for i in range(32)
        ])
        for url, key, count in [(self.list_url, 'id', 27), (messages, 'client_id', 32)]:
            first = self.client.get(url).data
            second = self.client.get(first['next']).data
            combined = first['results'] + second['results']
            self.assertEqual(len(combined), count)
            self.assertEqual(len({row[key] for row in combined}), count)
            self.assertIsNone(second['next'])
