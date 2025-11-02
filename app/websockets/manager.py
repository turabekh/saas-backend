from fastapi import WebSocket
from typing import Dict, Set
from uuid import UUID
import json


class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, Set[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, channel: str):
        # Don't accept here - it should already be accepted
        if channel not in self.active_connections:
            self.active_connections[channel] = set()
        self.active_connections[channel].add(websocket)
        print(
            f"Connection added to channel: {channel}, total: {len(self.active_connections[channel])}"
        )

    def disconnect(self, websocket: WebSocket, channel: str):
        if channel in self.active_connections:
            self.active_connections[channel].discard(websocket)
            print(
                f"Connection removed from channel: {channel}, remaining: {len(self.active_connections[channel])}"
            )
            if not self.active_connections[channel]:
                del self.active_connections[channel]
                print(f"Channel removed: {channel}")

    async def send_personal_message(self, message: str, websocket: WebSocket):
        try:
            await websocket.send_text(message)
        except Exception as e:
            print(f"Error sending personal message: {e}")

    async def broadcast_to_channel(self, channel: str, message: dict):
        if channel in self.active_connections:
            disconnected = set()
            for connection in list(self.active_connections[channel]):
                try:
                    await connection.send_json(message)
                except Exception as e:
                    print(f"Error broadcasting to connection: {e}")
                    disconnected.add(connection)

            # Clean up disconnected connections
            for connection in disconnected:
                self.disconnect(connection, channel)

    async def broadcast_to_tenant(self, tenant_id: UUID, message_type: str, data: dict):
        channel = f"tenant:{tenant_id}"
        message = {"type": message_type, "data": data}
        await self.broadcast_to_channel(channel, message)

    def get_channel_subscribers(self, channel: str) -> int:
        return len(self.active_connections.get(channel, set()))


manager = ConnectionManager()
