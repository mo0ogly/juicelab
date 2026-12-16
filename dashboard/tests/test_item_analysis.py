"""item_analysis.py : per-question quiz analysis and session debrief.

Pure functions over event rows (same shape as session_report.cohort_events),
plus one integration test through session_report.build_session_report.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import item_analysis  # noqa: E402


def _row(token, et, key, ts, data=None):
    return {
        "student_token": token, "event_type": et, "challenge_key": key,
        "data_json": json.dumps(data) if data is not None else None,
        "client_ts": ts, "server_ts": ts,
    }


def _quiz(token, key, ts, answers, scores):
    data = {"score": round(sum(scores) / 3), "answers": answers}
    for i, s in enumerate(scores, start=1):
        data["q%d_score" % i] = s
    return _row(token, "quiz_completed", key, ts, data)


def _item(items, key, q):
    return next(i for i in items if i["key"] == key and i["question"] == q)


def test_no_quiz_gives_empty_analysis():
    events = [_row("s1", "hint_revealed", "xss", "2026-12-16T09:00:00Z", {"level": 1})]
    assert item_analysis.quiz_items(events) == []
    assert item_analysis.debrief([], []) == {"questions": [], "costly": None}


def test_rate_choices_and_top_wrong_option():
    events = [
        _quiz("s1", "xss", "2026-12-16T09:00:00Z", {"Q1": 1, "Q2": 0, "Q3": 2}, [100, 0, 100]),
        _quiz("s2", "xss", "2026-12-16T09:05:00Z", {"Q1": 1, "Q2": 3, "Q3": 2}, [100, 0, 100]),
        _quiz("s3", "xss", "2026-12-16T09:06:00Z", {"Q1": 0, "Q2": 3, "Q3": 2}, [0, 0, 100]),
    ]
    items = item_analysis.quiz_items(events)
    q2 = _item(items, "xss", "Q2")
    assert q2["n"] == 3 and q2["correct"] == 0 and q2["rate"] == 0
    assert q2["choices"] == {"A": 1, "B": 0, "C": 0, "D": 2, "other": 0}
    assert q2["top_wrong"] == "D"
    q1 = _item(items, "xss", "Q1")
    assert q1["correct"] == 2 and q1["rate"] == 67 and q1["top_wrong"] == "A"
    q3 = _item(items, "xss", "Q3")
    assert q3["rate"] == 100 and q3["top_wrong"] is None


def test_only_first_attempt_per_student_counts():
    events = [
        _quiz("s1", "xss", "2026-12-16T09:00:00Z", {"Q1": 0, "Q2": 0, "Q3": 0}, [0, 0, 0]),
        _quiz("s1", "xss", "2026-12-16T09:10:00Z", {"Q1": 1, "Q2": 1, "Q3": 1}, [100, 100, 100]),
    ]
    q1 = _item(item_analysis.quiz_items(events), "xss", "Q1")
    assert q1["n"] == 1 and q1["correct"] == 0 and q1["choices"]["A"] == 1


def test_partial_and_malformed_payloads():
    events = [
        # Q2 null (no answer), Q3 out of range, Q1 string : counted as "other".
        _quiz("s1", "xss", "2026-12-16T09:00:00Z", {"Q1": "1", "Q2": None, "Q3": 7}, [0, 0, 0]),
        # q2 score missing : Q2 not counted for s2, Q1/Q3 are.
        _row("s2", "quiz_completed", "xss", "2026-12-16T09:01:00Z",
             {"answers": {"Q1": 1, "Q3": 2}, "q1_score": 100, "q3_score": 100}),
        # unreadable payload : ignored.
        {**_row("s3", "quiz_completed", "xss", "2026-12-16T09:02:00Z"), "data_json": "{not json"},
        # no challenge key : ignored.
        _quiz("s4", None, "2026-12-16T09:03:00Z", {"Q1": 1, "Q2": 1, "Q3": 1}, [100, 100, 100]),
    ]
    items = item_analysis.quiz_items(events)
    q1 = _item(items, "xss", "Q1")
    assert q1["n"] == 2 and q1["correct"] == 1 and q1["choices"]["other"] == 1
    q2 = _item(items, "xss", "Q2")
    assert q2["n"] == 1 and q2["choices"]["other"] == 1
    assert _item(items, "xss", "Q3")["choices"]["other"] == 1


def test_debrief_ranks_hardest_questions_and_costliest_challenge():
    events = [
        _quiz("s1", "a", "2026-12-16T09:00:00Z", {"Q1": 0, "Q2": 0, "Q3": 0}, [0, 100, 100]),
        _quiz("s1", "b", "2026-12-16T09:00:00Z", {"Q1": 0, "Q2": 0, "Q3": 0}, [0, 0, 100]),
    ]
    items = item_analysis.quiz_items(events)
    challenges = [
        {"key": "a", "attempted": 2, "solved": 2, "avg_hints": 1.0, "rework": False},
        {"key": "b", "attempted": 2, "solved": 1, "avg_hints": 3.5, "rework": True},
    ]
    d = item_analysis.debrief(items, challenges)
    assert [(q["key"], q["question"]) for q in d["questions"]] == [("a", "Q1"), ("b", "Q1"), ("b", "Q2")]
    assert d["costly"]["key"] == "b"


def test_debrief_without_hints_has_no_costly_challenge():
    challenges = [{"key": "a", "attempted": 1, "solved": 1, "avg_hints": 0.0, "rework": False}]
    assert item_analysis.debrief([], challenges)["costly"] is None


@pytest.fixture
def db_mod(tmp_path, monkeypatch):
    monkeypatch.setenv("DASHBOARD_DB", str(tmp_path / "d.sqlite"))
    for name in ("DASHBOARD_CONFIG_JSON", "DASHBOARD_MONITOR_SESSION_MIN"):
        monkeypatch.delenv(name, raising=False)
    for m in ["db", "db_alerts", "monitor", "learning_story", "session_report", "item_analysis"]:
        sys.modules.pop(m, None)
    import db
    db.init_schema()
    return db


def test_session_report_carries_item_analysis(db_mod):
    import session_report
    rows = [
        ("s1", "hint_revealed", "xss", {"level": 1, "cost_pct": 5}),
        ("s1", "quiz_completed", "xss",
         {"score": 33, "answers": {"Q1": 2, "Q2": 1, "Q3": 0}, "q1_score": 100, "q2_score": 0, "q3_score": 0}),
    ]
    with db_mod.get_connection() as c:
        for i, (tok, et, key, data) in enumerate(rows):
            ts = "2026-12-16T09:0%d:00+00:00" % i
            c.execute(
                "INSERT INTO events (cohort_id, student_token, event_type, challenge_key, "
                "client_ts, server_ts, data_json, instance_label) VALUES ('c1', ?, ?, ?, ?, ?, ?, '')",
                (tok, et, key, ts, ts, json.dumps(data)),
            )
        c.commit()
        report = session_report.build_session_report(c, "c1")
    assert _item(report["quiz_items"], "xss", "Q2")["top_wrong"] == "B"
    assert report["debrief"]["costly"]["key"] == "xss"
    assert [q["question"] for q in report["debrief"]["questions"]] == ["Q2", "Q3"]


TEACHER = "teacher-test-token-0123456789"


@pytest.mark.parametrize("lang,label", [("fr", "Debrief : a reprendre"), ("en", "Debrief: go over first")])
def test_report_page_shows_debrief_in_both_languages(db_mod, monkeypatch, lang, label):
    monkeypatch.setenv("DASHBOARD_TEACHER_TOKEN", TEACHER)
    monkeypatch.setenv("DASHBOARD_PROOF_SECRET", "proof-test-token-very-long-32chars!")
    monkeypatch.setenv("DASHBOARD_MONITOR_ENABLED", "0")
    for m in ["app", "cohort_summary", "sse_pubsub", "students_routes", "session_report_routes"]:
        sys.modules.pop(m, None)
    data = {"score": 0, "answers": {"Q1": 3, "Q2": None, "Q3": 0}, "q1_score": 0, "q2_score": 0, "q3_score": 0}
    with db_mod.get_connection() as c:
        c.execute(
            "INSERT INTO events (cohort_id, student_token, event_type, challenge_key, "
            "client_ts, server_ts, data_json, instance_label) VALUES ('c1', 's1', 'quiz_completed', 'xss', "
            "'2026-12-16T09:00:00+00:00', '2026-12-16T09:00:00+00:00', ?, '')",
            (json.dumps(data),),
        )
        c.commit()
    from app import create_app
    r = create_app().test_client().get(
        "/admin/session-report?cohort=c1&lang=" + lang, headers={"X-Teacher-Token": TEACHER})
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    assert label in html
    assert "REPORT_" not in html, "every label is translated"
    assert ("autre" if lang == "fr" else "other") in html  # Q2 null answer
