import json
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, Response, UploadFile

from app.agents.conversation_agent import ConversationAgent
from app.api.dependencies import DbSession
from app.repositories.calls import CallRepository
from app.schemas.call import (
    CallCreate,
    CallerUtterance,
    CallSessionOut,
    EventOut,
    LiveKitTokenRequest,
    LiveKitTokenResponse,
    TransferRequest,
    WatcherUtterance,
)
from app.services.livekit import LiveKitService
from app.services.provider_config import ProviderConfigurationError
from app.services.speech import SpeechService

router = APIRouter(prefix="/calls", tags=["calls"])


@router.post("", response_model=CallSessionOut, status_code=201)
async def create_call(payload: CallCreate, db: DbSession):
    return await ConversationAgent(db).start_call(payload.caller_identity)


@router.get("", response_model=list[CallSessionOut])
def list_calls(db: DbSession):
    return CallRepository(db).list()


@router.get("/{call_id}", response_model=CallSessionOut)
def get_call(call_id: str, db: DbSession):
    call = CallRepository(db).get(call_id)
    if call is None:
        raise HTTPException(status_code=404, detail="Call not found")
    return call


@router.get("/{call_id}/events", response_model=list[EventOut])
def get_events(call_id: str, db: DbSession):
    events = CallRepository(db).events(call_id)
    return [
        EventOut(id=e.id, type=e.type, payload=json.loads(e.payload_json), created_at=e.created_at)
        for e in events
    ]


@router.post("/{call_id}/utterance", response_model=CallSessionOut)
async def caller_utterance(call_id: str, payload: CallerUtterance, db: DbSession):
    try:
        return await ConversationAgent(db).handle_caller_text(call_id, payload.text)
    except ProviderConfigurationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{call_id}/audio-utterance", response_model=CallSessionOut)
async def caller_audio_utterance(
    call_id: str,
    db: DbSession,
    file: Annotated[UploadFile, File(...)],
):
    try:
        transcript = await SpeechService().transcribe(file)
        return await ConversationAgent(db).handle_caller_text(call_id, transcript)
    except ProviderConfigurationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{call_id}/watcher-audio-utterance", response_model=CallSessionOut)
async def watcher_audio_utterance(
    call_id: str,
    db: DbSession,
    file: Annotated[UploadFile, File(...)],
):
    try:
        transcript = await SpeechService().transcribe(file)
        return await ConversationAgent(db).watcher_say(call_id, "Watcher", transcript)
    except ProviderConfigurationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/tts")
async def text_to_speech(payload: CallerUtterance):
    try:
        audio, media_type = await SpeechService().synthesize(payload.text)
        return Response(content=audio, media_type=media_type)
    except ProviderConfigurationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/{call_id}/watcher-utterance", response_model=CallSessionOut)
async def watcher_utterance(call_id: str, payload: WatcherUtterance, db: DbSession):
    try:
        return await ConversationAgent(db).watcher_say(call_id, payload.watcher_name, payload.text)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{call_id}/takeover", response_model=CallSessionOut)
async def take_over(call_id: str, db: DbSession):
    try:
        return await ConversationAgent(db).take_over(call_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{call_id}/return-control", response_model=CallSessionOut)
async def return_control(call_id: str, db: DbSession):
    try:
        return await ConversationAgent(db).return_control(call_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{call_id}/transfer", response_model=CallSessionOut)
async def start_transfer(call_id: str, payload: TransferRequest, db: DbSession):
    try:
        return await ConversationAgent(db).start_transfer(call_id, payload.human_number)
    except ProviderConfigurationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{call_id}/transfer/accept", response_model=CallSessionOut)
async def accept_transfer(call_id: str, db: DbSession):
    try:
        return await ConversationAgent(db).accept_transfer(call_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{call_id}/transfer/decline", response_model=CallSessionOut)
async def decline_transfer(call_id: str, db: DbSession):
    try:
        return await ConversationAgent(db).decline_transfer(call_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{call_id}/end", response_model=CallSessionOut)
async def end_call(call_id: str, db: DbSession):
    try:
        return await ConversationAgent(db).end_call(call_id)
    except ProviderConfigurationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/livekit-token", response_model=LiveKitTokenResponse)
def livekit_token(payload: LiveKitTokenRequest):
    try:
        token, url = LiveKitService().create_token(
            identity=payload.identity,
            room_name=payload.room_name,
            name=payload.name,
        )
    except ProviderConfigurationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return LiveKitTokenResponse(token=token, url=url, room_name=payload.room_name)
