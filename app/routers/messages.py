import uuid
from datetime import datetime
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.dependencies import get_async_db, get_current_user
from app.models.user import User
from app.models.group_member import GroupMember
from app.models.message import Message
from app.schemas.message import MessageResponse, MessageListResponse

router = APIRouter(prefix="/groups/{group_id}/messages", tags=["messages"])

class MessageSearchRequest(BaseModel):
    keyword: Optional[str] = None
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None

async def verify_group_membership(group_id: uuid.UUID, user_id: uuid.UUID, db: AsyncSession):
    """
    Helper function to ensure a user belongs to a target group before accessing messages.
    """
    result = await db.execute(
        select(GroupMember)
        .filter(GroupMember.group_id == group_id, GroupMember.user_id == user_id)
    )
    if not result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not a member of this group."
        )

@router.get("", response_model=MessageListResponse)
async def get_message_history(
    group_id: uuid.UUID,
    limit: int = Query(50, ge=1, le=100, description="Number of messages to retrieve"),
    before: Optional[datetime] = Query(None, description="Only fetch messages created before this timestamp"),
    search: Optional[str] = Query(None, description="Keyword search pattern"),
    db: AsyncSession = Depends(get_async_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve message history for a group, sorted from newest to oldest.
    Supports time-based cursor pagination and search filter queries.
    """
    await verify_group_membership(group_id, current_user.id, db)

    # Base query for messages
    query = (
        select(Message)
        .options(selectinload(Message.sender))
        .filter(Message.group_id == group_id, Message.is_deleted == False)
    )

    # Apply filters
    if before:
        query = query.filter(Message.created_at < before)
    if search:
        query = query.filter(Message.content.ilike(f"%{search}%"))

    # Apply ordering and limit
    query = query.order_by(Message.created_at.desc()).limit(limit)

    # Execute
    result = await db.execute(query)
    messages = result.scalars().all()

    # Get total matching count
    count_query = select(func.count()).select_from(Message).filter(
        Message.group_id == group_id,
        Message.is_deleted == False
    )
    if before:
        count_query = count_query.filter(Message.created_at < before)
    if search:
        count_query = count_query.filter(Message.content.ilike(f"%{search}%"))
    
    total_result = await db.execute(count_query)
    total = total_result.scalar_one()

    # Formulate response
    response_messages = [
        MessageResponse(
            id=m.id,
            group_id=m.group_id,
            sender_id=m.sender_id,
            sender_username=m.sender.username,
            content=m.content,
            created_at=m.created_at,
            updated_at=m.updated_at,
            is_deleted=m.is_deleted
        )
        for m in messages
    ]

    return MessageListResponse(total=total, messages=response_messages)

@router.post("/search", response_model=List[MessageResponse])
async def search_messages(
    group_id: uuid.UUID,
    search_req: MessageSearchRequest,
    db: AsyncSession = Depends(get_async_db),
    current_user: User = Depends(get_current_user)
):
    """
    Perform advanced message search with keyword filtering and date range querying.
    """
    await verify_group_membership(group_id, current_user.id, db)

    query = (
        select(Message)
        .options(selectinload(Message.sender))
        .filter(Message.group_id == group_id, Message.is_deleted == False)
    )

    if search_req.keyword:
        query = query.filter(Message.content.ilike(f"%{search_req.keyword}%"))
    if search_req.date_from:
        query = query.filter(Message.created_at >= search_req.date_from)
    if search_req.date_to:
        query = query.filter(Message.created_at <= search_req.date_to)

    query = query.order_by(Message.created_at.desc())

    result = await db.execute(query)
    messages = result.scalars().all()

    return [
        MessageResponse(
            id=m.id,
            group_id=m.group_id,
            sender_id=m.sender_id,
            sender_username=m.sender.username,
            content=m.content,
            created_at=m.created_at,
            updated_at=m.updated_at,
            is_deleted=m.is_deleted
        )
        for m in messages
    ]

@router.delete("/{message_id}")
async def delete_message(
    group_id: uuid.UUID,
    message_id: uuid.UUID,
    db: AsyncSession = Depends(get_async_db),
    current_user: User = Depends(get_current_user)
):
    """
    Soft-delete a message. Only the original sender can delete their message.
    """
    await verify_group_membership(group_id, current_user.id, db)

    result = await db.execute(select(Message).filter(Message.id == message_id, Message.group_id == group_id))
    message = result.scalar_one_or_none()
    if not message:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Message not found."
        )

    # Enforce sender permissions
    if message.sender_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to delete this message."
        )

    # Perform soft delete
    message.is_deleted = True
    await db.commit()

    return {"message": "Message deleted"}
