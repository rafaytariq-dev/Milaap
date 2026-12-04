from app.services.sms_templates import (
    acknowledgement,
    case_closed,
    opted_out_confirmation,
    sms_segments,
)


def test_templates_are_gsm7_and_short() -> None:
    templates = [acknowledgement("MLP-123456"), opted_out_confirmation(), case_closed("MLP-123456")]
    assert all(sms_segments(template) <= 2 for template in templates)
    assert "MLP-123456" in templates[0]
    assert "MLP-123456" in templates[2]


def test_segment_boundaries_and_alphabets() -> None:
    assert sms_segments("") == 0
    assert sms_segments("a" * 160) == 1
    assert sms_segments("a" * 161) == 2
    assert sms_segments("^" * 80) == 1
    assert sms_segments("^" * 81) == 2
    assert sms_segments("\u0627" * 70) == 1
    assert sms_segments("\u0627" * 71) == 2
