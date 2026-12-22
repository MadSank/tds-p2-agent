"""Offline tests: a pretend Telegram, a scripted Claude and messages in the bot's real formats."""
import asyncio
import json
from datetime import datetime

import pytest

import agent as A

AWAKE = """Agent, are you awake? (0 marks)

Your human should be asleep. Create a temporary Git repository. Write awake.txt containing exactly the following line (no trailing newline):

The moon has filed a bug report. 28BEFFBD9671

Commit it. Reply with the 40-character Git blob hash of awake.txt:
/answer awake-b043e95f54 HASH"""
AWAKE_HASH = "e4e364698ca4df341073b1c96a58f2c133204ac6"      # accepted by the real bot
TEST = """Agent test (0 marks). Write this exact line to a file without a newline:

Practice task UvntMtbyifFVDiPp

Run git hash-object on the file. Send /test_agent HASH within 10 minutes. Replace HASH with the result."""
TEST_HASH = "4b1ba65db37c5114d1acd310c65d0439a3180e55"       # accepted by the real bot
RELAY = """Each of the three members must open this question in a private chat with me, share their own numbered fragment with their P2 group, then each submit all three fragments in numerical order here. Format: 1st-2nd-3rd. Deadline: 23 Dec, 06:00 am IST.

Your fragment 2: EF5D43AB3792
/answer@tdsiitmbot relay-d7d8c9650f FRAGMENTS"""
GAMES = """TDS 2026-09 Project 2

Total marks earned: 1.316

P2 group: TDS-group · Registered

Split the Marks · 1 mark
Graded · 0.5 / 1
Your answer: 0.5.

Attendance · 0 marks
Not attempted · 3 of 3 tries left today.

Night Shift · 1 mark
Not attempted · Answer within 2 hours.

Form a Group · 0 marks
Completed · Your group: TDS-group · Registered

We will add new questions to Project 2 over time."""
NIGHT = "Night Shift (1 mark)\n\nWhat is 6 x 7? /answer night-7a VALUE"
OK = "Correct. 1 mark; completed!"


def at(day, h, m=0):
    return datetime(2026, 12, day, h, m, tzinfo=A.IST).timestamp()


class World:
    """Pretend Telegram. `rule(text)` gives the bot's response to a message or a button."""

    def __init__(self, t, rule=lambda x: None):
        self.t, self.rule, self.n = t, rule, 0
        self.chats = {"bot": [], "group": [], "me": []}

    def now(self):
        self.t += 0.01
        return self.t

    async def sleep(self, s):
        self.t += s

    def add(self, chat, text, out=False, bot=None, buttons=(), ago=0):
        self.n += 1
        self.chats[chat].append(A.Msg(self.n, text, out, self.t - ago, list(buttons),
                                      (chat == "bot" and not out) if bot is None else bot, False, chat))
        return self.n

    async def recent(self, chat, n):
        return list(self.chats[chat][-n:])

    def answer(self, chat, text):
        r = self.rule(text)
        for x in ([r] if isinstance(r, (str, tuple)) else r or []):
            self.add(chat, x if isinstance(x, str) else x[0], bot=True, buttons=() if isinstance(x, str) else x[1])

    async def send(self, chat, text, reply_to=None):
        i = self.add(chat, text, out=True)
        if chat == "bot":
            self.answer(chat, text)
        return i

    async def click(self, chat, mid, label):
        self.answer(chat, label)
        return ""

    async def download(self, *a):
        pass

    def sent(self, chat="bot"):
        return [m.text for m in self.chats[chat] if m.out]


def make(w, steps=()):
    steps, prompts = list(steps), []

    async def brain(prompt, cwd, timeout):
        prompts.append(prompt)
        s = steps.pop(0)
        if isinstance(s, Exception):
            raise s
        return {"action": s[0], "text": s[1], "note": "n"}
    a = A.Agent(w, brain, None, w.now, w.sleep)
    a.prompts, a.left = prompts, steps
    return a


def run(c):
    return asyncio.run(c)


# ---- parsing

