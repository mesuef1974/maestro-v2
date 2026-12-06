from __future__ import annotations

import pr_red as r


def chk(name, conclusion, when, url="https://github.com/x/y/actions/runs/77/job/1"):
    return {"name": name, "conclusion": conclusion, "status": "COMPLETED", "completedAt": when, "detailsUrl": url}


def test_cancelled_superseded_by_newer_success_is_not_red():
    c = r.classify([chk("pytest", "CANCELLED", "2026-10-02T10:00"), chk("pytest", "SUCCESS", "2026-10-02T10:30")])
    assert c["failed"] == [] and c["cancelled"] == []


def test_real_failure_is_red_and_cancelled_alone_is_info():
    c = r.classify([chk("axe", "FAILURE", "2026-10-02T10:00"), chk("lint", "CANCELLED", "2026-10-02T10:00")])
    assert [x["name"] for x in c["failed"]] == ["axe"] and [x["name"] for x in c["cancelled"]] == ["lint"]


def test_newer_run_replaces_older_failure():
    c = r.classify([chk("pytest", "FAILURE", "2026-10-02T10:00"), chk("pytest", "SUCCESS", "2026-10-02T11:00")])
    assert c["failed"] == []


def test_report_has_check_error_card_and_session():
    pr = {"number": 9, "title": "إصلاح (W-20261002-013)", "body": "", "headRefName": "claude/x",
          "statusCheckRollup": [chk("ملخص بوابة الجودة", "FAILURE", "2026-10-02T10:00")]}
    rep = r.report_for(pr, runner=lambda rid: "x\nFAILED tests/test_a.py::t - assert 1 == 2\n", session_lookup=lambda b: "0405 · واجهة")
    assert rep["card"] == "W-20261002-013" and rep["session"] == "0405 · واجهة"
    assert "FAILED tests/test_a.py" in rep["checks"][0]["error"]
    text = r.render(rep)
    assert "ملخص بوابة الجودة" in text and "W-20261002-013" in text and "0405" in text


def test_green_pr_has_no_report():
    pr = {"number": 1, "title": "t", "body": "", "headRefName": "b", "statusCheckRollup": [chk("a", "SUCCESS", "2026-10-02T10:00")]}
    assert r.report_for(pr) is None


# ── سطرُ الخطأ الفعليّ لا نصُّ الخطوة (مطابقٌ لـ #1620 في المنصّة) ──
JOB, STEP = "وسمُ تعديل البوّابة", "مساراتُ البوّابة تحتاج وسمَ المالك"


def _log(rows, job=JOB, step=STEP, esc="^["):
    """سجلٌّ بصيغة `gh run view --log-failed`: الوظيفة⇥الخطوة⇥الطابع النصّ؛ وأوّلُ سطرٍ يبدأ بـ BOM كالسجلّ الحقيقيّ."""
    out = []
    for i, t in enumerate(rows):
        t = t.replace("<C>", esc + "[36;1m").replace("<R>", esc + "[0m")
        out.append(f"{job}\t{step}\t{chr(0xFEFF) if i == 0 else ''}2026-12-06T01:57:54.59{i:05d}Z {t}")
    return "\n".join(out) + "\n"


RUN_BLOCK = [
    '##[group]Run if [ "$EVENT" = "merge_group" ]; then',
    '<C>if ! git show "$BASE:scripts/ci_sensitive_paths.py" > "$TOOL"; then<R>',
    '<C>  echo "::error::scripts/ci_sensitive_paths.py غائبةٌ في فرع الأساس"<R>',
    "<C>fi<R>",
    "shell: /usr/bin/bash -e {0}",
    "env:",
    "  EVENT: pull_request",
    "##[endgroup]",
]
REAL = "##[error]يعدّل بوّابةَ المراجعة (`.github/workflows/backup.yml`) ولا يحمل وسم «تعديل-بوابة»"
EXIT1 = "##[error]Process completed with exit code 1."


def _err(log, name=JOB):
    return r.first_error(chk(name, "FAILURE", "2026-12-06T01:57"), runner=lambda rid: log)


def test_error_skips_run_block_echo_and_bom_and_caret_colors():
    e = _err(_log([*RUN_BLOCK, REAL, EXIT1]))
    assert e.startswith("يعدّل بوّابةَ المراجعة"), e
    assert "echo" not in e and "[36;1m" not in e and "##[error]" not in e


def test_error_same_with_real_escape_character():
    e = _err(_log([*RUN_BLOCK, REAL, EXIT1], esc="\x1b"))
    assert e.startswith("يعدّل بوّابةَ المراجعة"), e


def test_failed_line_outside_run_block_beats_generic_exit_code():
    e = _err(_log([*RUN_BLOCK, "FAILED tests/test_x.py::test_y - AssertionError", EXIT1]))
    assert e == "FAILED tests/test_x.py::test_y - AssertionError"


def test_generic_exit_code_is_last_resort():
    assert _err(_log([*RUN_BLOCK, "##[error]Process completed with exit code 2."])) == "Process completed with exit code 2."


def test_non_run_group_is_real_output():
    e = _err(_log(["##[group]نتائج", "Error: boom happened", "##[endgroup]", EXIT1]))
    assert e == "Error: boom happened"


def test_run_log_is_narrowed_to_the_failed_check_job():
    other = _log(["##[error]pytest shard 3 فشل", EXIT1], job="pytest shard 3/8", step="Run pytest")
    log = other + _log([*RUN_BLOCK, REAL, EXIT1])
    assert _err(log).startswith("يعدّل بوّابةَ المراجعة")
    assert _err(log, name="pytest shard 3/8") == "pytest shard 3 فشل"
