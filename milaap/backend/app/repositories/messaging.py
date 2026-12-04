"""Message idempotency and test outbox queries."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.message import Message, MessageChannel, MessageDirection


async def by_gateway_id(session: AsyncSession, gateway_id: str) -> Message | None:
    return await session.scalar(select(Message).where(Message.gateway_message_id == gateway_id))


async def outbox(session: AsyncSession, contact_id: uuid.UUID) -> list[Message]:
    return list(
        (
            await session.scalars(
                select(Message)
                .where(
                    Message.contact_id == contact_id,
                    Message.direction == MessageDirection.OUT,
                    Message.channel == MessageChannel.TEST,
                )
                .order_by(Message.created_at)
            )
        ).all()
    )
