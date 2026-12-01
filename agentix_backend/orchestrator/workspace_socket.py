"""Authenticated WebSocket transport. This consumer never runs agents or writes transcripts."""
import asyncio
import json
from contextlib import suppress
from time import time
from uuid import UUID

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from redis.exceptions import RedisError
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication

from .models import WorkspaceConversation, WorkspaceRunEvent
from .workspace_events import WorkspaceEvent, conversation_group
from .workspace_runs import envelope


AUTH_TIMEOUT = 5
MAX_FRAME_LENGTH = 8192
REPLAY_PAGE_SIZE = 100


@database_sync_to_async
def replay_page(user_id, conversation_id, after):
    rows = WorkspaceRunEvent.objects.filter(
        conversation_id=conversation_id, id__gt=after,
        conversation__user_id=user_id, conversation__user__is_active=True,
        conversation__company__memberships__user_id=user_id,
    ).order_by('id')[:REPLAY_PAGE_SIZE + 1]
    return [envelope(row) for row in rows]


@database_sync_to_async
def authenticate_access(token):
    backend = JWTAuthentication()
    try:
        validated = backend.get_validated_token(token)
        user = backend.get_user(validated)
    except AuthenticationFailed:
        return None
    expiration = validated.get('exp')
    if type(expiration) is not int or expiration <= time():
        return None
    return user.pk, expiration


@database_sync_to_async
def may_subscribe(user_id, conversation_id):
    return WorkspaceConversation.objects.filter(
        pk=conversation_id, user_id=user_id, user__is_active=True,
        company__memberships__user_id=user_id,
    ).exists()


class WorkspaceSocket(AsyncWebsocketConsumer):
    async def connect(self):
        self.identity = None
        self.conversation_id = None
        self.event_cursor = 0
        self.replay_ack_pending = False
        self.deadline = None
        self.timed_out = False
        if self.scope.get('query_string'):
            await self.close(code=4400)
            return
        headers = [value for key, value in self.scope['headers'] if key == b'authorization']
        if headers:
            backend = JWTAuthentication()
            try:
                token = backend.get_raw_token(headers[0]) if len(headers) == 1 else None
            except AuthenticationFailed:
                token = None
            self.identity = await authenticate_access(token) if token else None
            if self.identity is None:
                await self.close(code=4401)
                return
        await self.accept()
        if self.identity:
            await self.authenticated()
        else:
            self.deadline = asyncio.create_task(self.close_after(AUTH_TIMEOUT))

    async def close_after(self, delay):
        await asyncio.sleep(max(0, delay))
        self.timed_out = True
        await self.close(code=4401)

    async def authenticated(self):
        if self.deadline:
            self.deadline.cancel()
        self.deadline = asyncio.create_task(self.close_after(self.identity[1] - time()))
        await self.reply('chat.ready')

    async def disconnect(self, code):
        if self.deadline:
            self.deadline.cancel()
            with suppress(asyncio.CancelledError):
                await self.deadline
        with suppress(RedisError):
            await self.unsubscribe()

    async def unsubscribe(self):
        if self.conversation_id:
            await self.channel_layer.group_discard(conversation_group(self.conversation_id), self.channel_name)
            self.conversation_id = None

    async def reply(self, event_type, *, data=None):
        event = WorkspaceEvent(
            conversation_id=self.conversation_id, event_type=event_type, data=data or {},
        )
        await self.send(text_data=event.model_dump_json())

    async def receive(self, text_data=None, bytes_data=None):
        if self.timed_out:
            return
        if text_data is None or len(text_data) > MAX_FRAME_LENGTH:
            await self.close(code=4400)
            return
        try:
            frame = json.loads(text_data)
        except (ValueError, RecursionError):
            frame = None
        if not isinstance(frame, dict):
            await self.close(code=4400)
            return
        action = frame.get('type')
        if not self.identity:
            token = frame.get('access_token')
            if action != 'authenticate' or not isinstance(token, str):
                await self.close(code=4401)
                return
            self.identity = await authenticate_access(token)
            if self.timed_out:
                return
            if not self.identity:
                await self.close(code=4401)
                return
            await self.authenticated()
            return
        if self.identity[1] <= time():
            await self.close(code=4401)
            return
        try:
            if action == 'ping':
                await self.reply('chat.pong')
            elif action == 'unsubscribe':
                await self.unsubscribe()
                await self.reply('chat.unsubscribed')
            elif action == 'subscribe':
                await self.subscribe(frame.get('conversation_id'), frame.get('after_event_id', 0),
                                     ack_replay=frame.get('ack_replay') is True)
            elif action == 'replay' and self.conversation_id:
                if await self.authorize_delivery():
                    await self.send_replay_page()
            else:
                await self.reply('chat.error', data={'code': 'unsupported_action'})
        except RedisError:
            await self.close(code=1011)

    async def subscribe(self, value, after, *, ack_replay=False):
        if type(after) is not int or not 0 <= after < 2**63:
            await self.reply('chat.error', data={'code': 'invalid_event_cursor'})
            return
        try:
            conversation_id = UUID(value) if isinstance(value, str) else None
        except ValueError:
            conversation_id = None
        if not conversation_id or not await may_subscribe(self.identity[0], conversation_id):
            await self.reply('chat.error', data={'code': 'conversation_unavailable'})
            return
        if conversation_id != self.conversation_id:
            await self.unsubscribe()
            await self.channel_layer.group_add(conversation_group(conversation_id), self.channel_name)
            self.conversation_id = conversation_id
        self.event_cursor = after
        self.replay_ack_pending = ack_replay
        await self.reply('chat.subscribed')
        await self.send_replay_page()

    async def send_replay_page(self):
        events = await replay_page(self.identity[0], self.conversation_id, self.event_cursor)
        for event in events[:REPLAY_PAGE_SIZE]:
            if self.timed_out or self.identity[1] <= time():
                return
            await self.send(text_data=event.model_dump_json())
            self.event_cursor = event.event_id
        if len(events) > REPLAY_PAGE_SIZE:
            await self.reply('chat.replay_more', data={'after_event_id': self.event_cursor})
        elif self.replay_ack_pending:
            self.replay_ack_pending = False
            await self.reply('chat.replay_complete', data={'after_event_id': self.event_cursor})

    async def authorize_delivery(self):
        if await may_subscribe(self.identity[0], self.conversation_id):
            return True
        with suppress(RedisError):
            await self.unsubscribe()
        await self.close(code=4403)
        return False

    async def workspace_event(self, message):
        event = WorkspaceEvent.model_validate(message['event'])
        if self.timed_out or not self.identity or not self.conversation_id or event.conversation_id != self.conversation_id:
            return
        if self.identity[1] <= time():
            await self.close(code=4401)
            return
        # Check revocation and deletion again before releasing any payload.
        if not await self.authorize_delivery():
            return
        if event.event_id is None:
            await self.send(text_data=event.model_dump_json())
        elif event.event_id > self.event_cursor:
            # Redis is a wake-up signal. PostgreSQL determines ordering and fills gaps.
            await self.send_replay_page()
