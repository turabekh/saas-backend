from fastapi import WebSocket, WebSocketDisconnect
from typing import Optional
from app.core.security import decode_token
from .manager import manager
from jose import JWTError
import json


async def websocket_endpoint(websocket: WebSocket):
    print(f"WebSocket connection attempt from: {websocket.client}")
    print(f"Query params: {websocket.query_params}")

    token = websocket.query_params.get("token")

    if not token:
        print("ERROR: No token provided")
        await websocket.close(code=1008, reason="Token required")
        return
    print(f"Token received (first 50 chars): {token[:50]}...")
    try:
        payload = decode_token(token)
        if not payload:
            print("ERROR: Token decode returned None")
            await websocket.close(code=1008, reason="Invalid token")
            return
        print(f"Token payload: {payload}")

        # Get user_id from payload (check both 'sub' and 'user_id')
        user_id = payload.get("user_id") or payload.get("sub")
        tenant_id = payload.get("tenant_id")

        if not user_id:
            await websocket.close(code=1008, reason="Invalid token payload")
            return

        # Build channels
        channels = []
        if tenant_id:
            channels.append(f"tenant:{tenant_id}")
            channels.append(f"tenant:{tenant_id}:user:{user_id}")

        # Accept connection FIRST
        await websocket.accept()
        print(f"WebSocket connected: user={user_id}, tenant={tenant_id}, channels={channels}")

        # Register in channels AFTER accepting
        for channel in channels:
            await manager.connect(websocket, channel)

        try:
            # Keep connection alive
            while True:
                data = await websocket.receive_text()

                try:
                    message = json.loads(data)
                    message_type = message.get("type")
                    channel = message.get("channel")
                    payload_data = message.get("payload", {})

                    # Handle ping/pong for heartbeat
                    if message_type == "ping":
                        await websocket.send_json({"type": "pong"})
                        continue

                    print()
                    print(100 * "-")
                    print(f"{message_type}: Received message from user={user_id}: {message}")
                    print(100 * "-")
                    print()
                    # Broadcast to channel if specified
                    if channel and channel in channels:
                        await manager.broadcast_to_channel(
                            channel,
                            {"type": message_type, "user_id": user_id, "data": payload_data},
                        )
                except json.JSONDecodeError:
                    print(f"Invalid JSON received: {data}")
                    continue
                except Exception as e:
                    print(f"Error processing message: {e}")
                    continue

        except WebSocketDisconnect:
            print(f"WebSocket disconnected: user={user_id}")
        except Exception as e:
            print(f"WebSocket error: {e}")
        finally:
            # Clean up channels
            for channel in channels:
                manager.disconnect(websocket, channel)

    except (JWTError, Exception) as e:
        print(f"WebSocket connection error: {e}")
        try:
            await websocket.close(code=1008, reason="Authentication failed")
        except:
            pass
