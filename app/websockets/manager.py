from fastapi import WebSocket
from typing import Dict, Set, List
from uuid import UUID
import json


class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, Set[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, channel: str):
        await websocket.accept()
        if channel not in self.active_connections:
            self.active_connections[channel] = set()
        self.active_connections[channel].add(websocket)

    def disconnect(self, websocket: WebSocket, channel: str):
        if channel in self.active_connections:
            self.active_connections[channel].discard(websocket)
            if not self.active_connections[channel]:
                del self.active_connections[channel]

    async def send_personal_message(self, message: str, websocket: WebSocket):
        await websocket.send_text(message)

    async def broadcast_to_channel(self, channel: str, message: dict):
        if channel in self.active_connections:
            disconnected = set()
            for connection in self.active_connections[channel]:
                try:
                    await connection.send_json(message)
                except Exception:
                    disconnected.add(connection)

            for connection in disconnected:
                self.disconnect(connection, channel)

    async def broadcast_to_tenant(self, tenant_id: UUID, message_type: str, data: dict):
        channel = f"tenant:{tenant_id}"
        message = {"type": message_type, "data": data}
        await self.broadcast_to_channel(channel, message)

    def get_channel_subscribers(self, channel: str) -> int:
        return len(self.active_connections.get(channel, set()))


manager = ConnectionManager()