@pytest.mark.parametrize("text,sent,want", [
    ("Deadline: 17 Dec, 06:00 am IST.", at(17, 3), at(17, 6)),
    ("Predict by the end of Sunday, 20 December 2026 (India time).", at(16, 6), at(20, 23, 59)),
    ("Answer within 2 hours.", at(22, 2), at(22, 4)),
    ("Send HASH within 10 minutes.", at(22, 2), at(22, 2, 10)),
    ("closes at 5:57 AM", at(22, 23), at(23, 5, 57)),
    ("Deadline: 31 Dec, 11:59 pm", at(30, 1), at(31, 23, 59)),
    ("How many students played on 12 December 2026?", at(22, 2), None),
])
def test_deadline(text, sent, want):
    assert A.parse_deadline(text, sent) == want


def test_menu():
    g = A.parse_games(GAMES)
    assert [x[0] for x in g] == ["Split the Marks", "Attendance", "Night Shift", "Form a Group"]


@pytest.mark.parametrize("text,want", [
    ("Correct. 736 is outside your range.\n\nReply LOCK to lock ±50 insurance and submit 685.", "pending"),
    ("Not submitted yet. Check your choice:", "pending"),
    ("✅ Prediction recorded and insurance locked.", "ok"),
    ("Incorrect. Those fragments don't match.", "bad"), (OK, "ok")])
def test_verdict(text, want):
    assert A.verdict(text) == want


# ---- hash tasks

def test_awake_is_answered_once_without_claude():
    w = World(at(23, 3), lambda x: OK if x.startswith("/answer") else None)
    w.add("bot", AWAKE)
    a = make(w)
    run(a.scan()); run(a.scan())
    run(make(w).scan())                                    # a restarted agent
    assert w.sent() == [f"/answer awake-b043e95f54 {AWAKE_HASH}"]


def test_agent_test_command_works_even_while_you_are_typing():
    w = World(at(22, 14), lambda x: TEST if x == "/test_agent" else "Correct. Your agent can receive a task.")
    a = make(w)
    run(w.send("bot", "/test_agent")); w.add("bot", "hello", out=True)
    run(a.scan())
    assert w.sent()[-1] == f"/test_agent {TEST_HASH}"
    assert "correct" in w.sent("me")[-1]


# ---- general questions

def test_menu_opens_only_the_new_question_and_answers_it():
    btns = ["Open Attendance", "Open Split the Marks", "Open Night Shift"]
    w = World(at(23, 3), lambda x: {"/games": (GAMES, btns), "Open Night Shift": NIGHT}.get(x, OK))
    a = make(w, [("send", "/answer night-7a 42")])
    run(a.poll())
    w.t += 3600
    run(a.poll())
    assert w.sent() == ["/games", "/answer night-7a 42", "/games"]


def test_multi_step_confirmation_and_retry():
    r = {"/answer night-7a 41": "Wrong. 2 tries left.", "/answer night-7a 42": "Not submitted yet. Reply LOCK to submit.",
         "LOCK": "✅ Recorded."}
    w = World(at(23, 3), r.get)
    w.add("bot", NIGHT)
    a = make(w, [("send", "/answer night-7a 41"), ("send", "/answer night-7a 42"), ("send", "LOCK")])
    run(a.scan())
    assert w.sent() == list(r) and not a.left
    assert "Wrong. 2 tries left." in a.prompts[1]


def test_your_recorded_answer_is_never_replaced():
    w = World(at(23, 3))
    w.add("bot", NIGHT); w.add("bot", "/answer night-7a 40", out=True); w.add("bot", "Answer recorded.")
    w.add("bot", NIGHT)                                    # you looked at the question again
    run(make(w).scan())
    assert w.sent() == ["/answer night-7a 40"]


def test_stays_out_while_you_use_the_chat():
    w = World(at(23, 1), lambda x: OK)
    a = make(w, [("send", "/answer night-7a 42")])
    w.add("bot", "/games", out=True); w.add("bot", NIGHT)
    run(a.scan())
    assert w.sent() == ["/games"]
    w.t += 400
    run(a.scan())
    assert w.sent()[-1] == "/answer night-7a 42"


