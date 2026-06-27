from app.services.intent import Intent, detect_intent


def test_detects_transfer_intent():
    assert detect_intent("I need to talk to a person about billing") == Intent.HUMAN_TRANSFER


def test_detects_emergency_intent():
    assert detect_intent("This is urgent chest pain") == Intent.EMERGENCY
