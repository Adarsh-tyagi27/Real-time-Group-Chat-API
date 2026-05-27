import uuid
from datetime import datetime
from typing import Literal, Union
from pydantic import BaseModel

# --- Client-to-Server Event Schemas ---

class WSChatMessageIn(BaseModel):
    type: Literal["message"]
    content: str

class WSTypingIn(BaseModel):
    type: Literal["typing"]
    is_typing: bool

# Union type for parsing incoming WebSocket events
WSIncomingEvent = Union[WSChatMessageIn, WSTypingIn]


# --- Server-to-Client Broadcast Schemas ---

class WSMessageBroadcast(BaseModel):
    type: Literal["message"] = "message"
    id: uuid.UUID
    sender_id: uuid.UUID
    sender_username: str
    content: str
    created_at: datetime

class WSTypingBroadcast(BaseModel):
    type: Literal["typing"] = "typing"
    username: str
    is_typing: bool

class WSUserJoinedBroadcast(BaseModel):
    type: Literal["user_joined"] = "user_joined"
    username: str
    timestamp: datetime

class WSUserLeftBroadcast(BaseModel):
    type: Literal["user_left"] = "user_left"
    username: str

# Union type representing any broadcast event
WSOutgoingEvent = Union[WSMessageBroadcast, WSTypingBroadcast, WSUserJoinedBroadcast, WSUserLeftBroadcast]
