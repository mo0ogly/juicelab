"""Per-question quiz analysis and end-of-session debrief.

The overlay sends one ``quiz_completed`` event per submission with
``answers`` {Q1, Q2, Q3} (option index 0-3 for a multiple-choice question,
text for an open question, or null) and ``q1_score`` ..
``q3_score`` (100 = right, 0 = wrong ; see overlay/routes/juicelab.ts
scoreQuiz). This module turns those events into item statistics the teacher
can use in the debrief : success rate per question, the wrong option the
students chose most, and the questions to go over first.

Choices made here (teaching aids, not grading rules) :

* Only the FIRST submission of a student for a challenge counts : the quiz
  shows right/wrong after submitting, so later attempts measure the
  feedback, not the understanding.
* Options are reported as letters A-D (index 0-3). The option texts live in
  the private quiz packs, which the dashboard does not read : the teacher
  matches the letter with the pack or the teacher guide.
* A question is "to go over" when fewer than half of the students answered
  it right. The debrief keeps the three lowest rates.

Limits : with a handful of students the rates are indicative only ; they
describe this session, not the difficulty of the question nor a learning
effect. Malformed payloads never raise : the event or the question is left
out (see ``quiz_items``).
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping

from learning_story import _data

QUESTIONS = ("Q1", "Q2", "Q3")
LETTERS = ("A", "B", "C", "D")
DEBRIEF_SIZE = 3


def _choice(value: Any) -> str:
    """Option index -> letter ; anything else (null, open-question text,
    out of range, bool) -> "other"."""
    if isinstance(value, int) and not isinstance(value, bool) and 0 <= value < len(LETTERS):
        return LETTERS[value]
    return "other"


def quiz_items(events: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Item statistics from event rows, sorted by challenge key then question.

    Input : rows with ``student_token``, ``event_type``, ``challenge_key``,
    ``data_json`` (other events are ignored), in chronological order : the
    first ``quiz_completed`` of a (student, challenge) pair is kept.

    Each item : ``key``, ``question`` (Q1-Q3), ``n`` (students counted),
    ``correct``, ``rate`` (0-100, rounded), ``choices`` {A, B, C, D, other}
    counts, ``top_wrong`` (letter or "other" most chosen among wrong
    answers, None when nobody was wrong ; ties -> first in A-D order).

    A question is left out for a student when its score is not a number ;
    an event without challenge key or with an unreadable payload is left
    out entirely. Returns [] when there is no usable quiz event.
    """
    seen: set[tuple[str, str]] = set()
    stats: dict[tuple[str, str], dict[str, Any]] = {}
    for ev in events:
        key = ev["challenge_key"]
        if ev["event_type"] != "quiz_completed" or not key:
            continue
        pair = (ev["student_token"], key)
        if pair in seen:
            continue
        data = _data(ev)
        if not data:
            continue
        seen.add(pair)
        answers = data.get("answers") if isinstance(data.get("answers"), dict) else {}
        for i, q in enumerate(QUESTIONS, start=1):
            score = data.get("q%d_score" % i)
            if not isinstance(score, (int, float)) or isinstance(score, bool):
                continue
            item = stats.setdefault((key, q), {
                "key": key, "question": q, "n": 0, "correct": 0,
                "choices": {c: 0 for c in LETTERS + ("other",)},
                "_wrong": {c: 0 for c in LETTERS + ("other",)},
            })
            choice = _choice(answers.get(q))
            item["n"] += 1
            item["choices"][choice] += 1
            if score >= 100:
                item["correct"] += 1
            else:
                item["_wrong"][choice] += 1
    items = []
    for item in stats.values():
        wrong = item.pop("_wrong")
        top = max(wrong.values())
        item["top_wrong"] = next(c for c, v in wrong.items() if v == top) if top else None
        item["rate"] = round(100 * item["correct"] / item["n"])
        items.append(item)
    items.sort(key=lambda i: (i["key"], i["question"]))
    return items


def debrief(items: list[dict[str, Any]],
            challenges: list[dict[str, Any]]) -> dict[str, Any]:
    """What to go over at the end of the session.

    ``items`` : output of quiz_items. ``challenges`` : the session report
    challenge rows (``key``, ``avg_hints``). Returns ``questions`` (at most
    DEBRIEF_SIZE items with a rate under 50, lowest rate first, then most
    students, then key and question) and ``costly`` (the challenge row with
    the highest average hint count, None when no hint was used ; ties ->
    smallest key).
    """
    hard = [i for i in items if i["rate"] < 50]
    hard.sort(key=lambda i: (i["rate"], -i["n"], i["key"], i["question"]))
    used = [c for c in challenges if c["avg_hints"] > 0]
    costly = min(used, key=lambda c: (-c["avg_hints"], c["key"])) if used else None
    return {"questions": hard[:DEBRIEF_SIZE], "costly": costly}
