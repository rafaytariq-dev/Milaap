"""Short, GSM-7-safe Roman-Urdu SMS templates."""

from datetime import datetime

_GSM_BASIC = set(
    "@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?"
    "ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ`¿abcdefghijklmnopqrstuvwxyzäöñüà"
)
_GSM_EXTENDED = set("^{}\\[~]|€")


def acknowledgement(case_no: str) -> str:
    return (
        f"Milaap: Aap ki report {case_no} darj ho gayi hai. Hum jald rabta karein ge. "
        "Madad ke liye 1121."
    )


def opted_out_confirmation() -> str:
    return "Milaap: SMS band kar diye gaye hain. Dobara shuru karne ke liye START bhejein."


def case_closed(case_no: str) -> str:
    return f"Milaap: Aap ki report {case_no} band kar di gayi hai. Madad ke liye 1121."


def neutral_rejection_update() -> str:
    return (
        "Milaap: Shukriya. Hum talaash jari rakhe hue hain aur kisi bhi khabar par aap ko "
        "foran batayenge."
    )


def reunification_notice(camp_name: str, meet_at: datetime, code: str) -> str:
    when = meet_at.strftime("%d %b, %I:%M %p")
    return (
        f"Milaap: Ummeed ki khabar. {camp_name} ke Milaap desk par {when} aayen. "
        f"Pickup code: {code}. Apna CNIC ya koi shanakht saath laayen."
    )


def reunification_completed() -> str:
    return "Milaap: Khushi hai ke aap apne bachay se mil gaye. Allah aap ko salamat rakhe."


def is_gsm7(text: str) -> bool:
    return all(ch in _GSM_BASIC or ch in _GSM_EXTENDED for ch in text)


def sms_segments(text: str) -> int:
    if not text:
        return 0
    gsm_units = 0
    for character in text:
        if character in _GSM_BASIC:
            gsm_units += 1
        elif character in _GSM_EXTENDED:
            gsm_units += 2
        else:
            length = len(text.encode("utf-16-be")) // 2
            return 1 if length <= 70 else (length + 66) // 67
    return 1 if gsm_units <= 160 else (gsm_units + 152) // 153
