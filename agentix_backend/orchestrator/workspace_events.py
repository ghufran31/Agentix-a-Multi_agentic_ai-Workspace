"""JSON protocol for private workspace notifications."""
from datetime import datetime, timezone
from uuid import UUID

from channels.layers import get_channel_layer
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, JsonValue


class WorkspaceEvent(BaseModel):
    model_config = ConfigDict(extra='forbid')

    conversation_id: UUID | None = None
    run_id: UUID | None = None
    event_id: int | None = Field(default=None, gt=0)
    event_type: str = Field(pattern=r'^[a-z][a-z0-9_.]{0,79}$')
    timestamp: AwareDatetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    data: dict[str, JsonValue] = Field(default_factory=dict)


def conversation_group(conversation_id):
    return f'workspace.chat.{UUID(str(conversation_id)).hex}'


async def publish_workspace_event(event: WorkspaceEvent):
    if event.conversation_id is None:
        raise ValueError('A conversation ID is required for a published event.')
    await get_channel_layer().group_send(
        conversation_group(event.conversation_id),
        {'type': 'workspace.event', 'event': event.model_dump(mode='json')},
    )