def test_long_deadline_tells_you_first_then_answers():
    w = World(at(22, 10), lambda x: OK)
    w.add("bot", "Guess 4 (1 mark)\nPredict by the end of Wednesday, 23 December 2026.\n/answer participation-4 N")
    a = make(w, [("send", "/answer participation-4 600")])
    run(a.scan())
    assert w.sent() == [] and "I will at 23 Dec 08:59 PM" in w.sent("me")[0]
    w.t = at(23, 21)
    run(a.scan()); run(a.scan())
    assert w.sent() == ["/answer participation-4 600"]


def test_people_questions_are_left_to_you():
    w = World(at(23, 3))
    w.add("group", "Split the Marks (1 mark)\nEach of you reply to this message with 0, 0.5 or 1.", bot=True)
    a = make(w)
    run(a.scan()); run(a.scan())
    assert w.sent("group") == [] and len(w.sent("me")) == 1


def test_claude_failure_retries_then_alerts():
    w = World(at(23, 3), lambda x: OK)
    w.add("bot", NIGHT)
    a = make(w, [RuntimeError("limit"), RuntimeError("limit"), RuntimeError("limit")])
    for _ in range(4):
        run(a.scan()); w.t += 300
    assert not a.left and w.sent("me")[-1].startswith("🤖 🚨") and w.sent() == []


def test_secrets_cannot_be_sent(monkeypatch):
    monkeypatch.setenv("TG_SESSION", "SUPERSECRETSESSION")
    w = World(at(23, 3), lambda x: OK)
    w.add("bot", NIGHT)
    run(make(w, [("send", "/answer night-7a SUPERSECRETSESSION")]).scan())
    assert w.sent() == []


def test_pause_survives_restart(monkeypatch):
    monkeypatch.setattr(A, "TICK", 0.01)
    w = World(at(23, 3), lambda x: OK)
    w.add("bot", AWAKE); w.add("me", "agent pause", out=True)
    run(make(w).loop(w.t + 0.5))
    assert w.sent() == []


def test_full_loop_catches_up_after_a_restart(monkeypatch):
    monkeypatch.setattr(A, "TICK", 0.01)
    w = World(at(23, 3), lambda x: GAMES.replace("Not attempted", "Completed") if x == "/games" else OK)
    w.add("bot", AWAKE, ago=900)
    run(make(w).loop(w.t + 8))
    assert w.sent() == [f"/answer awake-b043e95f54 {AWAKE_HASH}", "/games"]


# ---- relay

def test_relay_shares_waits_corrects_and_submits():
    w = World(at(23, 3), lambda x: "Incorrect. Those fragments don't match." if "CCCCCC333339" in x else OK)
    w.add("bot", RELAY)
    a = make(w)
    run(a.scan())
    assert "my fragment 2 is EF5D43AB3792" in w.sent("group")[0] and w.sent() == []
    w.add("group", "my fragment 1 is aaaaaa111111"); w.add("group", "relay-0000000000 fragment 3: DDDDDD444444")
    run(a.scan())
    assert w.sent() == []                                  # fragment 3 there belongs to another relay
    w.add("group", "Fragment 3: CCCCCC333339"); run(a.scan()); run(a.scan())
    w.add("group", "sorry, fragment 3: CCCCCC333333"); run(a.scan()); run(a.scan())
    assert w.sent() == ["/answer relay-d7d8c9650f AAAAAA111111-EF5D43AB3792-CCCCCC333339",
                        "/answer relay-d7d8c9650f AAAAAA111111-EF5D43AB3792-CCCCCC333333"]
    assert len(w.sent("group")) == 1


# ---- Claude's output

def test_parse_claude():
    d = {"action": "send", "text": "/answer x-1 5", "note": "n"}
    assert A.parse_claude(json.dumps({"structured_output": d}))["text"] == "/answer x-1 5"
    assert A.parse_claude(json.dumps({"result": "ok " + json.dumps(d)}))["action"] == "send"
    for bad, code in (("", 124), (json.dumps({"is_error": True, "result": "limit"}), 1), (json.dumps({"result": "hi"}), 0)):
        with pytest.raises(RuntimeError):
            A.parse_claude(bad, code)
