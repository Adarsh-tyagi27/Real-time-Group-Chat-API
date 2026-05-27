import uuid
from typing import Dict
from fastapi import WebSocket

class ConnectionManager:
    def __init__(self):
        # group_id -> { user_id: websocket }
        self.active_connections: Dict[uuid.UUID, Dict[uuid.UUID, WebSocket]] = {}

    async def connect(self, group_id: uuid.UUID, user_id: uuid.UUID, websocket: WebSocket):
        """
        Accepts a client WebSocket connection and registers it under the target group.
        """
        await websocket.accept()
        if group_id not in self.active_connections:
            self.active_connections[group_id] = {}
        self.active_connections[group_id][user_id] = websocket

    def disconnect(self, group_id: uuid.UUID, user_id: uuid.UUID):
        """
        Safely unregisters a client WebSocket connection when they disconnect.
        """
        if group_id in self.active_connections:
            if user_id in self.active_connections[group_id]:
                del self.active_connections[group_id][user_id]
            if not self.active_connections[group_id]:
                del self.active_connections[group_id]

    async def broadcast(self, group_id: uuid.UUID, message: dict):
        """
        Broadcasts a JSON message to all active WebSocket connections in a group.
        """
        if group_id in self.active_connections:
            for conn_user_id, websocket in list(self.active_connections[group_id].items()):
                try:
                    await websocket.send_json(message)
                except Exception:
                    # connection broken or closed, prune it
                    self.disconnect(group_id, conn_user_id)

    def is_user_online(self, group_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        """
        Checks if a specific user has an active WebSocket session in a group.
        """
        if group_id in self.active_connections:
            return user_id in self.active_connections[group_id]
        return False

# Global connection manager instance
manager = ConnectionManager()
