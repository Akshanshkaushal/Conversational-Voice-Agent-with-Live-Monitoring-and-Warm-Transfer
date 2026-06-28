import logging
from typing import Annotated
from xml.sax.saxutils import escape

from fastapi import APIRouter, BackgroundTasks, Form, Request, Response

from app.agents.conversation_agent import ConversationAgent
from app.api.dependencies import DbSession
from app.db.session import SessionLocal
from app.repositories.calls import CallRepository
from app.services.transfer import TwilioTransferService

router = APIRouter(prefix="/twilio", tags=["twilio"])
logger = logging.getLogger(__name__)
TRANSFER_ACCEPTED_HUMAN_MESSAGE = (
    "Thanks. I will connect you with the caller now. Asha is leaving the call."
)
TRANSFER_DECLINED_HUMAN_MESSAGE = (
    "Thanks. I will return to the caller and tell them the team isn't available right now."
)


async def finish_accepted_transfer(call_id: str) -> None:
    db = SessionLocal()
    try:
        await ConversationAgent(db).end_call(call_id, transferred=True)
    except Exception:
        logger.exception("Could not finish accepted transfer summary for call %s", call_id)
    finally:
        db.close()


@router.api_route("/voice/{call_id}", methods=["GET", "POST"])
@router.api_route("/warm-transfer/{call_id}", methods=["GET", "POST"])
def twilio_warm_transfer(call_id: str, request: Request, db: DbSession) -> Response:
    call = CallRepository(db).get(call_id)
    if call is None:
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            "<Response>"
            '<Say voice="alice">Asha could not find this transfer in the dashboard.</Say>'
            "</Response>"
        )
        return Response(content=xml, media_type="application/xml")

    summary = call.transfer_summary or ConversationAgent(db)._warm_transfer_summary(call)
    transfer = TwilioTransferService()
    public_base_url = transfer._public_base_url() or str(request.base_url).rstrip("/")
    xml = transfer._build_warm_transfer_twiml(summary, call_id, public_base_url)
    return Response(content=xml, media_type="application/xml")


@router.post("/transfer-decision/{call_id}")
async def transfer_decision(
    call_id: str,
    background_tasks: BackgroundTasks,
    db: DbSession,
    digits: Annotated[str | None, Form(alias="Digits")] = None,
) -> Response:
    agent = ConversationAgent(db)
    if digits == "1":
        await agent.accept_transfer(call_id, generate_summary=False)
        background_tasks.add_task(finish_accepted_transfer, call_id)
        message = TRANSFER_ACCEPTED_HUMAN_MESSAGE
    elif digits == "2":
        await agent.decline_transfer(call_id)
        message = TRANSFER_DECLINED_HUMAN_MESSAGE
    else:
        message = "I did not receive a valid selection. Please review the dashboard."
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<Response>"
        f'<Say voice="alice">{escape(message)}</Say>'
        "</Response>"
    )
    return Response(content=xml, media_type="application/xml")
