from fastapi import APIRouter, WebSocket
from app.websockets import websocket_endpoint


router = APIRouter(tags=["WebSocket"])


@router.websocket("/ws")
async def websocket_route(websocket: WebSocket, token: str = None):
    await websocket_endpoint(websocket, token)
