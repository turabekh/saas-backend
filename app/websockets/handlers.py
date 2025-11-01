from fastapi import WebSocket, WebSocketDisconnect, Depends, Query
from typing import Optional
from uuid import UUID
from app.core.security import decode_token
from app.middleware import get_current_tenant_id
from .manager import manager
from jose import JWTError


async def websocket_endpoint(
    websocket: WebSocket,
    token: Optional[str] = Query(None),
):
    if not token:
        await websocket.close(code=1008)
        return

    try:
        payload = decode_token(token)
        user_id = payload.get("user_id")
        tenant_id = payload.get("tenant_id")

        if not user_id:
            await websocket.close(code=1008)
            return

        channels = []
        if tenant_id:
            channels.append(f"tenant:{tenant_id}")
            channels.append(f"tenant:{tenant_id}:user:{user_id}")

        await websocket.accept()

        for channel in channels:
            await manager.connect(websocket, channel)

        try:
            while True:
                data = await websocket.receive_json()

                message_type = data.get("type")
                channel = data.get("channel")
                payload = data.get("payload", {})

                if channel and channel in channels:
                    await manager.broadcast_to_channel(
                        channel, {"type": message_type, "user_id": user_id, "data": payload}
                    )

        except WebSocketDisconnect:
            for channel in channels:
                manager.disconnect(websocket, channel)

    except (JWTError, Exception):
        await websocket.close(code=1008)
