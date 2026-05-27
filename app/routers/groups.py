import uuid
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.dependencies import get_async_db, get_current_user
from app.core.connection_manager import manager
from app.models.user import User
from app.models.group import Group
from app.models.group_member import GroupMember
from app.schemas.group import GroupCreate, GroupResponse, GroupMemberResponse

router = APIRouter(prefix="/groups", tags=["groups"])

@router.post("", response_model=GroupResponse, status_code=status.HTTP_201_CREATED)
async def create_group(
    group_in: GroupCreate,
    db: AsyncSession = Depends(get_async_db),
    current_user: User = Depends(get_current_user)
):
    """
    Create a new group and automatically add the creator as the first member.
    """
    # Create group
    new_group = Group(
        name=group_in.name,
        description=group_in.description,
        created_by=current_user.id
    )
    db.add(new_group)
    await db.flush()  # Obtain group ID before inserting membership

    # Auto join creator
    creator_membership = GroupMember(
        group_id=new_group.id,
        user_id=current_user.id
    )
    db.add(creator_membership)
    await db.commit()

    # Eagerly load relations for response serialization
    result = await db.execute(
        select(Group)
        .options(
            selectinload(Group.creator),
            selectinload(Group.members).selectinload(GroupMember.user)
        )
        .filter(Group.id == new_group.id)
    )
    group = result.scalar_one()

    # Formulate response
    members_list = [
        GroupMemberResponse(
            user_id=member.user.id,
            username=member.user.username,
            joined_at=member.joined_at,
            is_online=manager.is_user_online(group.id, member.user_id)
        )
        for member in group.members
    ]

    return GroupResponse(
        id=group.id,
        name=group.name,
        description=group.description,
        created_by=group.created_by,
        created_by_username=group.creator.username,
        created_at=group.created_at,
        updated_at=group.updated_at,
        member_count=len(members_list),
        members=members_list
    )

@router.get("", response_model=List[GroupResponse])
async def get_my_groups(
    db: AsyncSession = Depends(get_async_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve all groups the current authenticated user belongs to.
    """
    # Find groups where user is listed as a member
    result = await db.execute(
        select(Group)
        .join(GroupMember)
        .options(
            selectinload(Group.creator),
            selectinload(Group.members).selectinload(GroupMember.user)
        )
        .filter(GroupMember.user_id == current_user.id)
    )
    groups = result.scalars().all()

    response_list = []
    for group in groups:
        members_list = [
            GroupMemberResponse(
                user_id=member.user.id,
                username=member.user.username,
                joined_at=member.joined_at,
                is_online=manager.is_user_online(group.id, member.user_id)
            )
            for member in group.members
        ]
        response_list.append(
            GroupResponse(
                id=group.id,
                name=group.name,
                description=group.description,
                created_by=group.created_by,
                created_by_username=group.creator.username,
                created_at=group.created_at,
                updated_at=group.updated_at,
                member_count=len(members_list),
                members=members_list
            )
        )
    return response_list

@router.get("/{id}", response_model=GroupResponse)
async def get_group_details(
    id: uuid.UUID,
    db: AsyncSession = Depends(get_async_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve details of a specific group, including its member list and presence status.
    Protected to group members only.
    """
    # Check if user is a member of the group
    member_check = await db.execute(
        select(GroupMember)
        .filter(GroupMember.group_id == id, GroupMember.user_id == current_user.id)
    )
    if not member_check.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not a member of this group."
        )

    # Fetch group with eager relations
    result = await db.execute(
        select(Group)
        .options(
            selectinload(Group.creator),
            selectinload(Group.members).selectinload(GroupMember.user)
        )
        .filter(Group.id == id)
    )
    group = result.scalar_one_or_none()
    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Group not found."
        )

    members_list = [
        GroupMemberResponse(
            user_id=member.user.id,
            username=member.user.username,
            joined_at=member.joined_at,
            is_online=manager.is_user_online(group.id, member.user_id)
        )
        for member in group.members
    ]

    return GroupResponse(
        id=group.id,
        name=group.name,
        description=group.description,
        created_by=group.created_by,
        created_by_username=group.creator.username,
        created_at=group.created_at,
        updated_at=group.updated_at,
        member_count=len(members_list),
        members=members_list
    )

@router.post("/{id}/join")
async def join_group(
    id: uuid.UUID,
    db: AsyncSession = Depends(get_async_db),
    current_user: User = Depends(get_current_user)
):
    """
    Join an open group.
    """
    # Verify group exists
    group_check = await db.execute(select(Group).filter(Group.id == id))
    if not group_check.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Group not found."
        )

    # Check if already a member
    member_check = await db.execute(
        select(GroupMember)
        .filter(GroupMember.group_id == id, GroupMember.user_id == current_user.id)
    )
    if member_check.scalar_one_or_none():
        return {"message": "Already a member of this group."}

    # Add membership
    membership = GroupMember(group_id=id, user_id=current_user.id)
    db.add(membership)
    await db.commit()
    return {"message": "Joined successfully"}

@router.delete("/{id}/leave")
async def leave_group(
    id: uuid.UUID,
    db: AsyncSession = Depends(get_async_db),
    current_user: User = Depends(get_current_user)
):
    """
    Leave a group.
    """
    # Verify membership exists
    result = await db.execute(
        select(GroupMember)
        .filter(GroupMember.group_id == id, GroupMember.user_id == current_user.id)
    )
    membership = result.scalar_one_or_none()
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You are not a member of this group."
        )

    # Remove membership
    await db.execute(
        delete(GroupMember)
        .filter(GroupMember.group_id == id, GroupMember.user_id == current_user.id)
    )
    await db.commit()
    return {"message": "Left group"}
