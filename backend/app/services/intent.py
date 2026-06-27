from enum import StrEnum


class Intent(StrEnum):
    APPOINTMENT = "appointment"
    BILLING = "billing"
    COMPLAINT = "complaint"
    EMERGENCY = "emergency"
    GREETING = "greeting"
    GOODBYE = "goodbye"
    HUMAN_TRANSFER = "human_transfer"
    UNKNOWN = "unknown"


def detect_intent(text: str) -> Intent:
    normalized = text.lower()
    if any(word in normalized for word in ("emergency", "urgent", "chest pain", "bleeding")):
        return Intent.EMERGENCY
    transfer_words = ("human", "person", "representative", "agent", "transfer")
    if any(word in normalized for word in transfer_words):
        return Intent.HUMAN_TRANSFER
    if any(word in normalized for word in ("billing", "invoice", "charge", "refund", "payment")):
        return Intent.BILLING
    if any(word in normalized for word in ("complaint", "unhappy", "bad service", "manager")):
        return Intent.COMPLAINT
    if any(word in normalized for word in ("book", "appointment", "schedule", "visit", "doctor")):
        return Intent.APPOINTMENT
    if any(word in normalized for word in ("bye", "goodbye", "end call", "hang up")):
        return Intent.GOODBYE
    if any(word in normalized for word in ("hello", "hi", "hey", "namaste")):
        return Intent.GREETING
    return Intent.UNKNOWN
