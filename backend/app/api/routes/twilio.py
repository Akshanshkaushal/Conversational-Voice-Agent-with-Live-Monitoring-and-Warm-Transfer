from fastapi import APIRouter, Response

router = APIRouter(prefix="/twilio", tags=["twilio"])


@router.post("/voice/{call_id}")
def twilio_voice(call_id: str) -> Response:
    first_line = (
        f"You have a warm transfer from Agent A for call {call_id}. "
        "Review the dashboard, then accept or decline the transfer."
    )
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
  <Say voice="alice">{first_line}</Say>
  <Pause length="2"/>
  <Say voice="alice">This line will stay open while the dashboard controls bridge the caller.</Say>
</Response>"""
    return Response(content=xml, media_type="application/xml")
