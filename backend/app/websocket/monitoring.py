from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.events.event_bus import event_bus

router = APIRouter()


@router.websocket("/ws/calls/{call_id}")
async def call_monitor(websocket: WebSocket, call_id: str) -> None:
    await websocket.accept()
    queue = await event_bus.subscribe(call_id)
    try:
        await websocket.send_json({"type": "Connected", "call_id": call_id, "payload": {}})
        while True:
            event = await queue.get()
            await websocket.send_json(event.model_dump(mode="json"))
    except WebSocketDisconnect:
        event_bus.unsubscribe(call_id, queue)
    except Exception:
        event_bus.unsubscribe(call_id, queue)
        raise
