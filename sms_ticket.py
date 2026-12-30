#!/usr/bin/env python3
"""SMS ticket formatter for The Ferryman (Twilio Voice AI Hackathon).

After a completed voice crossing, the caller gets one short SMS with
their ticket stamp — the tangible artefact judges can screenshot.
Pure formatter: no Twilio client, no network, no phone numbers, no
personal data. Sending stays a deployment step (needs a Twilio number
and explicit opt-in); this module only decides what the text says.

Honest scope: fictional river, fictional ticket. The SMS says so.
"""
from __future__ import annotations

CARGO_LABEL = {"name": "a name", "debt": "a debt", "secret": "a secret"}
CARGO_LABEL_ZH = {"name": "一個名", "debt": "一筆債", "secret": "一個秘密"}
LANTERN_LABEL = {"lit": "lantern lit", "dark": "crossed in the dark"}
LANTERN_LABEL_ZH = {"lit": "點咗燈", "dark": "摸黑過河"}
FARE_LABEL = {"back": "looked back", "on": "walked on"}
FARE_LABEL_ZH = {"back": "回咗頭", "on": "向前行"}

# GSM-7 single SMS is 160 chars; keep the English ticket inside two
# segments and the Cantonese (UCS-2, 70/segment) inside three.
MAX_EN = 320
MAX_ZH = 210


def format_sms_ticket(ticket: dict, lang: str = "en") -> str | None:
    """ticket = FerrymanSession.ticket(). None if crossing incomplete."""
    if not ticket.get("complete") or len(ticket.get("choices", [])) != 3:
        return None
    cargo, lantern, fare = ticket["choices"]
    stamp = ticket.get("stamp") or "PAID"
    if lang == "zh":
        text = (
            f"【Qynari 渡船票】你帶住{CARGO_LABEL_ZH.get(cargo, cargo)}過河，"
            f"{LANTERN_LABEL_ZH.get(lantern, lantern)}，上岸之後{FARE_LABEL_ZH.get(fare, fare)}。"
            f"票面蓋印：{stamp}。虛構河流，唔收個人資料。"
            "想再過一次，打返嚟揀過第二條路。"
        )
        return text[:MAX_ZH]
    text = (
        f"QYNARI FERRY TICKET: you carried {CARGO_LABEL.get(cargo, cargo)}, "
        f"{LANTERN_LABEL.get(lantern, lantern)}, and {FARE_LABEL.get(fare, fare)}. "
        f"Stamped: {stamp}. Fictional river, no personal data kept. "
        "Call again and choose differently."
    )
    return text[:MAX_EN]
