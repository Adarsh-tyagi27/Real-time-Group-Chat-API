import uuid
import json
from datetime import datetime
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query, Depends
from jose import jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.connection_manager import manager
from app.core.dependencies import get_async_db
from app.models.user import User
from app.models.group_member import GroupMember
from app.models.message import Message
from app.schemas.ws import (
    WSChatMessageIn, WSTypingIn,
    WSMessageBroadcast, WSTypingBroadcast,
    WSUserJoinedBroadcast, WSUserLeftBroadcast
)

router = APIRouter(prefix="/ws", tags=["websocket"])

@router.websocket("/groups/{group_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    group_id: uuid.UUID,
    token: str = Query(..., description="JWT Access Token"),
    db: AsyncSession = Depends(get_async_db)
):
    """
    WebSocket endpoint for real-time group communication.
    Authenticates user, verifies group membership, and runs the duplex broadcast loop.
    """
    # 1. Decode JWT Token and extract User ID
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id_str: str = payload.get("sub")
        if user_id_str is None:
            await websocket.close(code=4003)  # Forbidden
            return
        user_id = uuid.UUID(user_id_str)
    except Exception:
        await websocket.close(code=4003)  # Forbidden
        return

    # 2. Verify User existence and active status
    user_result = await db.execute(select(User).filter(User.id == user_id))
    user = user_result.scalar_one_or_none()
    if not user or not user.is_active:
        await websocket.close(code=4003)
        return

    # 3. Verify User belongs to the target Group
    member_result = await db.execute(
        select(GroupMember).filter(GroupMember.group_id == group_id, GroupMember.user_id == user_id)
    )
    if not member_result.scalar_one_or_none():
        await websocket.close(code=4003)
        return

    # 4. Accept connection and register under ConnectionManager
    await manager.connect(group_id, user.id, websocket)

    # 5. Broadcast "user_joined" event to the group
    joined_event = WSUserJoinedBroadcast(
        username=user.username,
        timestamp=datetime.utcnow()
    )
    await manager.broadcast(group_id, joined_event.model_dump(mode="json"))

    try:
        # 6. Infinite loop to process client frames
        while True:
            data = await websocket.receive_text()
            try:
                event_json = json.loads(data)
                event_type = event_json.get("type")

                if event_type == "message":
                    # Validate client input message
                    incoming_msg = WSChatMessageIn(**event_json)

                    # Persist message to database
                    db_message = Message(
                        group_id=group_id,
                        sender_id=user.id,
                        content=incoming_msg.content,
                        created_at=datetime.utcnow()
                    )
                    db.add(db_message)
                    await db.commit()
                    await db.refresh(db_message)

                    # Broadcast the saved message with DB-assigned ID and timestamp
                    broadcast_msg = WSMessageBroadcast(
                        id=db_message.id,
                        sender_id=user.id,
                        sender_username=user.username,
                        content=db_message.content,
                        created_at=db_message.created_at
                    )
                    await manager.broadcast(group_id, broadcast_msg.model_dump(mode="json"))

                elif event_type == "typing":
                    # Validate typing indicator frame
                    incoming_typing = WSTypingIn(**event_json)

                    # Broadcast typing status
                    broadcast_typing = WSTypingBroadcast(
                        username=user.username,
                        is_typing=incoming_typing.is_typing
                    )
                    await manager.broadcast(group_id, broadcast_typing.model_dump(mode="json"))

                else:
                    await websocket.send_json({"error": "Unsupported event type"})

            except (json.JSONDecodeError, ValueError):
                # Send error back to the user or ignore malformed frames
                await websocket.send_json({"error": "Invalid frame structure"})

    except WebSocketDisconnect:
        # 7. Deregister connection on disconnect
        manager.disconnect(group_id, user.id)

        # 8. Broadcast "user_left" event
        left_event = WSUserLeftBroadcast(
            username=user.username
        )
        await manager.broadcast(group_id, left_event.model_dump(mode="json"))
