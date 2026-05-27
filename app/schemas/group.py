import uuid
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field

class GroupBase(BaseModel):
    name: str = Field(..., max_length=100, min_length=1, description="Group name must be between 1 and 100 characters")
    description: Optional[str] = Field(None, description="Optional description of the chat group")

class GroupCreate(GroupBase):
    pass

class GroupMemberResponse(BaseModel):
    user_id: uuid.UUID
    username: str
    joined_at: datetime
    is_online: bool

    model_config = ConfigDict(from_attributes=True)

class GroupResponse(GroupBase):
    id: uuid.UUID
    created_by: uuid.UUID
    created_by_username: str
    created_at: datetime
    updated_at: datetime
    member_count: int
    members: Optional[List[GroupMemberResponse]] = None

    model_config = ConfigDict(from_attributes=True)
