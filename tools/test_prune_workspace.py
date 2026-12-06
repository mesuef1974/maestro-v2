"""اختبار prune_workspace (W-20261014-001): العرض لا يحذف، و--apply يحترم الشروط الآمنة."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import pytest

T = Path(__file__).resolve().parent
sys.path.insert(0, str(T))
import prune_workspace as pw  # noqa: E402

OLD = time.time() - 10 * 86400


@pytest.fixture(autouse=True)
def _isolated_log(tmp_path, monkeypatch):
    """يمنع الاختبارات من الكتابة في prune_log.jsonl الحيّ فتتّسخ الشجرة (W-20261027-035)."""
    monkeypatch.setattr(pw, "LOG", tmp_path / "prune_log.jsonl")


def mk(root: Path, card: str, head: str, files: dict, mtime: float):
    d = root / card / head
    d.mkdir(parents=True)
    for name, size in files.items():
        (d / name).write_bytes(b"x" * size)
    os.utime(d, (mtime, mtime))
    return d


def run(tmp_path, states, apply=False):
    return pw.run(apply, evidence=tmp_path / "ev", tmp=tmp_path / "tmp", states=states, worktrees=False, containers=False, session_dbs=False, networks=False)


def test_dry_run_does_not_delete(tmp_path):
    mk(tmp_path / "ev", "W-1", "aaa", {"a.png": 10, "manifest.json": 5}, OLD)
    mk(tmp_path / "ev", "W-1", "bbb", {"b.png": 10}, OLD + 100)
    res = run(tmp_path, {"W-1": "published"})
    assert res["mode"] == "dry-run" and res["evidence"]["files"] >= 1
    assert (tmp_path / "ev/W-1/aaa/a.png").exists()


def test_apply_keeps_manifest_and_text_and_unknown_and_unpublished(tmp_path):
    ev = tmp_path / "ev"
    mk(ev, "W-1", "aaa", {"a.png": 10, "manifest.json": 5, "n.md": 3}, OLD)
    mk(ev, "W-1", "bbb", {"b.png": 10}, OLD + 100)
    mk(ev, "W-2", "ccc", {"c.png": 10}, OLD)  # مجهولة
    mk(ev, "W-3", "ddd", {"d.png": 10}, OLD)  # معتمدة لم تُنشر
    run(tmp_path, {"W-1": "published", "W-3": "approved"}, apply=True)
    assert not (ev / "W-1/aaa/a.png").exists()
    assert (ev / "W-1/aaa/manifest.json").exists() and (ev / "W-1/aaa/n.md").exists()
    assert (ev / "W-2/ccc/c.png").exists() and (ev / "W-3/ddd/d.png").exists()


def test_merged_not_yet_published_is_kept(tmp_path):
    ev = tmp_path / "ev"
    mk(ev, "W-9", "aaa", {"a.png": 10}, OLD)
    run(tmp_path, {"W-9": "merged"}, apply=True)
    assert (ev / "W-9/aaa/a.png").exists()


def test_latest_head_grace_3_days(tmp_path):
    ev = tmp_path / "ev"
    mk(ev, "W-1", "new", {"n.png": 10}, time.time() - 3600)
    run(tmp_path, {"W-1": "published"}, apply=True)
    assert (ev / "W-1/new/n.png").exists()


def test_symlink_and_outside_root_never_deleted(tmp_path):
    ev = tmp_path / "ev"
    d = mk(ev, "W-1", "aaa", {"a.png": 10}, OLD)
    outside = tmp_path / "outside.png"
    outside.write_bytes(b"y")
    try:
        os.symlink(outside, d / "link.png")
    except (OSError, NotImplementedError):
        return
    run(tmp_path, {"W-1": "published"}, apply=True)
    assert outside.exists()


def test_tmp_reports_cleared_on_apply_only(tmp_path):
    (tmp_path / "tmp").mkdir()
    (tmp_path / "tmp/r.txt").write_bytes(b"z" * 4)
    run(tmp_path, {})
    assert (tmp_path / "tmp/r.txt").exists()
    pw.LOG = tmp_path / "log.jsonl"
    run(tmp_path, {}, apply=True)
    assert not (tmp_path / "tmp/r.txt").exists() and pw.LOG.exists()


def test_tree_slug_matches_session_db_script():
    assert pw.tree_slug("D:/x/.claude/worktrees/Determined-Golick-5f772e") == "determined_golick_5f772e"
    long = "a" * 39 + "-bcd"  # الحرفُ الأربعون شرطةٌ سفليّة ⇒ تُقصّ كما في `${slug%_}`
    assert pw.tree_slug("D:/x/" + long) == "a" * 39


def test_classify_drops_only_orphans_never_protected_or_connected():
    rows = [
        ("ss_live_tree", 100, 0),
        ("test_ss_live_tree", 50, 0),
        ("ss_gone_tree", 200, 0),
        ("test_ss_gone_tree", 70, 0),
        ("ss_gone_but_connected", 300, 2),
        ("ss_main_preview", 1, 0),
        ("ss_main_preview_g7", 9, 0),
        ("ss_integration_preview", 1, 0),
        ("ss_base_f1f4c06_preview", 1, 0),
        ("shschool_db", 1, 1),
        ("postgres", 1, 1),
        ("template0", 1, 0),
        ("unrelated_db", 1, 0),
    ]
    r = pw.classify_session_dbs(rows, {"live_tree"})
    assert sorted(o["name"] for o in r["orphans"]) == ["ss_gone_tree", "test_ss_gone_tree"]
    assert r["bytes"] == 270 and r["kept_live"] == 2
    assert r["kept_connected"] == ["ss_gone_but_connected"]
    assert r["preview_gens"] == {"count": 1, "bytes": 9}


def test_drop_refuses_protected_and_counts_only_dropped(monkeypatch):
    calls = []
    monkeypatch.setattr(pw, "_psql", lambda sql, container=None: calls.append(sql) or [])
    freed = pw.drop_session_dbs([{"name": "ss_main_preview", "bytes": 5}, {"name": "ss_gone", "bytes": 7}, {"name": 'ss_x"; drop', "bytes": 9}])
    assert freed == 7 and calls == ['DROP DATABASE "ss_gone"']


def test_scan_fails_closed_when_docker_or_git_fails(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("no docker")
    monkeypatch.setattr(pw, "_psql", boom)
    r = pw.scan_session_dbs()
    assert r["orphans"] == [] and r["error"] == "no docker"


# ── REP-09 (2026-12-05): أسماءُ العرض الحقيقيّ الذي سبق الإصلاح، فكلُّ قاعدةٍ لشجرةٍ مسجَّلةٍ تخرج من المرشَّحات ──
TREES_2026_12_05 = [
    "shschool_mvp", "preview-live-test", "runner-W-20261111-002-1111032502-r1", "wt_pypdf", "wt_swot", "wt_w032",
    "amazing-proskuriakova-202fdd", "brave-bouman-655472", "determined-golick-5f772e", "magical-montalcini-c69014",
    "main-preview", "merge-002b", "scheduler-quality-wave1", "session-expiry-w003", "w-20261020-012-review",
    "w001-movements-0426", "w007-relax", "w010-hot-paths-0426", "w013-004-quality", "w030-mobile-lcp", "w032-view-as",
    "w035", "w0601-1310", "w0701-004-railway", "w0701-gate", "w1020-011-excuse-followups", "w1020-018-guards",
    "w1021-025-clinic-notice", "w1021-034-referral", "wt032-0423",
]
#: ما كان العرضُ يحذفه وله شجرةٌ حيّة (بلاحقة _preview أو اسمِ جلسةٍ أقصر).
LIVE_WRONGLY_LISTED = [
    "test_ss_determined_golick", "ss_magical_montalcini_c69014_preview", "ss_preview_live_test_preview",
    "ss_w032_view_as_preview", "ss_w030_mobile_lcp_preview", "ss_w035_preview",
    "ss_runner_w_20261111_002_1111032502_r1_preview",
]


def slugs():
    return {pw.tree_slug("D:/x/" + t) for t in TREES_2026_12_05}


def test_live_tree_dbs_are_never_orphans():
    rows = [(n, 1, 0) for n in LIVE_WRONGLY_LISTED]
    r = pw.classify_session_dbs(rows, slugs())
    assert r["orphans"] == [] and r["kept_live"] == len(LIVE_WRONGLY_LISTED)


HELD_FIXTURE = {"ss_identity_shahaniya_v5", "ss_w016_evidence", "ss_w008_preview", "ss_hungry_saha_c911b7"}


def test_tracked_hold_file_parses_with_safe_names():
    held = pw.held_names()  # الملفُّ المودَع نفسُه؛ عددُه يتغيّر بقرار المالك فلا يُثبَّت هنا
    # القائمة قد تفرغ بقرار المالك؛ المطلوب أن يُقرأ الملف مجموعةً وأن تكون أسماؤه آمنة
    assert isinstance(held, set) and all(pw.SAFE_NAME.match(n) for n in held)


def test_held_prod_seed_and_pin_db_are_kept():
    held = HELD_FIXTURE
    rows = [(n, 1, 0) for n in sorted(held)] + [
        ("ss_prod_review_v5", 1, 0), ("ss_preview_base", 1, 0), ("ss_w0701_031_rebased_pv", 1, 0), ("ss_gone_tree_x", 5, 0)]
    r = pw.classify_session_dbs(rows, slugs(), protected={"ss_w0701_031_rebased_pv"}, held=held)
    assert [o["name"] for o in r["orphans"]] == ["ss_gone_tree_x"]
    assert sorted(r["kept_held"]) == sorted(held | {"ss_prod_review_v5"})


def test_preview_generations_only_older_than_current_and_never_when_unknown():
    rows = [("ss_main_preview_g60", 3, 0), ("ss_main_preview_g72", 3, 0), ("ss_main_preview_g73", 3, 0),
            ("ss_main_preview_g74", 3, 0), ("ss_main_preview_g71", 3, 1)]
    r = pw.classify_session_dbs(rows, slugs(), gen=73)
    assert sorted(o["name"] for o in r["orphans"]) == ["ss_main_preview_g60", "ss_main_preview_g72"]
    assert r["kept_connected"] == ["ss_main_preview_g71"] and r["preview_gens"]["count"] == 5
    assert pw.classify_session_dbs(rows, slugs(), gen=None)["orphans"] == []


def test_short_core_matches_only_exactly_and_plain_test_dbs_are_candidates():
    assert pw.db_core("test_ss_wt032_0423") == "wt032_0423" and pw.db_core("ss_w035_pv") == "w035"
    rows = [("test_db", 1, 0), ("w004_df_test", 1, 0), ("test_w041_birth", 1, 0), ("unrelated_db", 1, 0)]
    r = pw.classify_session_dbs(rows, slugs() | {"db_tools"})
    assert sorted(o["name"] for o in r["orphans"]) == ["test_db", "test_w041_birth", "w004_df_test"]


def test_droppable_guard_is_independent_of_classification():
    assert pw.droppable("ss_gone", None) and pw.droppable("test_db", None)
    assert not pw.droppable("ss_prod_review_v5", None) and not pw.droppable("ss_preview_base", None)
    assert not pw.droppable("ss_main_preview_g5", None) and pw.droppable("ss_main_preview_g5", 7)
    assert not pw.droppable("ss_main_preview_g7", 7) and not pw.droppable("unrelated_db", None)


def test_dynamic_protected_reads_pin_db_and_db_name_without_other_keys(tmp_path):
    state = tmp_path / "state"
    state.mkdir()
    (state / "pin_db").write_text("ss_w0701_031_rebased_pv\n", encoding="utf-8")
    (state / "db_gen").write_text("73\n", encoding="utf-8")
    (tmp_path / ".env").write_text("SECRET_KEY=x\nDB_NAME = 'ss_root_dev'\n", encoding="utf-8")
    assert pw.dynamic_protected(str(tmp_path), state) == {"ss_w0701_031_rebased_pv", "ss_root_dev"}
    assert pw.current_gen(state) == 73 and pw.current_gen(None) is None and pw.current_gen(tmp_path) is None


def test_held_file_missing_or_corrupt_raises_so_nothing_is_dropped(tmp_path, monkeypatch):
    with pytest.raises(OSError):
        pw.held_names(tmp_path / "none.json")
    missing = tmp_path / "none.json"
    real = pw.held_names
    monkeypatch.setattr(pw, "_psql", lambda sql, container=None: ["ss_gone_tree|5|0"])
    monkeypatch.setattr(pw, "live_tree_slugs", lambda repo=None: {"x_tree"})
    monkeypatch.setattr(pw, "preview_state", lambda: None)
    monkeypatch.setattr(pw, "held_names", lambda path=missing: real(path))
    r = pw.scan_session_dbs()
    assert r["orphans"] == [] and r["error"]
    bad = tmp_path / "bad.json"
    bad.write_text("{", encoding="utf-8")
    with pytest.raises(ValueError):
        pw.held_names(bad)


def test_classify_networks():
    now = 10_000.0
    nets = [
        ("runner-runner-w-20261111-002-1111032502-r1-net", 0, 0.0),  # شجرتُه حيّة (بحروفٍ كبيرة في اسمها)
        ("runner-runner-w-20261107-020-1107165039-r1-net", 0, 0.0),  # شجرتُه زالت
        ("schoolos-w0409-001_default", 0, 0.0),
        ("schoolos-gone-tree_default", 1, 0.0),  # عليها حاوية
        ("schoolos-new-tree_default", 0, now - 60),  # أحدثُ من ساعة
        ("schoolos-main-preview-net", 0, 0.0), ("shschool_mvp_default", 0, 0.0), ("misk_default", 0, 0.0), ("mp_check", 0, 0.0),
    ]
    trees = {t.lower() for t in TREES_2026_12_05}
    r = pw.classify_networks(nets, trees, now)
    assert r["orphans"] == ["runner-runner-w-20261107-020-1107165039-r1-net", "schoolos-w0409-001_default"]
    assert r["kept_live"] == 1 and r["kept_used"] == ["schoolos-gone-tree_default"] and r["kept_young"] == ["schoolos-new-tree_default"]


def test_networks_fail_closed_and_remove_refuses_foreign(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("no docker")
    monkeypatch.setattr(pw, "_docker", boom)
    monkeypatch.setattr(pw, "live_tree_paths", lambda repo=None: ["D:/x/w035"])  # خادمُ CI بلا D:/shschool_mvp
    r = pw.scan_networks()
    assert r["orphans"] == [] and r["error"] == "no docker"
    calls = []
    monkeypatch.setattr(pw, "_docker", lambda *a: calls.append(a) or "")
    assert pw.remove_networks(["misk_default", "shschool_mvp_default", "schoolos-gone_default"]) == ["schoolos-gone_default"]
    assert calls == [("network", "rm", "schoolos-gone_default")]


# ── التشغيلُ الأسبوعيّ بيد المشغّل (قرار المالك 2026-12-05) ──
def fake_run(calls, error=None):
    def _run(apply=False, **k):
        calls.append(apply)
        return {"mode": "apply", "session_dbs": {"error": error}, "networks": {"error": None}}
    return _run


def test_weekly_runs_once_a_week_with_apply(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(pw, "run", fake_run(calls))
    st = tmp_path / "s" / "prune_state.json"
    t0 = 1_000_000.0
    assert pw.weekly(st, t0) is not None and calls == [True]
    assert pw.weekly(st, t0 + 6 * 86400) is None and calls == [True]
    assert pw.weekly(st, t0 + 7 * 86400) is not None and calls == [True, True]
    assert not (tmp_path / "s" / "prune_state.json.lock").exists()


def test_weekly_failed_scan_retries_after_an_hour_not_every_cycle(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(pw, "run", fake_run(calls, error="no docker"))
    st = tmp_path / "prune_state.json"
    t0 = 1_000_000.0
    pw.weekly(st, t0)
    assert pw.weekly(st, t0 + 600) is None and len(calls) == 1
    pw.weekly(st, t0 + 3600)
    assert len(calls) == 2


def test_weekly_skips_while_another_run_holds_the_lock(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(pw, "run", fake_run(calls))
    st = tmp_path / "prune_state.json"
    lock = tmp_path / "prune_state.json.lock"
    lock.write_text("", encoding="utf-8")
    assert pw.weekly(st, 1_000_000.0) is None and calls == []
    old = time.time() - 2 * pw.LOCK_STALE_S
    os.utime(lock, (old, old))  # قفلُ تشغيلٍ سقط
    assert pw.weekly(st, 1_000_000.0) is not None and calls == [True]


def test_runner_prune_tick_spawns_weekly_hidden(monkeypatch):
    import runner
    seen = {}

    def popen(args, **kw):
        seen["args"], seen["kw"] = args, kw

    monkeypatch.setattr(runner.subprocess, "Popen", popen)
    runner.prune_tick()
    assert seen["args"][-2:] == [str(T / "prune_workspace.py"), "--weekly"]
    assert seen["kw"]["stdin"] is runner.subprocess.DEVNULL
    assert seen["kw"]["creationflags"] == getattr(runner.subprocess, "CREATE_NO_WINDOW", 0)


def test_apply_logs_the_names_actually_dropped_and_errors(tmp_path, monkeypatch):
    monkeypatch.setattr(pw, "scan_session_dbs", lambda: pw.classify_session_dbs(
        [("ss_gone_a", 5, 0), ("ss_gone_b", 7, 0)], {"x_tree"}) | {"error": None})
    monkeypatch.setattr(pw, "scan_networks", lambda: pw.classify_networks([], set(), 0.0) | {"error": "no docker"})
    monkeypatch.setattr(pw, "_psql", lambda sql, container=None: (_ for _ in ()).throw(RuntimeError("in use")) if "ss_gone_b" in sql else [])
    pw.run(True, evidence=tmp_path / "ev", tmp=tmp_path / "tmp", states={}, worktrees=False, containers=False)
    entry = pw.json.loads(pw.LOG.read_text(encoding="utf-8").splitlines()[-1])
    assert entry["dbs_dropped"] == ["ss_gone_a"] and entry["session_dbs_dropped"] == 1 and entry["freed_db_bytes"] == 5
    assert entry["networks_removed"] == [] and entry["errors"] == {"networks": "no docker"}
