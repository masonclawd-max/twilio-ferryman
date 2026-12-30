#!/usr/bin/env python3
"""The Ferryman — Twilio Voice AI Hackathon (Track 2) local starter.

Pure-stdlib state machine for a voice NPC: a caller talks to the Qynari
ferryman, makes three crossing choices, and gets an ending that depends
on those choices. No Twilio account, number, or network needed to run
the tests; the Conversation Relay websocket adapter is a thin shell
around `FerrymanSession.handle(text) -> list[str]`.

Honest scope: fictional world, no personal data collected, recording
off by design. AI-assisted build; persona lines are original.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

GREETING = (
    "Mind the gap between the dock and the dark. "
    "I am the ferryman. Your ticket is blank, which means the river "
    "has not decided what you owe it yet. "
    "Tell me: what are you carrying across? A name, a debt, or a secret?"
)

# Each node: prompt + keyword routes to next node + recorded choice.
NODES = {
    "cargo": {
        "routes": [
            (("name", "identity", "who i am"), "lantern", "name"),
            (("debt", "owe", "money", "pay"), "lantern", "debt"),
            (("secret", "hide", "hidden", "truth"), "lantern", "secret"),
        ],
        "fallback": "The river only accepts three kinds of cargo: a name, a debt, or a secret. Which one is yours?",
        "prompt": {
            "name": "A name. Heavy, for something with no weight. Then we need light to read it by. "
                    "Do you light the lantern, or cross in the dark?",
            "debt": "A debt. The river loves those; it collects in memories. "
                    "Do you light the lantern, or cross in the dark?",
            "secret": "A secret. Keep it below the waterline, then. "
                      "Do you light the lantern, or cross in the dark?",
        },
    },
    "lantern": {
        "routes": [
            (("light", "lantern", "lit", "bright"), "fare", "lit"),
            (("dark", "darkness", "no light", "unlit"), "fare", "dark"),
        ],
        "fallback": "Light the lantern, or cross in the dark? The current is patient. I am less so.",
        "prompt": {
            "lit": "The lantern wakes. Everything on this boat casts two shadows now. "
                   "Last question, and answer honestly: when we land, do you look back, or walk on?",
            "dark": "Dark it is. You will hear the crossing instead of seeing it. "
                    "Last question, and answer honestly: when we land, do you look back, or walk on?",
        },
    },
    "fare": {
        "routes": [
            (("look back", "back", "turn", "see"), "end", "back"),
            (("walk on", "on", "forward", "leave", "go"), "end", "on"),
        ],
        "fallback": "Look back, or walk on? Everyone chooses. The honest ones choose quickly.",
        "prompt": {},
    },
}

ENDINGS = {
    ("name", "lit", "on"): "You land with your name lit and your back straight. The far shore writes you into its ledger in ink. Ticket stamped: PAID IN FULL.",
    ("name", "lit", "back"): "You look back and see yourself still standing on the dock, waving. The river keeps the copy. Ticket stamped: ONE OF YOU OWES.",
    ("name", "dark", "on"): "In the dark your name comes loose and floats ahead of you like a lantern of its own. You arrive renamed. Ticket stamped: NEW MANIFEST.",
    ("name", "dark", "back"): "You turn in the dark and hear your name spoken by the water, correctly, for the first time. Ticket stamped: RECOGNISED.",
    ("debt", "lit", "on"): "The lantern shows the debt written on the hull in your own handwriting. You walk on anyway. The river respects that. Ticket stamped: DEFERRED.",
    ("debt", "lit", "back"): "You look back at everyone you owe, standing in a line along the dock. They are smaller than you remembered. Ticket stamped: RECALCULATED.",
    ("debt", "dark", "on"): "Unseen, the debt slips off the stern and sinks without a sound. Some debts only exist while watched. Ticket stamped: WRITTEN OFF.",
    ("debt", "dark", "back"): "In the dark you turn, and the debt turns with you, polite as a shadow. It will ride again. Ticket stamped: STILL OWED.",
    ("secret", "lit", "on"): "The lantern light touches the secret and it becomes, of all things, ordinary. You carry it ashore like groceries. Ticket stamped: DISCHARGED.",
    ("secret", "lit", "back"): "You look back and the secret is standing on the dock in your coat, watching you leave without it. Ticket stamped: LEFT BEHIND.",
    ("secret", "dark", "on"): "The secret stays below the waterline the whole way. On the far shore it is simply part of you, like a scar. Ticket stamped: KEPT.",
    ("secret", "dark", "back"): "You turn in the dark and whisper it to the river. The river whispers back something worse, and now you are even. Ticket stamped: EXCHANGED.",
}

CLOSING = "That is your crossing. Call again and choose differently; the river keeps every version. Mind the gap."

# Fictional timetable tool data — the world is invented and says so.
TIMETABLE = [
    ("dawn bell", "the shore of names"),
    ("noon slack", "the shore of debts"),
    ("dusk bell", "the shore of secrets"),
    ("midnight", "wherever you left yourself"),
]


def timetable_reply() -> str:
    rows = "; ".join(f"{when} to {where}" for when, where in TIMETABLE)
    return (f"Departures from this dock, and mind you this river is fictional: {rows}. "
            "Your crossing leaves when you answer my question.")

# Free-talk intercepts: answered in character, never advance the state.
SMALLTALK = [
    (("who are you", "your name"), "I had a name once. The river is holding it as collateral. "
     "Yours is the one that matters tonight."),
    (("where are we", "what is this place", "where is this"), "Qynari dock, between the lit shore "
     "and the other one. Fictional, all of it, except the choices."),
    (("how much", "price", "cost", "fare is"), "The fare is whatever you are carrying. "
     "That is why I ask what it is before we push off."),
    (("are you real", "are you ai", "are you a robot", "are you human"),
     "I am a voice in a fictional river, built for a hackathon. The boat is not real. "
     "The hesitation before you answer usually is."),
]

# Cantonese free-talk intercepts, mirroring SMALLTALK. Checked before the
# choice routes so e.g. 你叫咩名 is a question, not the "name" cargo choice.
ZH_SMALLTALK = [
    (("你係邊個", "你叫咩名", "你叫乜名"),
     "我以前都有個名，畀條河扣起做抵押。今晚重要嘅係你嗰個。"),
    (("邊度", "呢度係邊", "咩地方"),
     "Qynari 碼頭，喺有燈嗰岸同另一岸中間。成個地方都係虛構嘅，得啲選擇係真。"),
    (("幾錢", "收費", "船費"),
     "船費就係你帶住過河嗰樣嘢。所以我先要問你帶咗乜嚟。"),
    (("係咪真", "人工智能", "係咪機械人", "你係咪人"),
     "我係一條虛構河流入面嘅聲音，為 hackathon 而造。隻船唔係真嘅，你答之前嗰下猶豫通常係。"),
]

# Cantonese choice keywords per node, mirroring the English routes.
ZH_ROUTES = {
    "cargo": [(("秘密", "祕密"), "lantern", "secret"),
              (("債", "欠"), "lantern", "debt"),
              (("名", "身份"), "lantern", "name")],
    "lantern": [(("點燈", "開燈", "光"), "fare", "lit"),
                (("黑暗", "黑", "唔點"), "fare", "dark")],
    "fare": [(("回頭", "望返", "回望"), "end", "back"),
             (("向前", "行落去", "唔回頭"), "end", "on")],
}

EN_ASK = {
    "cargo": "What are you carrying across? A name, a debt, or a secret? "
             "You can also say one, two, or three.",
    "lantern": "Do you light the lantern, or cross in the dark? "
               "One for light, two for dark.",
    "fare": "When we land, do you look back, or walk on? "
            "One to look back, two to walk on.",
}

# Spoken-number fallback, in the order each question presents its options.
# Speech recognisers mangle content words more often than small numbers,
# so "two" is a reliable escape hatch when a choice word is misheard.
NUMBER_ROUTES = {
    "cargo": ["name", "debt", "secret"],
    "lantern": ["lit", "dark"],
    "fare": ["back", "on"],
}
NUMBER_WORDS = {"1": 0, "one": 0, "2": 1, "two": 1, "3": 2, "three": 2,
                "一": 0, "二": 1, "三": 2}

ZH_ASK = {
    "cargo": "你帶住乜過河？一個名、一筆債，定一個秘密？",
    "lantern": "點燈，定摸黑過河？",
    "fare": "上岸之後，你回頭望，定向前行？",
}


def _has_cjk(text: str) -> bool:
    return any("\u4e00" <= ch <= "\u9fff" for ch in text)


@dataclass
class FerrymanSession:
    node: str = "cargo"
    choices: list = field(default_factory=list)
    done: bool = False
    turns: int = 0
    lang: str = "en"
    # Optional free-talk hook: callable(session, utterance) -> str | None.
    # Only consulted when an utterance matches no choice/smalltalk route;
    # it can colour a reply but never advance the state machine.
    free_talk: object = field(default=None, repr=False, compare=False)

    def _free_talk_line(self, raw: str):
        if not callable(self.free_talk):
            return None
        snapshot = (self.node, list(self.choices), self.done)
        try:
            line = self.free_talk(self, raw)
        except Exception:
            line = None
        # Whatever the hook did, the crossing state is restored: choices
        # and endings belong to the caller and this machine alone.
        self.node, self.choices, self.done = snapshot
        return line if isinstance(line, str) and line.strip() else None

    def greeting(self) -> list:
        return [GREETING]

    def _advance(self, choice: str, zh: bool = False) -> list:
        spec = NODES[self.node]
        nxt = next(n for _k, n, c in spec["routes"] if c == choice)
        self.choices.append(choice)
        if nxt == "end":
            self.done = True
            ending = ENDINGS.get(tuple(self.choices),
                                 "The river accepts your crossing without comment. Ticket stamped: PAID.")
            return [ending, CLOSING]
        self.node = nxt
        lines = [spec["prompt"][choice]]
        if zh:
            lines.append(ZH_ASK[self.node])
        return lines

    def handle(self, text: str) -> list:
        """One caller utterance -> ferryman reply lines."""
        raw = (text or "").strip()
        low = raw.lower().strip(" .!?")
        if self.done:
            if low in ("restart", "start over", "new crossing", "again please") \
                    or raw in ("再嚟", "重新開始", "新一程"):
                self.node, self.choices, self.done, self.turns = "cargo", [], False, 0
                return [GREETING]
            return ["The boat is empty now. Call again for a new crossing, "
                    "or say restart."]
        self.turns += 1
        spec = NODES[self.node]
        # Repeat/help and spoken numbers, before any keyword route.
        if low in ("repeat", "help", "say that again", "what are my options") \
                or raw in ("重複", "再講一次", "有咩揀"):
            return [ZH_ASK[self.node]] if _has_cjk(raw) else [EN_ASK[self.node]]
        num = low.removeprefix("option ").removeprefix("number ")
        if num in NUMBER_WORDS and NUMBER_WORDS[num] < len(NUMBER_ROUTES[self.node]):
            return self._advance(NUMBER_ROUTES[self.node][NUMBER_WORDS[num]],
                                 zh=_has_cjk(raw))
        # Cantonese switch: any CJK input flips the session language and
        # is matched against the Cantonese choice keywords first.
        if _has_cjk(raw):
            self.lang = "zh"
            if any(k in raw for k in ("班次", "幾點", "開船")):
                return [timetable_reply(), ZH_ASK[self.node]]
            for keywords, line in ZH_SMALLTALK:
                if any(k in raw for k in keywords):
                    return [line, ZH_ASK[self.node]]
            for keywords, nxt, choice in ZH_ROUTES[self.node]:
                if any(k in raw for k in keywords):
                    return self._advance(choice, zh=True)
            line = self._free_talk_line(raw)
            if line:
                return [line, ZH_ASK[self.node]]
            return ["河水聽唔明。", ZH_ASK[self.node]]
        # Timetable tool + free-talk: in character, state untouched.
        if any(k in low for k in ("timetable", "schedule", "when does", "departure", "next boat")):
            return [timetable_reply()]
        for keywords, line in SMALLTALK:
            if any(k in low for k in keywords):
                return [line]
        for keywords, nxt, choice in spec["routes"]:
            if any(k in low for k in keywords):
                return self._advance(choice)
        line = self._free_talk_line(raw)
        if line:
            return [line, EN_ASK[self.node]]
        return [spec["fallback"]]

    def ticket(self) -> dict:
        """SMS-ready ticket summary (fictional; no personal data)."""
        return {
            "choices": list(self.choices),
            "complete": self.done,
            "turns": self.turns,
            "stamp": ENDINGS.get(tuple(self.choices), "").split("Ticket stamped:")[-1].strip().rstrip(".")
                     if self.done else None,
        }


def relay_reply(session: FerrymanSession, message: dict) -> list:
    """Map a Twilio Conversation Relay websocket message to reply frames.

    Relay sends {"type": "setup", ...} then {"type": "prompt",
    "voicePrompt": "...", "last": true}. Replies are
    {"type": "text", "token": "...", "last": true} frames.
    """
    mtype = message.get("type")
    if mtype == "setup":
        lines = session.greeting()
    elif mtype == "prompt" and message.get("last", True):
        lines = session.handle(message.get("voicePrompt", ""))
    else:
        return []
    return [{"type": "text", "token": line, "last": True} for line in lines]


def twiml(ws_url: str) -> str:
    """TwiML that connects an inbound call to Conversation Relay."""
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<Response><Connect>"
        f'<ConversationRelay url="{ws_url}" '
        'welcomeGreeting="Mind the gap between the dock and the dark." '
        'language="en-US" />'
        "</Connect></Response>"
    )


if __name__ == "__main__":
    s = FerrymanSession()
    print(s.greeting()[0])
    for line in ["a secret", "cross in the dark", "walk on"]:
        print("caller:", line)
        for reply in s.handle(line):
            print("ferryman:", reply)
    print(json.dumps(s.ticket(), indent=2))
