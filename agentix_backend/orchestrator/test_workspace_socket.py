import asyncio
import json
import os
from contextlib import asynccontextmanager
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from asgiref.testing import ApplicationCommunicator
from channels.db import database_sync_to_async
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TransactionTestCase, override_settings
from rest_framework_simplejwt.tokens import RefreshToken

from companies.models import Company, CompanyUser
from config.asgi import application
from .models import WorkspaceConversation, WorkspaceMessage, WorkspaceRun, WorkspaceRunEvent
from .workspace_events import WorkspaceEvent, publish_workspace_event
from .workspace_runs import envelope


def channel_layer():
    url = os.environ.get('AGENTIX_TEST_REDIS_URL')
    if not url:
        return {'BACKEND': 'channels.layers.InMemoryChannelLayer'}
    config = settings.CHANNEL_LAYERS['default']['CONFIG']
    host = {**config['hosts'][0], 'address': url}
    return {'BACKEND': 'channels_redis.core.RedisChannelLayer',
            'CONFIG': {'hosts': [host], 'prefix': f'agentix-ws-test-{uuid4().hex}', 'expiry': 5, 'group_expiry': 10}}


@override_settings(CHANNEL_LAYERS={'default': channel_layer()})
class WorkspaceSocketTests(TransactionTestCase):
    def setUp(self):
        users = get_user_model()
        self.owner = users.objects.create_user(username='socket-owner')
        self.peer = users.objects.create_user(username='socket-peer')
        self.other = users.objects.create_user(username='socket-other')
        self.company = Company.objects.create(name='One', created_by_user=self.owner)
        other_company = Company.objects.create(name='Two', created_by_user=self.other)
        for user, company in [(self.owner, self.company), (self.peer, self.company), (self.other, other_company)]:
            CompanyUser.objects.create(user=user, company=company)
        self.chat = WorkspaceConversation.objects.create(user=self.owner, company=self.company, title='Private')
        self.owner_token = str(RefreshToken.for_user(self.owner).access_token)
        self.peer_token = str(RefreshToken.for_user(self.peer).access_token)
        self.other_token = str(RefreshToken.for_user(self.other).access_token)
        self.refresh = str(RefreshToken.for_user(self.owner))

    @asynccontextmanager
    async def socket(self, token=None, *, origin=b'http://localhost:5173', query=b''):
        headers = [(b'origin', origin)]
        if token:
            headers.append((b'authorization', f'Bearer {token}'.encode()))
        ws = ApplicationCommunicator(application, {
            'type': 'websocket', 'path': '/ws/chat/', 'headers': headers,
            'query_string': query, 'subprotocols': [],
        })
        await ws.send_input({'type': 'websocket.connect'})
        try:
            yield ws, await ws.receive_output(timeout=3)
        finally:
            await ws.send_input({'type': 'websocket.disconnect', 'code': 1000})
            await ws.wait(timeout=3)

    async def send(self, ws, **payload):
        await ws.send_input({'type': 'websocket.receive', 'text': json.dumps(payload)})

    async def event(self, ws):
        return WorkspaceEvent.model_validate_json((await ws.receive_output(timeout=3))['text'])

    async def subscribe(self, ws):
        await self.send(ws, type='subscribe', conversation_id=str(self.chat.pk))
        return await self.event(ws)

    async def test_header_auth_subscription_delivery_heartbeat_and_reconnect(self):
        run = uuid4()
        for _ in range(2):
            async with self.socket(self.owner_token) as (ws, handshake):
                self.assertEqual(handshake['type'], 'websocket.accept')
                self.assertEqual((await self.event(ws)).event_type, 'chat.ready')
                self.assertEqual((await self.subscribe(ws)).conversation_id, self.chat.pk)
                await self.send(ws, type='ping')
                self.assertEqual((await self.event(ws)).event_type, 'chat.pong')
                event = WorkspaceEvent(conversation_id=self.chat.pk, run_id=run, event_type='run.started')
                await publish_workspace_event(event)
                self.assertEqual(await self.event(ws), event)
                await self.send(ws, type='unsubscribe')
                self.assertEqual((await self.event(ws)).event_type, 'chat.unsubscribed')
                await publish_workspace_event(event)
                self.assertTrue(await ws.receive_nothing(timeout=0.12))

    async def test_browser_auth_then_peer_and_foreign_company_are_denied(self):
        for token in [self.peer_token, self.other_token]:
            async with self.socket() as (ws, handshake):
                self.assertEqual(handshake['type'], 'websocket.accept')
                await self.send(ws, type='authenticate', access_token=token)
                self.assertEqual((await self.event(ws)).event_type, 'chat.ready')
                result = await self.subscribe(ws)
                self.assertEqual(result.data['code'], 'conversation_unavailable')
                await publish_workspace_event(WorkspaceEvent(conversation_id=self.chat.pk, event_type='run.started'))
                self.assertTrue(await ws.receive_nothing(timeout=0.12))

    async def test_invalid_credentials_origin_and_query_auth_rejected(self):
        for token in ['malformed', self.refresh]:
            async with self.socket(token) as (_, handshake):
                self.assertEqual(handshake, {'type': 'websocket.close', 'code': 4401})
        async with self.socket(self.owner_token, origin=b'https://untrusted.example') as (_, handshake):
            self.assertEqual(handshake['type'], 'websocket.close')
        async with self.socket(query=b'token=not-a-real-token') as (_, handshake):
            self.assertEqual(handshake, {'type': 'websocket.close', 'code': 4400})
        async with self.socket() as (ws, _):
            await self.send(ws, type='ping')
            self.assertEqual(await ws.receive_output(timeout=3), {'type': 'websocket.close', 'code': 4401})

    async def test_unauthenticated_socket_times_out(self):
        with patch('orchestrator.workspace_socket.AUTH_TIMEOUT', 0.05):
            async with self.socket() as (ws, handshake):
                self.assertEqual(handshake['type'], 'websocket.accept')
                self.assertEqual(await ws.receive_output(timeout=3), {'type': 'websocket.close', 'code': 4401})

    async def test_idle_socket_survives_a_redis_blocking_poll(self):
        async with self.socket(self.owner_token) as (ws, _):
            await self.event(ws)
            await asyncio.sleep(5.2)
            await self.send(ws, type='ping')
            self.assertEqual((await self.event(ws)).event_type, 'chat.pong')

    async def test_replay_reconnect_and_out_of_order_notifications(self):
        run = await WorkspaceRun.objects.acreate(conversation=self.chat, request_id=uuid4(), prompt='Synthetic')
        first = await WorkspaceRunEvent.objects.acreate(run=run, conversation=self.chat, event_type='run.queued')
        second = await WorkspaceRunEvent.objects.acreate(run=run, conversation=self.chat, event_type='run.started')
        async with self.socket(self.owner_token) as (ws, _):
            await self.event(ws)
            await self.send(ws, type='subscribe', conversation_id=str(self.chat.pk), after_event_id=first.pk)
            self.assertEqual((await self.event(ws)).event_type, 'chat.subscribed')
            self.assertEqual((await self.event(ws)).event_id, second.pk)
            third = await WorkspaceRunEvent.objects.acreate(run=run, conversation=self.chat, event_type='agent_started')
            fourth = await WorkspaceRunEvent.objects.acreate(run=run, conversation=self.chat, event_type='agent_completed')
            await publish_workspace_event(envelope(fourth))
            await publish_workspace_event(envelope(third))
            self.assertEqual([(await self.event(ws)).event_id, (await self.event(ws)).event_id], [third.pk, fourth.pk])
            self.assertTrue(await ws.receive_nothing(timeout=0.12))

    async def test_terminal_response_replays_after_client_misses_notification(self):
        run = await WorkspaceRun.objects.acreate(
            conversation=self.chat, request_id=uuid4(), prompt='Synthetic response delivery',
            status=WorkspaceRun.Status.FAILED,
        )
        queued = await WorkspaceRunEvent.objects.acreate(
            run=run, conversation=self.chat, event_type='run.queued',
        )
        response = 'The Supervisor could not complete this run.'
        message = await WorkspaceMessage.objects.acreate(
            conversation=self.chat, client_id=uuid4(), role='assistant', content=response,
        )
        terminal = await WorkspaceRunEvent.objects.acreate(
            run=run, conversation=self.chat, event_type='run.failed',
            data={'message_id': str(message.client_id), 'text': response, 'error_code': 'execution_failed'},
        )

        async with self.socket(self.owner_token) as (ws, _):
            await self.event(ws)
            await self.send(ws, type='subscribe', conversation_id=str(self.chat.pk),
                            after_event_id=queued.pk, ack_replay=True)
            self.assertEqual((await self.event(ws)).event_type, 'chat.subscribed')
            replayed = await self.event(ws)
            self.assertEqual(replayed.event_id, terminal.pk)
            self.assertEqual(replayed.event_type, 'run.failed')
            self.assertEqual(replayed.data['text'], response)
            ack = await self.event(ws)
            self.assertEqual(ack.event_type, 'chat.replay_complete')

    async def test_pending_approval_replays_after_reconnect(self):
        run = await WorkspaceRun.objects.acreate(
            conversation=self.chat, request_id=uuid4(), prompt='Create project', status=WorkspaceRun.Status.WAITING,
        )
        first = await WorkspaceRunEvent.objects.acreate(run=run, conversation=self.chat, event_type='run.started')
        async with self.socket(self.owner_token) as (ws, _):
            await self.event(ws)
            await self.subscribe(ws)
            self.assertEqual((await self.event(ws)).event_id, first.pk)
        pending = await WorkspaceRunEvent.objects.acreate(
            run=run, conversation=self.chat, event_type='approval_requested',
            data={'approval_id': 'saved-approval', 'review': {'project_name': 'Demo'}},
        )
        async with self.socket(self.owner_token) as (ws, _):
            await self.event(ws)
            await self.send(ws, type='subscribe', conversation_id=str(self.chat.pk), after_event_id=first.pk)
            await self.event(ws)
            replayed = await self.event(ws)
            self.assertEqual(replayed.event_id, pending.pk)
            self.assertEqual(replayed.event_type, 'approval_requested')
            self.assertEqual(replayed.data, pending.data)

    async def test_opt_in_replay_ack_follows_all_pages(self):
        run = await WorkspaceRun.objects.acreate(
            conversation=self.chat, request_id=uuid4(), prompt='Read project',
        )
        events = await WorkspaceRunEvent.objects.abulk_create([
            WorkspaceRunEvent(run=run, conversation=self.chat, event_type='run.started'),
            WorkspaceRunEvent(run=run, conversation=self.chat, event_type='agent_completed'),
        ])
        with patch('orchestrator.workspace_socket.REPLAY_PAGE_SIZE', 1):
            async with self.socket(self.owner_token) as (ws, _):
                await self.event(ws)
                await self.send(ws, type='subscribe', conversation_id=str(self.chat.pk), ack_replay=True)
                self.assertEqual((await self.event(ws)).event_type, 'chat.subscribed')
                self.assertEqual((await self.event(ws)).event_id, events[0].pk)
                self.assertEqual((await self.event(ws)).event_type, 'chat.replay_more')
                await self.send(ws, type='replay')
                self.assertEqual((await self.event(ws)).event_id, events[1].pk)
                ack = await self.event(ws)
                self.assertEqual(ack.event_type, 'chat.replay_complete')
                self.assertEqual(ack.data['after_event_id'], events[1].pk)

    async def test_token_expiration_and_membership_revocation(self):
        pair = await database_sync_to_async(RefreshToken.for_user)(self.owner)
        short = pair.access_token
        short.set_exp(lifetime=timedelta(seconds=2))
        async with self.socket(str(short)) as (ws, _):
            self.assertEqual((await self.event(ws)).event_type, 'chat.ready')
            self.assertEqual(await ws.receive_output(timeout=3), {'type': 'websocket.close', 'code': 4401})

        async with self.socket(self.owner_token) as (ws, _):
            await self.event(ws)
            await self.subscribe(ws)
            await database_sync_to_async(CompanyUser.objects.filter(user=self.owner, company=self.company).delete)()
            await publish_workspace_event(WorkspaceEvent(conversation_id=self.chat.pk, event_type='run.started'))
            self.assertEqual(await ws.receive_output(timeout=3), {'type': 'websocket.close', 'code': 4403})
