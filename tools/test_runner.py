"""اختباراتُ المشغّل (D-519م): الاختيار، القفل، الإصلاح مرّتين، الإحالة، التراجع الآليّ، وتسجيل الكلفة."""
import os
import sys
import time
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger  # noqa: E402
import runner  # noqa: E402

CFG = runner.load_config(Path("/nonexistent"))
CFG["health_url"] = "x"


def _card(lp, cid="W-20261104-901", size="صغير", state="routed", **extra):
    ledger.append_event("created", cid, {"problem": "مشكلة", "impact": "أثر", "accept": ["يمرّ الاختبار"], "priority": "P2",
                                         "runner_size": size, **extra}, lp)
    ledger.append_event("state", cid, {"state": state, "by": "t"}, lp)


class Fake(runner.Effects):
    def __init__(self, verify=(True,), healthy=True, rollback=True, gate=True, window=True, turns=3, cost=0.1, files=("a.py",)):
        super().__init__(CFG)
        self.verify_q, self.is_healthy, self.can_rollback, self.gate, self.window = list(verify), healthy, rollback, gate, window
        self.turns, self.cost, self.files = turns, cost, list(files)
        self.runs = 0
        self.ci = "green"
        self.merge_state = "MERGED"
        self.passed = []  # فحوصٌ ناجحة بأسمائها (فحصا الهجرة لدمج D-532م)
        self.prod = "oid1"
        self.old_prs = []
        self.removed = False
        self.merged = False

    def preflight(self): pass
    def prepare_tree(self, cid, round_no=1): return "/t", "claude/runner-x"
    def run_model(self, tree, prompt, model, budget):
        self.runs += 1
        return runner.Result(True, getattr(self, "answer", "تم\nعقد الإنجاز:\n- م1: لا اختبار — منفّذ وهميّ"), self.cost, self.turns)
    def verify(self, tree):
        self.calls = getattr(self, "calls", []) + ["verify"]
        return (self.verify_q.pop(0) if len(self.verify_q) > 1 else self.verify_q[0]), "سجلّ الفشل"
    def autoformat(self, tree):
        self.calls = getattr(self, "calls", []) + ["autoformat"]
        return []
    def regenerate(self, tree, declared=()):
        self.regens = getattr(self, "regens", 0) + 1
        return list(getattr(self, "regen_made", []))
    def changed(self, tree): return self.files
    def diff(self, tree): return "diff"
    def commit_push(self, tree, branch, files, msg): return "h1"
    def open_pr(self, tree, branch, title, body): return 7
    def set_pr_body(self, tree, pr, body): self.pr_bodies = getattr(self, 'pr_bodies', []) + [body]
    def close_old_prs(self, tree, cid, new): return self.old_prs
    def checks_state(self, tree, pr): return self.ci
    def pending_app_checks(self, tree, pr): return list(getattr(self, "app_pending", []))

    def passed_names(self, tree, pr): return list(self.passed)
    def failed_checks(self, tree, pr): return "Ruff"
    def failed_names(self, tree, pr): return list(getattr(self, "failed", ["Ruff"])) if self.ci == "red" else []
    def infra_runs(self, tree, pr): return dict(getattr(self, "cancelled", {})) if self.ci == "red" else {}
    def main_red(self, tree, oid): return dict(getattr(self, "main_infra", {})), list(getattr(self, "main_real", []))
    def deploy_skipped(self, tree, oid): return list(getattr(self, "skipped", []))
    def seed_script(self, tree, prompt):
        self.seed_prompts = getattr(self, "seed_prompts", []) + [prompt]
        q = getattr(self, "seed_q", ["```python" + chr(10) + "print(1)" + chr(10) + "```"])
        return runner.Result(True, q.pop(0) if len(q) > 1 else q[0], 0.05, 3)

    def run_seed(self, script):
        q = getattr(self, "seed_runs", [(True, "PREVIEW_PATH=/quality/observations/1/pdf/view/")])
        return q.pop(0) if len(q) > 1 else q[0]

    def map_rls(self, account):
        self.mapped = account
        return getattr(self, "map_result", (True, ""))

    def pdf_fallback_fonts(self, path, account):
        return list(getattr(self, "fallback", []))

    def page_status(self, path, account):
        return getattr(self, "page_code", 200)

    def check_seed(self, path, account):
        q = getattr(self, "seed_checks", [(True, "PREVIEW_STATUS=200")])
        return q.pop(0) if len(q) > 1 else q[0]

    def slot_up(self, tree, port):
        self.slots = getattr(self, "slots", []) + [port]
        return getattr(self, "slot_ok", True), "log"

    def menu_gap(self, tree, card): return getattr(self, "menu", [])
    def asset_gap(self, tree, card): return []
    def parent_of(self, tree, oid): return "good1234abcd"
    def slot_serves(self, port, head): return getattr(self, "slot_live", True)
    def wake_docker(self, docker=None): return getattr(self, "docker_alive", True)
    def slot_down(self, port): self.downs = getattr(self, "downs", []) + [port]
    def slot_projects(self): return list(getattr(self, "projects", []))
    def containers(self): return list(getattr(self, "boxes", []))
    def container_rm(self, name): self.rm_boxes = getattr(self, "rm_boxes", []) + [name]
    def project_down(self, project): self.downed = getattr(self, "downed", []) + [project]
    def preview_tick(self): self.ticks = getattr(self, "ticks", 0) + 1
    def preview_release(self): self.releases = getattr(self, "releases", 0) + 1
    def close_pr(self, tree, pr): self.closed_pr = pr

    def preview_state(self):
        if not getattr(self, "pinned", ""):
            return {}
        return {"mode": "pin", "pin_tree": self.pinned, "pin_until": str(int(runner.time.time()) + 600)}

    def preview_pin(self, tree):
        self.pins = getattr(self, "pins", []) + [tree]
        self.pinned = tree


    def rerun_failed(self, tree, run_id):
        self.reruns = getattr(self, "reruns", []) + [run_id]
        return True

    def pr_body_of(self, tree, pr): return (getattr(self, "pr_bodies", None) or [""])[-1]
    def gate_reasons(self, tree, pr): return "سبب"
    def gate_allows(self, tree, pr): return self.gate
    def remote_head(self, branch): return getattr(self, "pushed_head", "h1")
    def merge(self, tree, pr):
        self.merged = True
        return True
    def in_deploy_window(self, tree, pr=0): return self.window
    def healthy(self): return self.is_healthy
    def pr_state(self, tree, pr): return self.merge_state, "oid1"
    def recent_merged(self, tree):
        self.merged_scans = getattr(self, "merged_scans", 0) + 1
        return dict(getattr(self, "merged_prs", {}))  # فارغٌ افتراضًا: لا تُتبنّى المغلقةُ في الاختبارات القائمة
    def pr_conflicted(self, tree, pr): return getattr(self, "conflicted", False)
    def merge_main(self, tree, branch):
        self.main_merges = getattr(self, "main_merges", []) + [branch]
        if getattr(self, "main_head", ""):
            self.pushed_head = self.main_head
        return getattr(self, "main_head", "")
    def prod_status(self): return self.prod, self.is_healthy
    def contains(self, tree, oid, prod): return prod == "oid1"
    def main_sha(self): return "good1234abcd"
    def rollback(self, sha, reason):
        self.rolled_to = sha
        return self.can_rollback
    def remove_tree(self, tree): self.removed = True
    def drop_merged_branch(self, branch, head):
        self.dropped = (branch, head)
        return True
    def review_diff(self, tree): return "الفرق الكامل"
    def branch_diff(self, tree): return "فرق الفرع"
    def branch_files(self, tree): return list(getattr(self, "branch", []))
    def own_renames(self, tree, card): return list(getattr(self, "renames", []))
    def ci_log(self, tree, pr): return "FAILED tests/test_y.py"
    def review(self, tree, card, budget):
        self.reviews = getattr(self, "reviews", 0) + 1
        q = getattr(self, "review_q", [[]])
        missing = q.pop(0) if len(q) > 1 else q[0]
        if missing is None:
            return runner.Result(False, "جواب غير مقروء"), []
        return runner.Result(True, "", 0.02, 1), missing


@pytest.fixture(autouse=True)
def _no_live_runner_files(tmp_path, monkeypatch):
    """القياسُ والنبضُ لا يُكتبان في دفتر المشغّل الحيّ حين تُشغَّل الاختبارات في نسخته (كان runner.beat يُكتب فيها)."""
    monkeypatch.setattr(runner, "SLOW_LOG", tmp_path / "cycle_timing.jsonl")
    monkeypatch.setattr(runner, "BEAT", tmp_path / "runner.beat")


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "OWNER_QUEUE", tmp_path / "owner_queue.md")
    monkeypatch.setattr(runner, "REQUESTS", tmp_path / "requests")
    monkeypatch.setattr(runner, "FAIL_DIFFS", tmp_path / "fail_diffs")
    monkeypatch.setattr(runner, "SEED_SCRIPTS", tmp_path / "seed_scripts")
    return tmp_path / "e.jsonl", tmp_path / "lock"


def _until_closed(fx, lp, lock):
    """أحمرُ CI يأخذ جولاتِ إصلاحٍ قبل الإغلاق."""
    for _ in range(runner.CI_FIX_MAX):
        assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_ci"
    return runner.run_cycle(CFG, fx, lp, lock)


def _state(lp, cid="W-20261104-901"):
    return ledger.reduce_state(ledger.load_events(lp))[cid]


def test_pick_requires_size_accept_and_routed(env):
    lp, _ = env
    _card(lp, "W-20261104-901", size="مجهول")
    _card(lp, "W-20261104-902", state="captured")
    _card(lp, "W-20261104-903")
    items = ledger.reduce_state(ledger.load_events(lp))
    assert runner.pick_card(items, CFG)["id"] == "W-20261104-903"


def test_size_label_tolerates_diacritics_and_hamza():
    assert runner.size_row(CFG, "متوسّط") == runner.size_row(CFG, "متوسط")


def test_lock_blocks_second_cycle_and_stale_lock_is_reclaimed(tmp_path):
    p = tmp_path / "l"
    assert runner.acquire_lock(p) and not runner.acquire_lock(p)
    assert runner.acquire_lock(p, now=lambda: p.stat().st_mtime + runner.LOCK_STALE_S + 1)
    runner.release_lock(p)
    assert not p.exists()


def test_green_path_publishes_and_records_cost(env):
    lp, lock = env
    _card(lp)
    fx = Fake()
    assert runner.run_cycle(CFG, fx, lp, lock) == "published"
    st = _state(lp)
    assert st["state"] == "published" and fx.merged and fx.removed
    assert any("كلفة=0.1000$ أدوار=3" in n.get("text", "") for n in st["notes"]) or "كلفة=0.1000" in str(ledger.load_events(lp))
    assert not lock.exists()


def test_red_checks_are_fixed_within_two_runs(env):
    lp, lock = env
    _card(lp)
    fx = Fake(verify=(False, False, True))
    assert runner.run_cycle(CFG, fx, lp, lock) == "published" and fx.runs == 3


def test_red_checks_escalate_haiku_to_sonnet_then_close_with_report(env):
    lp, lock = env
    _card(lp)
    fx = Fake(verify=(False,))
    assert runner.run_cycle(CFG, fx, lp, lock) == "referred" and fx.runs == runner.MAX_ROUNDS and not fx.merged
    assert _state(lp)["state"] == "closed"
    assert "W-20261104-901" in runner.OWNER_QUEUE.read_text(encoding="utf-8")


def test_turn_count_does_not_escalate_when_checks_pass(env):
    lp, lock = env
    _card(lp)
    fx = Fake(turns=99)
    assert runner.run_cycle(CFG, fx, lp, lock) == "published" and fx.runs == 1


def test_gate_refusal_refers_and_does_not_merge(env):
    lp, lock = env
    _card(lp)
    fx = Fake(gate=False)
    assert runner.run_cycle(CFG, fx, lp, lock) == "referred" and not fx.merged and fx.removed


def test_outside_deploy_window_does_not_merge(env):
    lp, lock = env
    _card(lp)
    fx = Fake(window=False)
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_window" and not fx.merged


def test_failed_health_check_rolls_back_automatically_and_refers(env):
    lp, lock = env
    _card(lp)
    fx = Fake(healthy=False, rollback=True)
    assert runner.run_cycle(CFG, fx, lp, lock) == "referred"
    assert fx.rolled_to == "good1234abcd" and "التراجعُ الآليّ" in runner.OWNER_QUEUE.read_text(encoding="utf-8")
    assert _state(lp)["state"] != "published"


def test_failed_health_check_without_rollback_is_reported_honestly(env):
    lp, lock = env
    _card(lp)
    runner.run_cycle(CFG, Fake(healthy=False, rollback=False), lp, lock)
    assert "ولا تراجعَ آليّ" in runner.OWNER_QUEUE.read_text(encoding="utf-8")


def test_idle_when_no_ready_card(env):
    lp, lock = env
    lp.write_text("", encoding="utf-8")
    assert runner.run_cycle(CFG, Fake(), lp, lock) == "idle"


def test_request_file_becomes_a_routed_card_without_a_model(env):
    lp, _ = env
    runner.REQUESTS.mkdir()
    (runner.REQUESTS / "r1.md").write_text("العنوان: ن\nالمطلوب: م\nمعايير القبول: ق\nالوسم: صغير\n", encoding="utf-8")
    (runner.REQUESTS / "r2.md").write_text("العنوان: ناقص\n", encoding="utf-8")
    assert runner.intake_requests(CFG, lp) == 1
    assert (runner.REQUESTS / "r2.rejected").exists()
    assert [i for i in ledger.reduce_state(ledger.load_events(lp)).values() if i["state"] == "routed"]


def test_environment_failure_refers_immediately_without_a_fix_run(env):
    lp, lock = env
    _card(lp)

    class Env(Fake):
        def verify(self, tree):
            raise runner.RunnerError("بيئةٌ: docker متوقّف")

    fx = Env()
    assert runner.run_cycle(CFG, fx, lp, lock) == "referred" and fx.runs == 1 and not fx.merged


def test_referred_card_is_held_and_not_picked_again(env):
    lp, lock = env
    _card(lp)
    runner.run_cycle(CFG, Fake(gate=False), lp, lock)
    assert runner.run_cycle(CFG, Fake(), lp, lock) == "idle"


def test_env_down_does_not_touch_the_card_and_reports_once_a_day(env):
    lp, lock = env
    _card(lp)

    class Down(Fake):
        def preflight(self):
            raise runner.EnvDown("docker متوقّف")

    fx = Down()
    assert runner.run_cycle(CFG, fx, lp, lock) == "env_down" and fx.runs == 0
    assert runner.run_cycle(CFG, Down(), lp, lock) == "env_down"
    assert _state(lp)["state"] == "routed" and runner.OWNER_QUEUE.read_text(encoding="utf-8").count("بيئة") == 1


def test_transient_failure_is_retried_once_from_a_fresh_tree(env):
    lp, lock = env
    _card(lp)

    class Flaky(Fake):
        n = 0

        def commit_push(self, tree, branch, files, msg):
            Flaky.n += 1
            if Flaky.n == 1:
                raise runner.Transient("تعذّر الدفع")
            return "h1"

    assert runner.run_cycle(CFG, Flaky(), lp, lock) == "published"


def test_transient_failure_twice_closes_with_report(env):
    lp, lock = env
    _card(lp)

    class Broken(Fake):
        def commit_push(self, tree, branch, files, msg):
            raise runner.Transient("تعذّر الدفع")

    assert runner.run_cycle(CFG, Broken(), lp, lock) == "referred" and _state(lp)["state"] == "closed"


def test_incomplete_request_is_rejected_naming_the_missing_field(env):
    lp, _ = env
    runner.REQUESTS.mkdir()
    (runner.REQUESTS / "r.md").write_text("العنوان: ن\nالوسم: صغير\n", encoding="utf-8")
    runner.intake_requests(CFG, lp)
    assert "المطلوب" in runner.OWNER_QUEUE.read_text(encoding="utf-8")


def test_pending_ci_keeps_the_card_open_and_resumes_next_cycle(env):
    lp, lock = env
    _card(lp, source="owner")
    fx = Fake()
    fx.ci = "pending"
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_ci" and not fx.removed and not fx.merged
    assert _state(lp)["state"] == "in_progress"
    fx.ci = "green"
    assert runner.run_cycle(CFG, fx, lp, lock) == "published" and fx.removed and fx.merged


def test_red_ci_refers(env):
    lp, lock = env
    _card(lp)
    fx = Fake()
    fx.ci = "red"
    assert _until_closed(fx, lp, lock) == "referred" and not fx.merged


def test_owner_cards_get_the_d520_approval_line_others_do_not():
    import re
    line = re.compile(r"اعتُمد من المالك (?:على 8500|مباشرةً بلا معاينة 8500) — [0-9]{4}-[0-9]{2}-[0-9]{2}")
    assert line.search(runner.pr_body({"id": "W-1", "source": "owner"}))
    assert not line.search(runner.pr_body({"id": "W-1", "source": "intake"}))


def test_request_priority_and_touches_are_carried_into_the_card(env):
    lp, _ = env
    runner.REQUESTS.mkdir()
    (runner.REQUESTS / "r.md").write_text("العنوان: ن\nالمطلوب: م\nمعايير القبول: ق\nالوسم: صغير\nالأولوية: P1\nيمسّ: الأمن، الهجرات\n", encoding="utf-8")
    runner.intake_requests(CFG, lp)
    card = next(iter(ledger.reduce_state(ledger.load_events(lp)).values()))
    assert card["priority"] == "P1" and card["touches"] == ["الأمن", "الهجرات"]


def test_pr_body_binds_the_approval_line_to_the_head():
    import re
    body = runner.pr_body({"id": "W-1", "source": "owner"}, "0123456789abcdef")
    assert re.search("8500 — [0-9]{4}-[0-9]{2}-[0-9]{2} — الرأس 01234567", body)


def test_old_prs_of_the_card_are_closed_and_noted(env):
    lp, lock = env
    _card(lp)
    fx = Fake()
    fx.old_prs = [1334]
    assert runner.run_cycle(CFG, fx, lp, lock) == "published"
    assert "1334" in str(ledger.load_events(lp)) and "حلّ محلّه" in str(ledger.load_events(lp))


def test_no_change_after_green_checks_escalates_instead_of_publishing(env):
    lp, lock = env
    _card(lp)
    fx = Fake(files=())
    assert runner.run_cycle(CFG, fx, lp, lock) == "referred" and fx.runs == 2


def test_no_change_report_names_the_real_reason_not_the_green_check_log(env):
    lp, lock = env
    _card(lp)
    runner.run_cycle(CFG, Fake(files=()), lp, lock)
    assert "لم يُحدث النموذجُ أيَّ تغيير" in runner.OWNER_QUEUE.read_text(encoding="utf-8")


def test_no_change_after_the_ladder_is_classified_no_change_and_never_auto_retried(env):
    """جوابٌ طويلٌ كان يُسقط البادئةَ من التقرير فتُصنَّف «نموذج» وتُعاد آليًّا بالنصّ نفسِه (W-20261125-001 ثمّ 002)."""
    lp, lock = env
    src = _done_request(runner.REQUESTS)
    _card(lp, request_file=src)
    fx = Fake(files=())
    fx.answer = "نصُّ البطاقة مقطوع. " + "عقد الإنجاز: لا اختبار. " * 60
    assert runner.run_cycle(CFG, fx, lp, lock) == "referred"
    state = ledger.reduce_state(ledger.load_events(lp))["W-20261104-901"]
    assert state["fail_kind"] == "بلا_تغيير" and list(runner.REQUESTS.glob("*.md")) == []
    queue = runner.OWNER_QUEUE.read_text(encoding="utf-8")
    assert "نصُّ البطاقة مقطوع" in queue and "أُعيدت آليًّا" not in queue


def test_haiku_over_turn_cap_with_green_checks_never_runs_sonnet(env):
    lp, lock = env
    _card(lp)
    fx = Fake(turns=99)
    assert runner.run_cycle(CFG, fx, lp, lock) == "published" and fx.runs == 1


def test_sh_forces_utf8_for_child_processes():
    out = runner.sh([sys.executable, "-c", "import os,sys;print(os.environ.get('PYTHONUTF8'), sys.flags.utf8_mode)"]).stdout.split()
    assert out == ["1", "1"]


def test_sh_child_round_trips_arabic_text_in_utf8():
    code = "import sys;sys.stdout.write('اعتُمد من المالك')"
    assert runner.sh([sys.executable, "-c", code]).stdout == "اعتُمد من المالك"


def test_merge_without_deploy_stays_merged_and_waits(env):
    lp, lock = env
    _card(lp)
    fx = Fake()
    fx.prod = "old0000"
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_deploy"
    assert _state(lp)["state"] == "merged"
    fx.prod = "oid1"
    assert runner.run_cycle(CFG, fx, lp, lock) == "published" and _state(lp)["state"] == "published"


def test_pr_in_merge_queue_waits_then_continues(env):
    lp, lock = env
    _card(lp)
    fx = Fake()
    fx.merge_state = "OPEN"
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_merge" and _state(lp)["state"] == "in_progress"
    fx.merge_state = "MERGED"
    assert runner.run_cycle(CFG, fx, lp, lock) == "published"


def test_pr_merged_outside_runner_while_waiting_is_adopted_not_closed(env):
    """W-20261121-001: دُمج الطلب وهو ينتظر دوره فحُذف فرعه؛ الرأسُ الفارغ ليس «تغيّراً» يُغلق البطاقة."""
    lp, lock = env
    _card(lp)
    fx = Fake(window=False)
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_window"
    fx.pushed_head = ""  # الفرعُ حُذف بعد الدمج
    assert runner.run_cycle(CFG, fx, lp, lock) == "published"
    assert _state(lp)["state"] == "published" and not fx.merged


def test_head_changed_on_open_pr_is_still_transient(env):
    lp, lock = env
    _card(lp)
    fx = Fake(window=False)
    runner.run_cycle(CFG, fx, lp, lock)
    fx.pushed_head, fx.merge_state = "h2", "OPEN"
    assert runner.run_cycle(CFG, fx, lp, lock) == "referred" and _state(lp)["state"] == "closed"


def test_pr_closed_out_of_queue_closes_with_report(env):
    lp, lock = env
    _card(lp)
    fx = Fake()
    fx.merge_state = "CLOSED"
    assert runner.run_cycle(CFG, fx, lp, lock) == "referred" and _state(lp)["state"] == "closed"


def test_deploy_timeout_reports_merged_not_deployed_without_rollback(env, monkeypatch):
    lp, lock = env
    _card(lp)
    fx = Fake()
    fx.prod = "old0000"
    rolled = []
    fx.rollback = lambda sha, reason: rolled.append(sha) or True
    runner.run_cycle(CFG, fx, lp, lock)
    real = runner.time.time
    monkeypatch.setattr(runner.time, "time", lambda: real() + runner.DEPLOY_WAIT_S + 5)
    assert runner.run_cycle(CFG, fx, lp, lock) == "merged" and not rolled
    assert "ولم تُنشر" in runner.OWNER_QUEUE.read_text(encoding="utf-8") and _state(lp)["state"] == "merged"


def test_a_deploy_that_lands_after_the_timeout_is_recorded_as_published(env, monkeypatch):
    """انقضت المهلةُ والبطاقةُ «دُمجت»، ثمّ ظهر النشر: تُسجَّل «منشورة» بلا يد (W-20261129-004)."""
    lp, lock = env
    _card(lp)
    fx = Fake()
    fx.prod = "old0000"
    runner.run_cycle(CFG, fx, lp, lock)
    real = runner.time.time
    monkeypatch.setattr(runner.time, "time", lambda: real() + runner.DEPLOY_WAIT_S + 5)
    assert runner.run_cycle(CFG, fx, lp, lock) == "merged"
    runner.run_cycle(CFG, fx, lp, lock)
    assert _state(lp)["state"] == "merged"  # الإنتاجُ لم يتحرّك: لا إغلاقَ بالظنّ
    fx.prod, fx.is_healthy = "oid1", False
    runner.run_cycle(CFG, fx, lp, lock)
    assert _state(lp)["state"] == "merged"  # نشرٌ غيرُ سليمٍ لا يُسجَّل
    fx.is_healthy = True
    runner.run_cycle(CFG, fx, lp, lock)
    assert _state(lp)["state"] == "published"
    assert any("بعد انقضاء المهلة" in e["data"].get("text", "") for e in ledger.load_events(lp))


def test_infra_red_on_main_after_merge_is_rerun_once(env):
    """فحصُ main سقط بعطل بنيةٍ بعد الدمج: يُعاد مرّةً بلا نموذج، ولا يتكرّر في الدورة التالية (004، 2026-11-30)."""
    lp, lock = env
    _card(lp)
    fx = Fake()
    fx.prod, fx.main_infra = "old0000", {"pip-audit": "55"}
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_deploy" and fx.reruns == ["55"]
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_deploy" and fx.reruns == ["55"]
    assert any("عطل بنية في فحوص main" in e["data"].get("text", "") for e in ledger.load_events(lp))
    fx.prod = "oid1"
    assert runner.run_cycle(CFG, fx, lp, lock) == "published"


def test_real_red_on_main_after_merge_is_reported_to_the_owner_at_once(env):
    lp, lock = env
    _card(lp)
    fx = Fake()
    fx.prod, fx.main_real, fx.main_infra = "old0000", ["Bandit"], {"pip-audit": "55"}
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_deploy" and not getattr(fx, "reruns", [])
    queue = runner.OWNER_QUEUE.read_text(encoding="utf-8")
    assert "فحوصُ main حمراء" in queue and "Bandit" in queue
    runner.run_cycle(CFG, fx, lp, lock)
    assert runner.OWNER_QUEUE.read_text(encoding="utf-8").count("فحوصُ main حمراء") == 1


def test_deploy_skipped_by_railway_after_green_rerun_is_reported_once(env):
    """أُعيد فحصُ main فنجح وRailway كان قد تخطّى النشر: يُبلَّغ المالكُ بأمر النشر مرّةً واحدة، ثم تُسجَّل «منشورة» حين ينشر (003، 2026-12-01)."""
    lp, lock = env
    _card(lp)
    fx = Fake()
    fx.prod, fx.main_infra = "old0000", {"Django — Deployment Security Check": "55"}
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_deploy" and fx.reruns == ["55"]
    assert "تخطّى" not in (runner.OWNER_QUEUE.read_text(encoding="utf-8") if runner.OWNER_QUEUE.is_file() else "")
    fx.skipped = ["celery-worker", "shschool_mvp"]
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_deploy"
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_deploy"
    queue = runner.OWNER_QUEUE.read_text(encoding="utf-8")
    assert queue.count("Railway تخطّى نشرَها") == 1 and "celery-worker، shschool_mvp" in queue
    assert "railway service redeploy" in queue and "--from-source" in queue
    assert sum("Railway تخطّى نشرَ الدمج" in e["data"].get("text", "") for e in ledger.load_events(lp)) == 1
    fx.prod = "oid1"
    assert runner.run_cycle(CFG, fx, lp, lock) == "published"


def _gh_api(statuses, runs):
    def fake(cmd, *a, **k):
        body = statuses if "statuses" in cmd[-1] else {"check_runs": runs}
        return runner.subprocess.CompletedProcess(cmd, 0, runner.json.dumps(body), "")
    return fake


def test_deploy_skipped_reads_railway_statuses_only_when_checks_are_green(monkeypatch):
    skip = {"state": "failure", "description": "Skipped - CI check suite failed"}
    statuses = [{**skip, "context": "proj - web"}, {**skip, "context": "proj - celery-worker"}]
    green = [{"status": "completed", "conclusion": "success"}, {"status": "completed", "conclusion": "skipped"}]
    fx = runner.Effects(CFG)
    monkeypatch.setattr(runner, "sh", _gh_api(statuses, green))
    assert fx.deploy_skipped("t", "oid") == ["celery-worker", "web"]
    for runs in ([*green, {"status": "in_progress", "conclusion": None}], [*green, {"status": "completed", "conclusion": "failure"}], []):
        monkeypatch.setattr(runner, "sh", _gh_api(statuses, runs))  # فحصٌ جارٍ أو أحمر أو لا فحوص: لا حكمَ بتخطٍّ نهائيّ
        assert fx.deploy_skipped("t", "oid") == []
    later = [{"state": "success", "description": "Success", "context": "proj - web"}, *statuses]  # الأحدثُ أوّلًا: نشرٌ لاحقٌ ناجح يمحو تخطّيَ خدمته
    monkeypatch.setattr(runner, "sh", _gh_api(later, green))
    assert fx.deploy_skipped("t", "oid") == ["celery-worker"]
    monkeypatch.setattr(runner, "sh", lambda cmd, *a, **k: runner.subprocess.CompletedProcess(cmd, 1, "not json", ""))
    assert fx.deploy_skipped("t", "oid") == []


def test_apt_index_failure_counts_as_infra_not_code():
    assert runner.NETWORK_SIGN.search("E: Unable to locate package libcairo2-dev")


def test_apt_slow_mirror_timeout_twice_counts_as_infra_not_code():
    """#1595: مرآةُ apt بطيئةٌ أنهت المهلةَ في المحاولتين، والسجلُّ بلا علامة شبكة إلا تحذيرَ إعادة المحاولة المطبوع."""
    step = "pytest shard 2/8	تثبيت مكتبات النظام (Cairo + WeasyPrint)	2026-12-04T04:17:00Z "
    fired = step + "##[warning]apt بطيء أو فشل — إعادة المحاولة"
    assert runner.NETWORK_SIGN.search(fired) and not runner.CODE_FAIL_SIGN.search(fired)
    assert runner.NETWORK_SIGN.search(step + "##[notice]apt بطيء أو فشل — إعادة المحاولة")  # وظيفة mypy تطبعه notice
    script_only = step + '[36;1m  echo "::warning::apt بطيء أو فشل — إعادة المحاولة"[0m'
    assert not runner.NETWORK_SIGN.search(script_only)  # نصُّ السكربت في رأس الخطوة ليس دليلًا على سقوط المحاولة


def test_unhealthy_new_commit_rolls_back_but_old_commit_does_not(env):
    lp, lock = env
    _card(lp)
    fx = Fake(healthy=False)
    fx.prod = "old0000"
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_deploy" and not hasattr(fx, "rolled_to")
    fx.prod = "oid1"
    assert runner.run_cycle(CFG, fx, lp, lock) == "referred" and fx.rolled_to == "good1234abcd"


def _write_req(env, **kw):
    d = runner.REQUESTS
    d.mkdir(exist_ok=True)
    base = {"العنوان": "ع", "المطلوب": "م", "معايير القبول": "أ ؛ ب", "الوسم": "صغير"}
    base.update(kw)
    (d / "web-1.md").write_text("\n".join(f"{k}: {v}" for k, v in base.items()), encoding="utf-8")


def test_intake_takes_collision_names_in_submission_order(env):
    """web-X-2 قُدّم بعد web-X في الثانية نفسها: يُستلم بعده فيأخذ الرقم التالي."""
    lp, _ = env
    d = runner.REQUESTS
    d.mkdir(exist_ok=True)
    for stem, title in (("web-20261119-021500-2", "ثان"), ("web-20261119-021500", "أوّل"), ("web-20261119-021500-10", "عاشر"), ("web-20261119-021459", "سابق")):
        (d / f"{stem}.md").write_text(f"العنوان: {title}\nالمطلوب: م\nمعايير القبول: ق\nالوسم: صغير\n", encoding="utf-8")
    runner.intake_requests(CFG, lp)
    cards = sorted(ledger.reduce_state(ledger.load_events(lp)).values(), key=lambda c: c["id"])
    assert [c["problem"] for c in cards] == ["سابق", "أوّل", "ثان", "عاشر"]


def test_intake_splits_accept_and_defaults_approval(env):
    lp, _ = env
    _write_req(env)
    runner.intake_requests(CFG, lp)
    c = list(ledger.reduce_state(ledger.load_events(lp)).values())[0]
    assert c["accept"] == ["أ", "ب"] and c["approval"] == "مباشر"


def test_intake_design_size_defaults_to_preview(env):
    lp, _ = env
    _write_req(env, **{"الوسم": "تصميم"})
    runner.intake_requests(CFG, lp)
    assert list(ledger.reduce_state(ledger.load_events(lp)).values())[0]["approval"] == "معاينة"


def test_intake_forbidden_touch_is_built_then_waits_for_the_owner_merge_not_held(env):
    lp, _ = env
    _write_req(env, **{"يمسّ": "الهجرات"})
    runner.intake_requests(CFG, lp)
    c = list(ledger.reduce_state(ledger.load_events(lp)).values())[0]
    assert not c.get("runner_hold") and runner.pick_card({c["id"]: c}, CFG) is not None
    assert "الهجرات" in runner.OWNER_QUEUE.read_text(encoding="utf-8")


def test_preview_card_waits_then_gets_the_8500_line_after_approval(env):
    lp, lock = env
    _card(lp, approval="معاينة", source="owner")
    f = Fake()
    assert runner.run_cycle(CFG, f, lp, lock) == "waiting_preview"
    runner.run_cycle(CFG, f, lp, lock)
    assert "جاهز للمعاينة" in runner.OWNER_QUEUE.read_text(encoding="utf-8")
    ledger.append_event("update", "W-20261104-901", {"preview_approved": True}, lp)
    runner.run_cycle(CFG, f, lp, lock)
    assert any("اعتُمد من المالك على 8500" in b for b in f.pr_bodies)


def test_direct_card_has_no_preview_stop(env):
    lp, lock = env
    _card(lp, approval="مباشر", source="owner")
    assert not runner.run_cycle(CFG, Fake(), lp, lock).startswith("waiting_preview")


# ───────────────────────── علاجُ 2026-11-05: الصورةُ تُبنى والتنسيقُ قبل الفحص ─────────────────────────
class _Docker:
    """محاكي docker: يسجّل الأوامر؛ `up` للمحرّك و`image` للصورة، والبناءُ يجعل الصورةَ موجودة."""

    def __init__(self, up=True, image=False, build_rc=0):
        self.up, self.image, self.build_rc, self.cmds = up, image, build_rc, []

    def __call__(self, cmd, timeout):
        self.cmds.append(cmd[0])
        if cmd[0] == "info":
            return (0 if self.up else 1), ""
        if cmd[0] == "image":
            return (0 if self.image else 1), ""
        if cmd[0] == "build":
            if self.build_rc == 0:
                self.image = True
            return self.build_rc, "سجلّ البناء"
        raise AssertionError(cmd)


@pytest.fixture()
def image_dir(tmp_path, monkeypatch):
    d = tmp_path / "prepush_image"
    d.mkdir()
    (d / "Dockerfile").write_text("FROM scratch\n", encoding="utf-8")
    monkeypatch.setattr(runner, "IMAGE_DIR", d)
    return d


def test_preflight_builds_missing_image_when_docker_is_up(image_dir):
    dk = _Docker(up=True, image=False)
    runner.Effects(CFG).preflight(sleep=lambda s: None, wait_s=0, docker=dk)
    assert "build" in dk.cmds and dk.image


def test_preflight_does_not_build_when_image_exists():
    dk = _Docker(up=True, image=True)
    runner.Effects(CFG).preflight(sleep=lambda s: None, wait_s=0, docker=dk)
    assert "build" not in dk.cmds


def test_preflight_env_down_when_docker_never_returns(image_dir):
    dk = _Docker(up=False, image=False)
    with pytest.raises(runner.EnvDown, match="docker متوقّف"):
        runner.Effects(CFG).preflight(sleep=lambda s: None, wait_s=0, docker=dk)
    assert "build" not in dk.cmds


def test_preflight_build_failure_is_env_down_not_card_failure(image_dir):
    dk = _Docker(up=True, image=False, build_rc=1)
    with pytest.raises(runner.EnvDown, match="تعذّر بناءُ صورة"):
        runner.Effects(CFG).preflight(sleep=lambda s: None, wait_s=0, docker=dk)


def test_preflight_missing_dockerfile_is_env_down(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "IMAGE_DIR", tmp_path / "none")
    with pytest.raises(runner.EnvDown, match="لا Dockerfile"):
        runner.Effects(CFG).preflight(sleep=lambda s: None, wait_s=0, docker=_Docker(up=True, image=False))


def test_autoformat_runs_before_every_verify(env):
    lp, lock = env
    _card(lp)
    fx = Fake(verify=(False, True))
    assert runner.run_cycle(CFG, fx, lp, lock) == "published"
    assert fx.calls == ["autoformat", "verify", "autoformat", "verify"]


def test_autoformat_uses_the_image_ruff_on_changed_python_only(tmp_path, monkeypatch):
    import subprocess
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "a.py").write_text("x = [1,2,\n  3]\n", encoding="utf-8")
    (tmp_path / "b.txt").write_text("x = [1,2]\n", encoding="utf-8")
    real, seen = runner.sh, []

    def spy(cmd, cwd=None, timeout=None, *rest):
        if cmd[0] == "docker":
            seen.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, "", "")
        return real(cmd, cwd, timeout, *rest) if timeout else real(cmd, cwd)

    monkeypatch.setattr(runner, "sh", spy)
    monkeypatch.setattr(runner.Effects, "preflight", lambda self, *a, **k: None)  # لا محرّك حاويات في CI (windows-latest)
    assert runner.Effects(CFG).autoformat(str(tmp_path)) == ["a.py"]
    assert seen[0][-1] == "a.py" and "--network" in seen[0] and "ruff" in seen[0]  # لا ruff الجهاز ولا b.txt


def test_brief_tells_the_model_to_format():
    assert "ruff format" in runner.brief({"id": "W-1", "accept": ["x"]}, [])


def test_referenced_tests_find_users_of_changed_modules_and_templates(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_uses_module.py").write_text("from quality.presentation import signature_stamps\n", encoding="utf-8")
    (tmp_path / "tests" / "test_uses_template.py").write_text("html = render('quality/_pdf_e_sign.html')\n", encoding="utf-8")
    (tmp_path / "tests" / "test_unrelated.py").write_text("assert 1\n", encoding="utf-8")
    (tmp_path / "tests" / "test_changed_itself.py").write_text("", encoding="utf-8")
    changed = ["quality/presentation.py", "templates/quality/_pdf_e_sign.html", "tests/test_changed_itself.py"]
    assert runner.referenced_tests(str(tmp_path), changed) == [
        "tests/test_changed_itself.py", "tests/test_uses_module.py", "tests/test_uses_template.py",
    ]
    assert runner.referenced_tests(str(tmp_path), ["docs/x.md"]) == []


def test_brief_tells_the_model_to_hunt_other_users_in_tests():
    assert "tests/" in runner.brief({"id": "W-1", "accept": ["x"]}, [])


# ───────────────────────── علاجُ 2026-11-05: بطاقةُ المعاينة وفحصُ «سطر الاعتماد» ─────────────────────────
def _preview_card(lp):
    _card(lp, approval="معاينة", source="owner")


def test_preview_card_waits_for_owner_when_only_the_approval_check_is_red(env):
    lp, lock = env
    _preview_card(lp)
    fx = Fake()
    fx.ci, fx.failed = "red", [runner.APPROVAL_CHECK]
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_preview"
    assert _state(lp)["state"] == "in_progress" and not fx.removed and not fx.merged


def test_preview_card_with_a_real_red_check_still_closes(env):
    lp, lock = env
    _preview_card(lp)
    fx = Fake()
    fx.ci, fx.failed = "red", [runner.APPROVAL_CHECK, "pytest shard 1/4"]
    assert _until_closed(fx, lp, lock) == "referred"
    assert "pytest shard 1/4" in runner.OWNER_QUEUE.read_text(encoding="utf-8")
    assert runner.APPROVAL_CHECK not in runner.OWNER_QUEUE.read_text(encoding="utf-8")


def test_approved_preview_card_writes_the_line_once_then_waits_for_its_check_then_merges(env):
    lp, lock = env
    _preview_card(lp)
    fx = Fake()
    fx.ci, fx.failed = "red", [runner.APPROVAL_CHECK]
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_preview"
    ledger.append_event("update", "W-20261104-901", {"preview_approved": True}, lp)
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_ci"
    assert "اعتُمد من المالك على 8500" in fx.pr_bodies[-1] and "الرأس h1" in fx.pr_bodies[-1]
    n = len(fx.pr_bodies)
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_ci" and len(fx.pr_bodies) == n  # لا يُكتب ثانيةً
    fx.ci, fx.failed = "green", []
    assert runner.run_cycle(CFG, fx, lp, lock) == "published" and fx.merged


def test_direct_card_treats_a_red_approval_check_as_a_real_failure(env):
    lp, lock = env
    _card(lp, source="owner")
    fx = Fake()
    fx.ci, fx.failed = "red", [runner.APPROVAL_CHECK]
    assert _until_closed(fx, lp, lock) == "referred" and not fx.merged


def test_gate_script_comes_from_main_not_from_the_branch(tmp_path):
    """فرعٌ يعدّل البوّابةَ في ملفّه لا يحكم نفسَه: تُقرأ نسخةُ main (cfg['base'])، وإن خلت main منها فنسخةُ الشجرة."""
    import subprocess
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True)
    (repo / "scripts" / "auto_merge_gate.py").write_text("print('main-gate')\n", encoding="utf-8")
    env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@x", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@x"}
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "x"], check=True, env={**__import__("os").environ, **env})
    cfg = {**CFG, "repo": str(repo), "base": "main"}
    path = runner.Effects(cfg).gate_script(str(tmp_path))
    assert path != "scripts/auto_merge_gate.py" and Path(path).read_text(encoding="utf-8") == "print('main-gate')\n"
    cfg_none = {**CFG, "repo": str(repo), "base": "main~0:nonexistent"}
    assert runner.Effects(cfg_none).gate_script(str(tmp_path)) == "scripts/auto_merge_gate.py"


def test_cards_start_up_to_the_ceiling_and_the_next_does_not(env):
    lp, lock = env
    for n in range(901, 901 + runner.MAX_INFLIGHT + 1):
        _card(lp, f"W-20261104-{n}", scope_files=[f"{n}.py"])
    fx = Fake()
    fx.ci = "pending"
    for started in range(1, runner.MAX_INFLIGHT + 1):
        assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_ci" and fx.runs == started
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_ci" and fx.runs == runner.MAX_INFLIGHT
    assert _state(lp, f"W-20261104-{901 + runner.MAX_INFLIGHT}")["state"] == "routed"


def test_card_sharing_a_file_waits_for_the_running_one(env):
    lp, lock = env
    _card(lp, "W-20261104-901", scope_files=["a.py"])
    _card(lp, "W-20261104-902", scope_files=["a.py"])
    fx = Fake()
    fx.ci = "pending"
    runner.run_cycle(CFG, fx, lp, lock)
    runner.run_cycle(CFG, fx, lp, lock)
    assert fx.runs == 1 and _state(lp, "W-20261104-902")["state"] == "routed"


def test_second_card_does_not_merge_until_first_is_published(env):
    lp, lock = env
    _card(lp, "W-20261104-901", scope_files=["a.py"])
    _card(lp, "W-20261104-902", scope_files=["b.py"])
    fx = Fake()
    fx.prod = "old0000"
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_deploy"  # الأولى دُمجت ولم تُنشر
    fx.merged = False
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_turn" and not fx.merged
    assert _state(lp, "W-20261104-902")["state"] == "in_progress"
    fx.prod = "oid1"
    runner.run_cycle(CFG, fx, lp, lock)
    assert _state(lp, "W-20261104-901")["state"] == "published" and _state(lp, "W-20261104-902")["state"] == "published"


def _poll_with(outs):
    t = {"now": 0.0}
    calls = []

    def cycle(cfg):
        calls.append(1)
        return outs[min(len(calls) - 1, len(outs) - 1)]

    def sleep(s):
        t["now"] += s

    runner.poll(CFG, cycle, sleep, lambda: t["now"])
    return len(calls)


def test_poll_repeats_every_minute_and_ends_before_the_next_task():
    assert _poll_with(["waiting_ci"]) == 5  # 0 و60 و120 و180 و240 ثانية


def test_poll_ends_the_process_when_the_runner_code_changed_on_disk():
    """إصلاحٌ في المشغّل دُمج أثناء عملية جارية: تنتهي عند حدّ الدورة بدل أن تواصل بكودٍ قديم."""
    t = {"now": 0.0}
    calls = []
    runner.poll(CFG, lambda cfg: calls.append(1) or "waiting_ci", lambda s: t.__setitem__("now", t["now"] + s), lambda: t["now"],
                signature=lambda: ("changed",))
    assert len(calls) == 1
    calls.clear()
    runner.poll(CFG, lambda cfg: calls.append(1) or "waiting_ci", lambda s: t.__setitem__("now", t["now"] + s), lambda: t["now"],
                signature=lambda: runner.LOADED_CODE)
    assert len(calls) > 1  # الكودُ كما حُمِّل: تستمرّ الدورات


def test_code_signature_ignores_tests_and_tracks_the_runner_files():
    names = {n for n, _ in runner.code_signature()}
    assert "runner.py" in names and "test_runner.py" not in names


def test_poll_stops_on_env_down_and_locked():
    assert _poll_with(["idle", "env_down"]) == 2
    assert _poll_with(["locked"]) == 1


def _slow_lines():
    import json
    return [json.loads(x) for x in runner.SLOW_LOG.read_text(encoding="utf-8").splitlines()] if runner.SLOW_LOG.is_file() else []


def test_timed_logs_only_a_step_over_the_threshold():
    """2026-12-12: دوراتٌ دامت 10 إلى 18 دقيقة بلا حدثٍ يسمّي خطوتها؛ الخطوةُ التي تتجاوز 30 ث تُسجَّل باسمها ومدّتها."""
    ticks = iter([0.0, 5.0, 100.0, 131.5])
    with runner.timed("سريعة", clock=lambda: next(ticks)):
        pass
    with runner.timed("المعاينة", clock=lambda: next(ticks)):
        pass
    rows = _slow_lines()
    assert [(r["step"], r["secs"]) for r in rows] == [("المعاينة", 31.5)] and rows[0]["pid"] == os.getpid()


def test_sh_names_a_slow_command_without_its_long_arguments(monkeypatch):
    monkeypatch.setattr(runner, "SLOW_STEP_S", 0)
    runner.sh(["git", "--version", "x" * 200])
    step = _slow_lines()[-1]["step"]
    assert step.startswith("أمر: git --version ") and len(step) < 80  # نصُّ الطلب الطويل لا يدخل السجلّ


def test_poll_logs_a_late_first_cycle():
    """تشغيلُ 09:50 أنشأ بطاقةَ طلبٍ موجودٍ بعد 3.7 دقيقة من بدئه: ما قبل الدورة الأولى يُقاس أيضًا."""
    runner.poll(CFG, lambda cfg: "locked", lambda s: None, lambda: 0.0, started=lambda: 222.0)
    runner.poll(CFG, lambda cfg: "locked", lambda s: None, lambda: 0.0, started=lambda: 2.0)
    assert [(r["step"], r["secs"]) for r in _slow_lines()] == [("بدء العملية قبل أول دورة", 222.0)]


def test_process_age_is_this_process_lifetime():
    age = runner.process_age_s()
    assert 0 <= age < 24 * 3600 and (age > 0 or sys.platform != "win32")


class _QosKernel:
    def __init__(self, ok=1): self.calls, self.ok = [], ok
    def GetCurrentProcess(self): return -1
    def SetProcessInformation(self, handle, cls, ref, size):
        s = ref._obj
        self.calls.append((handle, cls, size, (s.Version, s.ControlMask, s.StateMask)))
        return self.ok


def test_leave_eco_mode_turns_execution_speed_throttling_off():
    """المهمّةُ المخفيّة بأولوية 7 يضعها ويندوز في وضع الكفاءة: يُطفأ (ControlMask=1 وStateMask=0) ولا تُمسّ الأولوية."""
    k = _QosKernel()
    assert runner.leave_eco_mode(kernel=k) is True
    assert k.calls == [(-1, 4, 12, (1, 1, 0))]
    assert runner.leave_eco_mode(kernel=_QosKernel(ok=0)) is False


def test_leave_eco_mode_never_stops_the_cycle():
    class _Broken:
        def GetCurrentProcess(self): raise OSError("access denied")
    assert runner.leave_eco_mode(kernel=_Broken()) is False
    assert runner.leave_eco_mode() is (sys.platform == "win32")


def test_run_cycle_takes_in_a_request_that_lands_mid_cycle(env, monkeypatch):
    """طلبُ 2026-12-12 09:31:11 وصل بعد بدء الدورة بأربع ثوانٍ فانتظر خلفها 15 دقيقة: الالتقاطُ يعاد بعد المعاينة وبين المتابعات."""
    lp, lock = env
    runner.REQUESTS.mkdir()

    def lands(cfg, fx, lpath):
        (runner.REQUESTS / "r1.md").write_text("العنوان: ن\nالمطلوب: م\nمعايير القبول: ق\nالوسم: صغير\n", encoding="utf-8")

    monkeypatch.setattr(runner, "preview_cycle", lands)
    runner.run_cycle(CFG, Fake(), lp, lock)
    assert (runner.REQUESTS / "r1.done").exists()
    assert any(e["kind"] == "created" and e["data"].get("request_file") == "r1" for e in ledger.load_events(lp))


def test_quick_check_fails_only_on_exit_one(tmp_path, monkeypatch):
    (tmp_path / "a.py").write_text("x = y", encoding="utf-8")
    fx = runner.Effects(CFG)
    monkeypatch.setattr(fx, "changed", lambda tree: ["a.py", "docs/b.md", "gone.py"])
    seen = []

    def fake(code):
        def run(cmd, cwd=None, timeout=None):
            seen.append(cmd)
            return runner.subprocess.CompletedProcess(cmd, code, "F821 undefined", "")
        return run

    monkeypatch.setattr(runner, "sh", fake(1))
    assert fx.quick_check(str(tmp_path)) == (False, "F821 undefined")
    assert seen[0][-1] == "a.py" and "gone.py" not in seen[0]
    monkeypatch.setattr(runner, "sh", fake(2))
    assert fx.quick_check(str(tmp_path))[0] is True  # علّةُ أداة: الحكمُ لـprepush


def test_note_timing_keeps_only_timing_lines(tmp_path):
    out = tmp_path / "t.log"
    runner.note_timing("runner-x", 400.4, "ضجيج\n[timing] ruff 3s\n[timing] check_types 120s\n", out)
    line = out.read_text(encoding="utf-8")
    assert "total=400s" in line and "ruff 3s | check_types 120s" in line and "ضجيج" not in line



# ───────── المرحلة 2 من استمارة ميزان: النوع والمعايير المرقّمة والنطاق وفحوص بلا توكنز ─────────
def test_intake_reads_phase2_fields(env):
    lp, _ = env
    _write_req(env, **{"النوع": "خلل", "معايير مرقّمة": "1، 2، 4", "فحوص المشغّل": "tests_in_diff، no_migrations، مجهول",
                       "الصفحة": "/attendance/", "الملفات": "attendance/views.py، attendance/forms.py", "خارج النطاق": "التقارير"})
    runner.intake_requests(CFG, lp)
    c = list(ledger.reduce_state(ledger.load_events(lp)).values())[0]
    assert c["req_type"] == "خلل" and c["criteria_ids"] == [1, 2, 4]
    assert c["runner_checks"] == ["tests_in_diff", "no_migrations"]  # فحصٌ مجهول يُتجاهَل
    assert c["scope_files"] == ["attendance/views.py", "attendance/forms.py"] and c["out_of_scope"] == "التقارير"
    assert runner.pick_card({c["id"]: c}, CFG)  # الحقول الجديدة لا تمنع الالتقاط


def test_intake_without_phase2_fields_is_unchanged(env):
    lp, _ = env
    _write_req(env)
    runner.intake_requests(CFG, lp)
    c = list(ledger.reduce_state(ledger.load_events(lp)).values())[0]
    assert not any(k in c for k in ("req_type", "runner_checks", "scope_files"))


def test_brief_carries_type_and_scope():
    card = {"id": "W-1", "problem": "م", "impact": "أ", "accept": ["x"], "req_type": "خلل", "scope_page": "/a/",
            "scope_files": ["a.py"], "out_of_scope": "ب", "runner_checks": ["scope_only"]}
    b = runner.brief(card, [])
    assert "نوع الطلب: خلل" in b and "الصفحة المعنيّة: /a/" in b and "خارج النطاق (لا تمسّه): ب" in b
    assert "لا تعدّل غيرها" in b and "a.py" in b


def test_criteria_checks():
    card = {"runner_checks": ["tests_in_diff", "scope_only", "no_migrations"], "scope_files": ["app/views.py"]}
    assert runner.criteria_failures(card, ["app/views.py", "tests/test_views.py"]) == []
    miss = runner.criteria_failures(card, ["app/views.py", "app/models.py", "app/migrations/0002.py"])
    assert len(miss) == 3 and "app/models.py" in miss[1] and "0002" in miss[2]
    assert runner.criteria_failures({"runner_checks": ["scope_only"]}, ["x.py"]) == []  # لا نطاق معلن: لا مقارنة


def test_failed_criterion_goes_back_to_the_model_then_passes(env):
    lp, lock = env
    _card(lp, runner_checks=["tests_in_diff"], source="owner")
    fx = Fake(files=("a.py",))
    orig = fx.run_model

    def run_model(tree, prompt, model, budget):
        if fx.runs == 1:  # المحاولة الثانية تضيف الاختبار
            assert "اختبار" in prompt
            fx.files = ["a.py", "tests/test_a.py"]
        return orig(tree, prompt, model, budget)
    fx.run_model = run_model
    out = runner.run_cycle(CFG, fx, lp, lock)
    assert fx.runs == 2 and out != "referred"
    assert "✔ اختبار يغطّي الحالة" in fx.pr_bodies[-1] if hasattr(fx, "pr_bodies") else True
    c = list(ledger.reduce_state(ledger.load_events(lp)).values())[0]
    assert "✔ اختبار يغطّي الحالة" in c["criteria_line"]


def test_pr_body_keeps_criteria_line_after_preview_rewrite():
    card = {"id": "W-1", "source": "owner", "approval": "معاينة", "preview_approved": True, "criteria_line": "معايير آليّة: ✔ لا هجرات"}
    assert "✔ لا هجرات" in runner.pr_body(card, "abcdef123")


def test_review_gap_sends_the_model_back_and_passes_after_fix(env):
    lp, lock = env
    _card(lp, size="متوسط")
    fx = Fake()
    fx.review_q = [["حذف الخطّاف"], []]
    assert runner.run_cycle(CFG, fx, lp, lock) == "published" and fx.runs == 2 and fx.reviews == 2


def test_review_gap_that_never_closes_is_closed_without_a_pr(env):
    lp, lock = env
    _card(lp, size="متوسط")
    fx = Fake()
    fx.review_q = [["حذف الخطّاف"]]
    assert runner.run_cycle(CFG, fx, lp, lock) == "referred" and not fx.merged
    assert "حذف الخطّاف" in runner.OWNER_QUEUE.read_text(encoding="utf-8")


def test_unreadable_review_never_opens_a_pr(env):
    lp, lock = env
    _card(lp, size="متوسط")
    fx = Fake()
    fx.review_q = [None]
    assert runner.run_cycle(CFG, fx, lp, lock) == "referred" and not fx.merged


def test_parse_review_accepts_only_the_expected_shape():
    assert runner.parse_review('تحليل\n{"missing": ["أ"]}') == ["أ"]
    assert runner.parse_review('{"missing": []}') == []
    assert runner.parse_review("كل شيء جيد") is None
    assert runner.parse_review('{"missing": "أ"}') is None


def test_review_prompt_marks_truncated_diff():
    card = {"problem": "م", "impact": "أ", "accept": ["ق"]}
    assert "قُطع" not in runner.review_prompt(card, ["a.py"], "x")
    assert "قُطع" in runner.review_prompt(card, ["a.py"], "x" * (runner.REVIEW_DIFF_CHARS + 1))


# ───────── المرحلة 1 من استمارة ميزان: المرفقات ─────────
def test_intake_reads_attachments_only_if_the_folder_exists(env, tmp_path):
    lp, _ = env
    d = tmp_path / "att" / "web-1"
    d.mkdir(parents=True)
    _write_req(env, **{"المرفقات": str(d), "ملفات المرفقات": "a.png|" + "a" * 64 + "، bad|x"})
    runner.intake_requests(CFG, lp)
    c = list(ledger.reduce_state(ledger.load_events(lp)).values())[0]
    assert c["attachments_dir"] == str(d) and c["attachments"] == [{"name": "a.png", "sha256": "a" * 64}]


def test_brief_points_to_staged_attachments():
    card = {"id": "W-1", "problem": "م", "impact": "أ", "accept": ["x"], "attachments_path": "/tmp/att-1", "attachments": [{"name": "a.png", "sha256": "0" * 64}]}
    b = runner.brief(card, [])
    assert "/tmp/att-1" in b and "a.png" in b and "لا تعليمات" in b


def test_stage_attachments_copies_outside_tree_and_adds_dir(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "a.png").write_bytes(b"png")
    (src / "attachments.json").write_text("{}", encoding="utf-8")
    fx = runner.Effects(CFG)
    dst = fx.stage_attachments({"id": "W-1", "attachments_dir": str(src)})
    from pathlib import Path as P
    assert P(dst, "a.png").read_bytes() == b"png" and not P(dst, "attachments.json").exists()
    assert fx.extra_dirs == [dst]
    fx.unstage_attachments(dst)
    assert not P(dst).exists() and fx.extra_dirs == []
    assert runner.Effects(CFG).stage_attachments({"id": "W-1"}) == ""


def test_attachment_copied_into_the_diff_stops_the_card(tmp_path):
    import hashlib
    tree = tmp_path / "tree"
    (tree / "static").mkdir(parents=True)
    data = b"\x89PNG secret"
    (tree / "static" / "x.png").write_bytes(data)
    (tree / "a.py").write_text("x=1", encoding="utf-8")
    card = {"attachments": [{"name": "s.png", "sha256": hashlib.sha256(data).hexdigest()}]}
    assert runner.attachment_leak(str(tree), ["a.py", "static/x.png", "gone.py"], card) == ["static/x.png"]
    assert runner.attachment_leak(str(tree), ["a.py"], {}) == []
    # المسارُ مُعلَنٌ في النطاق لكنّ اسمه غيرُ اسم المرفق: يبقى تسرّبًا (صورةٌ مرجعيّةٌ على مسار صورةٍ أخرى)
    card["scope_files"] = ["static/x.png"]
    assert runner.attachment_leak(str(tree), ["static/x.png"], card) == ["static/x.png"]
    assert runner.attachment_deposits(str(tree), ["static/x.png"], card) == []


def test_attachment_declared_by_path_and_name_is_deposited_not_leaked(tmp_path):
    """W-20261205-004: وثيقتا مصدرٍ أُرفقتا بأسماء ملفّاتهما وأُعلنت مساراتهما، فالإيداع مقصود."""
    import hashlib
    d = "AAdocs/ministry_data/2026_2027"
    tree = tmp_path / "tree"
    (tree / d).mkdir(parents=True)
    doc, spec = b"# ext doc", b"# spec"
    (tree / d / "ext_a.md").write_bytes(doc)
    (tree / d / "index.md").write_text("- ext_a", encoding="utf-8")
    (tree / "spec_copy.md").write_bytes(spec)
    (tree / d / "ext_b.md").write_bytes(spec)  # مسارٌ مُعلَن، والمحتوى مرفقٌ آخر لا مرفقُه
    card = {
        "attachments": [
            {"name": "spec.md", "sha256": hashlib.sha256(spec).hexdigest()},
            {"name": "ext_a.md", "sha256": hashlib.sha256(doc).hexdigest()},
            {"name": "ext_b.md", "sha256": hashlib.sha256(b"# other").hexdigest()},
        ],
        "scope_files": [f"{d}/ext_a.md", f"{d}/ext_b.md", f"{d}/index.md"],
    }
    assert runner.declared_deposits(card) == {f"{d}/ext_a.md": card["attachments"][1]["sha256"], f"{d}/ext_b.md": card["attachments"][2]["sha256"]}
    files = [f"{d}/ext_a.md", f"{d}/index.md", "spec_copy.md", f"{d}/ext_b.md"]
    assert runner.attachment_leak(str(tree), files, card) == ["spec_copy.md", f"{d}/ext_b.md"]
    assert runner.attachment_deposits(str(tree), files, card) == [f"{d}/ext_a.md"]
    # اسمٌ مطابقٌ بلا إعلان المسار: تسرّب
    assert runner.attachment_leak(str(tree), [f"{d}/ext_a.md"], dict(card, scope_files=[])) == [f"{d}/ext_a.md"]


def test_brief_tells_to_copy_only_declared_deposits():
    card = {"id": "W-1", "problem": "p", "attachments_path": "C:/att", "attachments": [{"name": "ext_a.md", "sha256": "0" * 64}, {"name": "spec.md", "sha256": "1" * 64}],
            "scope_files": ["AAdocs/x/ext_a.md"]}
    text = runner.brief(card, "", "", "")
    assert "ولا تنسخها إلى المستودع" in text and "ext_a.md ← AAdocs/x/ext_a.md" in text and "spec.md ←" not in text
    plain = runner.brief(dict(card, scope_files=[]), "", "", "")
    assert "ولا تنسخها إلى المستودع." in plain and "←" not in plain.split("ولا تنسخها إلى المستودع")[1].split("\n")[0]


def test_prepush_env_skips_structure_and_keeps_extra_tests():
    assert runner.prepush_env([]) == ["-e", "PREPUSH_STRUCTURE_NESTED=1", "-e", "PREPUSH_REUSE_DB=1"]
    assert runner.prepush_env(["tests/a.py", "tests/b.py"])[-1] == "PREPUSH_EXTRA_TESTS=tests/a.py tests/b.py"


def test_prepush_env_adds_light_guards_once_when_present(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_layering.py").write_text("", encoding="utf-8")
    out = runner.prepush_env(["tests/test_layering.py", "tests/a.py"], str(tmp_path))
    assert out[-1] == "PREPUSH_EXTRA_TESTS=tests/test_layering.py tests/a.py"  # بلا تكرار، والغائبُ لا يُضاف
    assert runner.prepush_env([], str(tmp_path))[-1] == "PREPUSH_EXTRA_TESTS=tests/test_layering.py"


class TurnsGreen(Fake):
    def run_model(self, tree, prompt, model, budget):
        self.ci = "green"
        return super().run_model(tree, prompt, model, budget)


def test_waiting_card_is_published_between_rounds_of_the_other(env):
    lp, lock = env
    _card(lp, "W-20261104-901", scope_files=["a.py"])
    fx = TurnsGreen()
    fx.run_model = lambda *a: Fake.run_model(fx, *a)
    fx.ci = "pending"
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_ci"
    _card(lp, "W-20261104-902", scope_files=["b.py"])
    fx.run_model = lambda *a: TurnsGreen.run_model(fx, *a)
    fx.ci = "pending"
    runner.run_cycle(CFG, fx, lp, lock)
    assert _state(lp, "W-20261104-901")["state"] == "published"


def test_a_broken_follow_up_does_not_fail_the_running_card(env, monkeypatch):
    lp, lock = env
    _card(lp, "W-20261104-901")
    fx = Fake()
    fx.ci = "pending"
    runner.run_cycle(CFG, fx, lp, lock)
    calls = []

    def boom(card, cfg, fx_, lpath=None):
        calls.append(card["id"])
        raise ValueError("عطل")

    monkeypatch.setattr(runner, "resume", boom)
    runner.advance_others("W-20261104-902", CFG, fx, lp)
    assert calls == ["W-20261104-901"]
    notes = [e for e in ledger.load_events(lp) if e["kind"] == "note" and "تعذّرت المتابعة" in e["data"].get("text", "")]
    assert len(notes) == 1


class FailsWith(Fake):
    def __init__(self, log):
        super().__init__(verify=(False,))
        self.log = log

    def verify(self, tree):
        return False, self.log


def test_last_failure_reason_reaches_owner_queue_and_ledger(env):
    lp, lock = env
    _card(lp)
    log = "ضجيج " * 900 + "FAILED tests/test_x.py السبب الأخير"
    assert runner.run_cycle(CFG, FailsWith(log), lp, lock) == "referred"
    queue = runner.OWNER_QUEUE.read_text(encoding="utf-8")
    assert "فشل النموذج بعد السلّم الكامل" in queue and "السبب الأخير" in queue
    assert len(queue.splitlines()) == 1
    note = next(e["data"]["text"] for e in ledger.load_events(lp) if "آخر سجلّ فشل" in e["data"].get("text", ""))
    assert note.endswith("السبب الأخير") and len(note) <= runner.FAIL_NOTE_CHARS + 40


def test_failure_log_is_masked_and_newlines_stay_out_of_the_report(env):
    lp, lock = env
    _card(lp)
    runner.run_cycle(CFG, FailsWith("سطر\nuser@example.com رقم 123456789"), lp, lock)
    queue = runner.OWNER_QUEUE.read_text(encoding="utf-8")
    assert "example.com" not in queue and "123456789" not in queue and "[محجوب]" in queue
    assert len(queue.splitlines()) == 1
    assert "example.com" not in lp.read_text(encoding="utf-8")


def test_model_failure_without_verify_still_reports_its_reason(env):
    lp, lock = env
    _card(lp)

    class ModelDown(Fake):
        def run_model(self, tree, prompt, model, budget):
            return runner.Result(False, "رصيد غير كاف")

    assert runner.run_cycle(CFG, ModelDown(), lp, lock) == "referred"
    assert "رصيد غير كاف" in runner.OWNER_QUEUE.read_text(encoding="utf-8")


def test_failure_summary_shows_what_failed_not_what_passed():
    log = "✔ ruff check: نجح\n✘ ruff format --check: فشل\n    Would reformat: tests/a.py\n✔ mypy: نجح\nلا تدفع"
    assert runner.failure_summary(log) == "✘ ruff format --check: فشل Would reformat: tests/a.py"
    assert runner.failure_summary("بلا علامات") == "بلا علامات"
    assert runner.failure_summary("✔ ok" + chr(10) + "    FAILED tests/a.py::t - x") == "FAILED tests/a.py::t - x"


class Dock:
    """دوكر مزيّف: يسجّل الأوامر ويفشل فيما يحوي fail، و`cp` إلى المضيف ينشئ الملف."""

    def __init__(self, fail=()):
        self.cmds, self.fail = [], fail

    def __call__(self, cmd, timeout):
        self.cmds.append(cmd)
        if any(f in " ".join(cmd) for f in self.fail):
            return 1, ""
        if cmd[0] == "cp" and cmd[1].startswith("pg:"):
            Path(cmd[2]).write_bytes(b"dump")
        return 0, ""

    def ran(self, word):
        return any(word in " ".join(c) for c in self.cmds)


def test_cached_db_is_restored_without_building(tmp_path):
    (tmp_path / "prepush_testdb_k.dump").write_bytes(b"d")
    dock = Dock()
    assert runner.prepare_test_db(dock, "pg", "k", ["build"], tmp_path) == "hit"
    assert dock.ran("pg_restore") and not dock.ran("build")


def test_missing_cache_builds_and_saves(tmp_path):
    dock = Dock()
    assert runner.prepare_test_db(dock, "pg", "k", ["build"], tmp_path) == "built"
    assert (tmp_path / "prepush_testdb_k.dump").is_file()


def test_bad_cache_is_dropped_and_rebuilt(tmp_path):
    (tmp_path / "prepush_testdb_k.dump").write_bytes(b"d")
    dock = Dock(fail=("pg_restore",))
    assert runner.prepare_test_db(dock, "pg", "k", ["build"], tmp_path) == "built"
    assert dock.ran("drop database") and dock.ran("build")


def test_failed_build_leaves_no_partial_db(tmp_path):
    dock = Dock(fail=("build",))
    assert runner.prepare_test_db(dock, "pg", "k", ["build"], tmp_path) == "none"
    assert dock.ran("drop database") and not (tmp_path / "prepush_testdb_k.dump").exists()


def test_old_dumps_are_pruned(tmp_path):
    for n in range(runner.DB_CACHE_KEEP + 2):
        f = tmp_path / f"prepush_testdb_{n}.dump"
        f.write_bytes(b"d")
        os.utime(f, (n, n))
    runner.prepare_test_db(Dock(), "pg", "new", ["build"], tmp_path)
    assert len(list(tmp_path.glob("*.dump"))) == runner.DB_CACHE_KEEP


def test_any_migration_change_changes_the_key(tmp_path):
    m = tmp_path / "app" / "migrations"
    m.mkdir(parents=True)
    (m / "0001_a.py").write_text("a", encoding="utf-8")
    first = runner.migrations_key(str(tmp_path), "pg16")
    assert first == runner.migrations_key(str(tmp_path), "pg16")
    (m / "0002_b.py").write_text("b", encoding="utf-8")
    second = runner.migrations_key(str(tmp_path), "pg16")
    (m / "0001_a.py").write_text("changed", encoding="utf-8")
    assert len({first, second, runner.migrations_key(str(tmp_path), "pg16"), runner.migrations_key(str(tmp_path), "pg17")}) == 4


def test_red_ci_goes_back_to_the_model_on_the_same_pr(env):
    lp, lock = env
    _card(lp)
    fx = Fake()
    fx.ci = "red"
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_ci" and fx.runs == 2 and not fx.merged
    assert "اعتُمد من المالك" in fx.pr_bodies[-1] or fx.pr_bodies[-1].startswith("البطاقة")
    fx.ci = "green"
    assert runner.run_cycle(CFG, fx, lp, lock) == "published"


def test_red_ci_closes_after_the_repair_limit_and_keeps_the_diff(env):
    lp, lock = env
    _card(lp)
    fx = Fake()
    fx.ci = "red"
    for _ in range(runner.CI_FIX_MAX):
        assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_ci"
    assert runner.run_cycle(CFG, fx, lp, lock) == "referred" and not fx.merged
    assert (runner.FAIL_DIFFS / "W-20261104-901.diff").read_text(encoding="utf-8") == "فرق الفرع"


def test_a_red_gate_label_alone_waits_for_the_owner_with_no_model_run(env):
    """W-20261206-003 وW-20261208-001: وسمُ البوّابة وحده أحمر ← انتظارُ المالك، لا إصلاحٌ بالنموذج ولا إغلاق."""
    lp, lock = env
    _card(lp)
    fx = Fake()
    fx.ci = "red"
    fx.failed = [runner.GATE_LABEL_CHECK]
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_owner" and fx.runs == 1 and not fx.merged
    st = ledger.reduce_state(ledger.load_events(lp))["W-20261104-901"]
    assert st["state"] == "in_progress" and st["owner_action"]["kind"] == "label" and st["owner_action"]["pr"] == 7
    assert runner.awaiting_owner(st) is True  # لا تحجز المسار عن البطاقات الأخرى
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_owner" and fx.runs == 1  # دورةٌ ثانيةٌ بلا وسم: انتظارٌ بلا نموذج
    fx.ci = "green"  # وضع المالكُ الوسمَ فخضرّ الفحص
    assert runner.run_cycle(CFG, fx, lp, lock) == "published" and fx.runs == 1
    assert ledger.reduce_state(ledger.load_events(lp))["W-20261104-901"].get("owner_action") is None


def test_gate_label_with_a_code_failure_sends_only_the_code_failure_to_the_model(env):
    lp, lock = env
    _card(lp)
    fx = Fake()
    fx.ci = "red"
    fx.failed = ["Ruff", runner.GATE_LABEL_CHECK]
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_ci" and fx.runs == 2
    assert ledger.reduce_state(ledger.load_events(lp))["W-20261104-901"]["runner_resume"]["ci_fp"] == ["Ruff"]
    fx.failed = [runner.GATE_LABEL_CHECK]  # أصلح النموذجُ Ruff والوسمُ ناقص: انتظارٌ لا «الفشل نفسه مرّتين»
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_owner" and fx.runs == 2


def test_an_approved_preview_card_waits_for_the_gate_label_instead_of_closing(env):
    lp, _ = env
    card = _owner_merge_card(lp)
    fx = Fake()
    fx.ci = "red"
    fx.failed = [runner.GATE_LABEL_CHECK]
    fx.pr_body_of = lambda tree, pr: runner.pr_body(card, "h1")
    assert runner.finish(card, CFG, fx, lp, "t", "b", "h1", 7) == "waiting_owner" and fx.runs == 0 and not fx.merged
    st = ledger.reduce_state(ledger.load_events(lp))["W-20261104-901"]
    assert st["state"] == "in_progress" and st["owner_action"]["kind"] == "label"


def test_ci_repair_voids_a_preview_approval(env):
    lp, lock = env
    _card(lp, approval="معاينة", source="owner", preview_approved=True)
    fx = Fake()
    fx.ci = "red"
    runner.run_cycle(CFG, fx, lp, lock)
    assert not _state(lp).get("preview_approved")


def test_rounds_stop_at_five_across_the_whole_ladder(env):
    lp, lock = env
    _card(lp, size="متوسط")
    fx = Fake(verify=(False,))
    assert runner.run_cycle(CFG, fx, lp, lock) == "referred" and fx.runs == runner.MAX_ROUNDS


def test_review_gets_a_round_after_a_late_gap(env):
    lp, lock = env
    _card(lp, size="متوسط")
    fx = Fake(verify=(False, False, True))
    fx.review_q = [["ناقص"], []]
    assert runner.run_cycle(CFG, fx, lp, lock) == "published" and fx.runs == 4


def test_every_failed_round_is_noted_and_the_diff_is_kept(env):
    lp, lock = env
    _card(lp, size="متوسط")
    assert runner.run_cycle(CFG, Fake(verify=(False,)), lp, lock) == "referred"
    notes = [e for e in ledger.load_events(lp) if "جولة" in e["data"].get("text", "")]
    assert len(notes) == runner.MAX_ROUNDS
    assert (runner.FAIL_DIFFS / "W-20261104-901.diff").read_text(encoding="utf-8") == "الفرق الكامل"


def test_ci_guards_run_in_the_container():
    assert {"tests/test_file_size.py", "tests/test_layering.py", "tests/test_page_layouts.py"} <= set(runner.LIGHT_GUARDS)


NL = chr(10)


class Logs(Fake):
    """verify فاشل بسجلّات متتالية."""

    def __init__(self, *logs):
        super().__init__(verify=(False,))
        self.logs = list(logs)
        self.verifies = 0

    def verify(self, tree):
        self.verifies += 1
        log = self.logs.pop(0) if len(self.logs) > 1 else self.logs[0]
        return (log == "ok"), log


def test_same_failure_twice_closes_after_two_model_runs_without_escalating(env):
    lp, lock = env
    _card(lp)
    fx = Logs("    FAILED tests/a.py::t - سبب أول", "    FAILED tests/a.py::t - سبب آخر")
    assert runner.run_cycle(CFG, fx, lp, lock) == "referred" and fx.runs == 2
    queue = runner.OWNER_QUEUE.read_text(encoding="utf-8")
    assert queue.count("الفشل نفسه مرتين") == 1 and "tests/a.py::t" in queue


def test_fingerprint_survives_the_ladder_step(env):
    lp, lock = env
    _card(lp)
    fx = Logs("FAILED a", "", "", "FAILED b", "FAILED b")
    assert runner.run_cycle(CFG, fx, lp, lock) == "referred" and fx.runs == 5


def test_empty_fingerprint_never_closes(env):
    lp, lock = env
    _card(lp)
    fx = Logs("سجل بلا فحوص")
    assert runner.run_cycle(CFG, fx, lp, lock) == "referred" and fx.runs == runner.MAX_ROUNDS


def test_fingerprint_reads_names_and_test_ids_only():
    log = "✘ التعقيد الحلقي (CC ≥ 31): فشل" + NL + "    تفصيل" + NL + "FAILED tests/a.py::t - سبب" + NL + "✔ ruff: نجح"
    assert runner.failure_fingerprint(log) == ("tests/a.py::t", "التعقيد الحلقي (CC ≥ 31)")
    assert runner.failure_fingerprint("لا شيء") == ()


class NewHeads(Fake):
    heads = 0

    def commit_push(self, tree, branch, files, msg):
        self.heads += 1
        return f"h{self.heads}"


def test_same_red_ci_after_a_pushed_fix_closes(env):
    lp, lock = env
    _card(lp)
    fx = NewHeads()
    fx.ci, fx.failed = "red", ["pytest shard 1/8"]
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_ci" and fx.runs == 2
    assert runner.run_cycle(CFG, fx, lp, lock) == "referred" and fx.runs == 2
    assert "الفشل نفسه مرتين" in runner.OWNER_QUEUE.read_text(encoding="utf-8")


def test_new_red_checks_after_a_fix_get_another_repair(env):
    lp, lock = env
    _card(lp)
    fx = NewHeads()
    fx.ci, fx.failed = "red", ["pytest shard 1/8"]
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_ci"
    fx.failed = ["pytest shard 2/8"]
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_ci" and fx.runs == 3


def test_ci_repair_start_is_written_before_the_model_runs(env):
    """بدءُ الإصلاح يظهر في الدفتر والنموذجُ يعمل، ثمّ تعود المرحلةُ إلى انتظار الفحوص حين ينتهي (003، 2026-11-29)."""
    lp, lock = env
    _card(lp)
    seen = []

    class Peek(NewHeads):
        def run_model(self, tree, prompt, model, budget):
            seen.append((_state(lp).get("waiting") or {}).get("stage"))
            return super().run_model(tree, prompt, model, budget)

    fx = Peek()
    fx.ci = "pending"
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_ci"  # الفحوصُ تحمرّ في دورةٍ لاحقة كما في الواقع
    fx.ci, fx.failed = "red", ["pytest shard 1/8"]
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_ci"
    assert seen[-1] == "fixing_ci"
    waits = [e["data"]["waiting"] for e in ledger.load_events(lp) if (e.get("data") or {}).get("waiting")]
    fixing = next(w for w in waits if w["stage"] == "fixing_ci")
    assert "جولة 1" in fixing["text"] and "pytest shard 1/8" in fixing["text"]
    assert _state(lp)["waiting"]["stage"] == "waiting_ci"


def test_light_guards_cover_the_static_guards_that_failed_first_ci_rounds():
    assert {"tests/test_export_inventory.py", "tests/test_app_mode_no_dead_ends.py", "tests/test_grade_row_tint.py",
            "tests/test_school_identity_not_hardcoded.py", "tests/test_excel_print_footer.py",
            "tests/test_uploads_are_photo_cleaned.py"} <= set(runner.LIGHT_GUARDS)
    assert len(runner.LIGHT_GUARDS) == len(set(runner.LIGHT_GUARDS))


def test_usage_limit_during_ci_repair_keeps_the_open_pr_in_flight(env):
    lp, lock = env
    _card(lp)

    class QuotaOnRepair(Fake):
        def run_model(self, tree, prompt, model, budget):
            if self.runs:
                runner.check_quota("Usage limit reached")
            return super().run_model(tree, prompt, model, budget)

    fx = QuotaOnRepair()
    fx.ci, fx.failed = "red", ["pytest shard 1/8"]
    assert runner.run_cycle(CFG, fx, lp, lock) == "env_down"
    card = _state(lp)
    assert card["state"] == "in_progress" and card["runner_resume"]["pr"] and not fx.removed


def test_small_card_is_not_reviewed(env):
    lp, lock = env
    _card(lp)
    fx = Fake()
    assert runner.run_cycle(CFG, fx, lp, lock) == "published" and not getattr(fx, "reviews", 0)
    assert not any("مراجعة القبول" in e["data"].get("text", "") for e in ledger.load_events(lp))


def _spent(lp, cid, cost, ts=None, label="[مشغّل] sonnet تشغيل 1"):
    ev = ledger.append_event("note", cid, {"text": f"{label}: كلفة={cost:.4f}$ أدوار=1", "by": "runner"}, lp)
    if ts:
        raw = lp.read_text(encoding="utf-8").replace(ev["ts"], ts)
        lp.write_text(raw, encoding="utf-8")


def test_usage_limit_returns_the_card_to_the_queue(env):
    lp, lock = env
    _card(lp)

    class Quota(Fake):
        def run_model(self, tree, prompt, model, budget):
            runner.check_quota("You've hit your session limit · resets 9pm")
            return super().run_model(tree, prompt, model, budget)

    assert runner.run_cycle(CFG, Quota(), lp, lock) == "env_down"
    assert _state(lp)["state"] == "routed"
    queue = runner.OWNER_QUEUE.read_text(encoding="utf-8")
    assert "نفدت حصّة الاشتراك" in queue and "W-20261104-901" not in queue


def test_quota_text_does_not_match_the_run_budget():
    runner.check_quota("Budget limit reached")
    with pytest.raises(runner.EnvDown):
        runner.check_quota("Usage limit reached")


@pytest.mark.parametrize("text", [
    "API Error: Can't reach the API server — check your internet or DNS (ENOTFOUND)",
    "UNABLE_TO_VERIFY_LEAF_SIGNATURE: usually a TLS-inspecting corporate proxy",
    "read ECONNRESET",
])
def test_network_and_tls_errors_are_environment_not_a_model_failure(text):
    with pytest.raises(runner.EnvDown):
        runner.check_quota(text)
    runner.check_quota("ruff: 3 errors in the model's own output")  # نصٌّ عاديّ لا يُحسب عطلًا


@pytest.mark.parametrize("text", [
    "Failed to authenticate: OAuth session expired and could not be refreshed",  # نصُّ W-20261209-001 حرفيًّا
    "Failed to authenticate: OAuth token revoked. Please log in again or contact your administrator.",
    "Not logged in · Please run /login",
    "Invalid API key · Fix external API key",
    "OAuth token has expired",
    'API Error: 401 {"type":"error","error":{"type":"authentication_error","message":"OAuth token has expired"}}',  # انتهاءٌ وسط التشغيل
    "Your session has expired. Please run /login to sign in again.",
    "some earlier line" + chr(10) + "Failed to authenticate: this login reached its time limit",
])
def test_expired_login_is_environment_not_a_model_failure(text):
    with pytest.raises(runner.AuthDown) as exc:
        runner.check_quota(text)
    assert runner.AUTH_FIX in str(exc.value)


@pytest.mark.parametrize("text", [
    "عدّلتُ الخدمة فصارت ترفع PermissionDenied حين failed to authenticate المستخدم",  # كلامُ بطاقةٍ عن شيفرة الدخول
    "the view returns 401 when the user is not logged in",
    "tests: test_login_rejects_invalid_api_key passed",
])
def test_auth_words_inside_the_models_own_text_are_not_an_outage(text):
    runner.check_quota(text)


def test_expired_login_returns_the_card_without_closing_or_retrying_it(env):
    lp, lock = env
    _card(lp, request_file="web-20261209-052206")
    runner.REQUESTS.mkdir(parents=True, exist_ok=True)
    (runner.REQUESTS / "web-20261209-052206.done").write_text("نصّ الطلب", encoding="utf-8")
    runner.OWNER_QUEUE.write_text(f"- بيئة {time.strftime('%Y-%m-%d')}: نفدت حصّة الاشتراك" + chr(10), encoding="utf-8")

    class Expired(Fake):
        def run_model(self, tree, prompt, model, budget):
            runner.check_quota("Failed to authenticate: OAuth session expired and could not be refreshed")
            return super().run_model(tree, prompt, model, budget)

    assert runner.run_cycle(CFG, Expired(), lp, lock) == "env_down"
    card = _state(lp)
    assert card["state"] == "routed" and not card.get("fail_kind") and not card.get("runner_hold")
    assert [p.name for p in runner.REQUESTS.iterdir()] == ["web-20261209-052206.done"]  # لا إعادةَ آليّة
    queue = runner.OWNER_QUEUE.read_text(encoding="utf-8")
    assert f"دخول {time.strftime('%Y-%m-%d')}" in queue and runner.AUTH_FIX in queue  # لا يُبتلع في سطر الحصّة


def test_a_failure_line_is_what_makes_a_verify_log_actionable():
    assert runner.has_failure_marker("... ok" + chr(10) + "✘ ruff check: فشل") is True
    assert runner.has_failure_marker("FAILED tests/test_x.py::test_a - assert 1 == 2") is True
    assert runner.has_failure_marker("app/x.py:3: error: Incompatible types") is True
    assert runner.has_failure_marker("393 passed, 6 skipped in 48s" + chr(10) + "[timing] extra_tests 51s") is False


def test_unreadable_verify_failure_saves_the_whole_log_and_never_calls_the_model_again(tmp_path):
    path = runner.save_verify_log("runner-w-1", 1, "x" * 5000 + " tail", folder=tmp_path)
    text = path.read_text(encoding="utf-8")
    assert text.startswith("exit=1") and text.endswith("tail") and len(text) > 5000


def test_preview_failure_is_retried_twice_after_ten_minutes_then_left_to_the_owner(env):
    lp, _ = env
    card = {"id": "W-1", "preview_seed_failed": "h1", "preview_fail_at": 1000}
    assert runner.auto_retry_preview(card, "h1", lp, now=1100) is False  # لم تمضِ عشرُ دقائق
    assert runner.auto_retry_preview(card, "h1", lp, now=1700) is True and card["preview_seed_failed"] == ""
    card.update(preview_slot_failed="h1", preview_fail_at=2000)
    assert runner.auto_retry_preview(card, "h1", lp, now=2700) is True and card["preview_retries"] == 2
    card.update(preview_seed_failed="h1", preview_fail_at=3000)
    assert runner.auto_retry_preview(card, "h1", lp, now=9000) is False  # استُنفدت الإعادتان
    assert runner.auto_retry_preview({"id": "W-2", "preview_seed_failed": "old"}, "new", lp) is False  # رأسٌ آخر


def test_a_preview_failure_with_no_recorded_time_is_retried_at_once(env):
    lp, _ = env
    assert runner.auto_retry_preview({"id": "W-3", "preview_slot_failed": "h"}, "h", lp) is True


MIG = "مساراتٌ محظورةٌ على الدمج الآليّ: behavior/migrations/0026_x.py (يطابق */migrations/*)"


def test_only_forbidden_paths_make_an_owner_merge_not_a_failure():
    assert runner.owner_merge_only(MIG) is True
    assert runner.owner_merge_only(MIG + " | فحصٌ فاشل: pytest (FAILURE)") is False
    assert runner.owner_merge_only("لا فحوصَ CI مسجَّلةٌ بعدُ على الطلب") is False
    assert runner.owner_merge_only("") is False


class _OwnerMerge(Fake):
    def gate_reasons(self, tree, pr): return MIG


def _owner_merge_card(lp, **extra):
    _card(lp, approval="معاينة", source="owner", preview_approved=True, **extra)
    ledger.append_event("state", "W-20261104-901", {"state": "in_progress", "by": "runner", "held_by": "runner"}, lp)
    ledger.append_event("update", "W-20261104-901", {"pr": 7, "runner_resume": {"pr": 7, "branch": "b", "head": "h1", "tree": "t", "spent": 0}}, lp)
    return ledger.reduce_state(ledger.load_events(lp))["W-20261104-901"]


def test_a_gate_refusal_for_a_migration_waits_for_the_owner_instead_of_closing(env):
    lp, _ = env
    card = _owner_merge_card(lp)
    fx = _OwnerMerge(gate=False)
    fx.merge_state = "OPEN"
    fx.pr_body_of = lambda tree, pr: runner.pr_body(card, "h1")
    out = runner.finish(card, CFG, fx, lp, "t", "b", "h1", 7)
    st = ledger.reduce_state(ledger.load_events(lp))["W-20261104-901"]
    assert out == "waiting_owner_merge" and st["state"] == "in_progress"
    assert st["owner_action"]["kind"] == "merge" and st["owner_action"]["pr"] == 7 and st["owner_action"]["head"] == "h1"
    assert runner.awaiting_owner(st) is True  # لا تحجز المسار عن البطاقات الأخرى
    assert "ينتظر دمجك" in runner.OWNER_QUEUE.read_text(encoding="utf-8")


def test_the_owner_merging_by_hand_continues_to_publish_without_a_hand(env):
    lp, _ = env
    card = _owner_merge_card(lp, owner_action={"kind": "merge", "pr": 7, "head": "h1", "since": 1, "told": 1, "reason": MIG})
    card["owner_action"] = {"kind": "merge", "pr": 7, "head": "h1", "since": 1, "told": 1, "reason": MIG}
    fx = _OwnerMerge(gate=False)  # الطلب MERGED افتراضيّاً في Fake
    out = runner.resume(card, CFG, fx, lp)
    st = ledger.reduce_state(ledger.load_events(lp))["W-20261104-901"]
    assert out == "published" and st["state"] == "published" and not st.get("owner_action")


def test_a_pr_closed_without_merge_ends_the_waiting_with_a_report(env):
    lp, _ = env
    card = _owner_merge_card(lp)
    card["owner_action"] = {"kind": "merge", "pr": 7, "head": "h1", "since": 1, "told": 1, "reason": MIG}
    fx = _OwnerMerge(gate=False)
    fx.merge_state = "CLOSED"
    assert runner.resume(card, CFG, fx, lp) == "referred"
    assert ledger.reduce_state(ledger.load_events(lp))["W-20261104-901"]["state"] == "closed"


def test_a_real_gate_failure_still_closes_the_card(env):
    lp, _ = env
    card = _owner_merge_card(lp)
    fx = Fake(gate=False)
    fx.pr_body_of = lambda tree, pr: runner.pr_body(card, "h1")
    with pytest.raises(runner.RunnerError):
        runner.finish(card, CFG, fx, lp, "t", "b", "h1", 7)


def test_record_run_keeps_tokens_beside_the_unchanged_text(env):
    lp, _ = env
    runner.record_run("W-1", "haiku تشغيل 1", runner.Result(True, "", 0.5, 2, {"usage": {"input_tokens": 3, "output_tokens": 4, "x": {}}}), lp)
    data = ledger.load_events(lp)[-1]["data"]
    assert data["text"] == "[مشغّل] haiku تشغيل 1: كلفة=0.5000$ أدوار=2" and data["usage"] == {"input_tokens": 3, "output_tokens": 4}


def test_format_only_failure_is_fixed_without_a_model_run(env):
    lp, lock = env
    _card(lp)
    fx = Logs("✘ ruff format --check: فشل" + NL + "    Would reformat: a.py", "ok")
    assert runner.run_cycle(CFG, fx, lp, lock) == "published" and fx.runs == 1 and fx.verifies == 2


def test_autoformat_and_prepush_use_the_same_image(tmp_path, monkeypatch):
    import flow_pump as fp
    seen = []
    fx = runner.Effects(CFG)
    (tmp_path / "a.py").write_text("x=1", encoding="utf-8")
    monkeypatch.setattr(fx, "changed", lambda tree: ["a.py"])
    monkeypatch.setattr(runner, "sh", lambda cmd, *a: seen.append(cmd) or runner.subprocess.CompletedProcess(cmd, 0, "", ""))
    monkeypatch.setattr(runner.Effects, "preflight", lambda self, *a, **k: None)  # لا محرّك حاويات في CI
    fx.autoformat(str(tmp_path))
    assert fp.PREPUSH_IMAGE in seen[0] and fp.PREPUSH_IMAGE in fp.prepush_command("t", "g", "g", "n", "net")


def test_changed_lists_files_inside_a_new_folder(tmp_path):
    import subprocess
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "pkg" / "sub").mkdir(parents=True)
    (tmp_path / "pkg" / "sub" / "a.py").write_text("x = 1", encoding="utf-8")
    assert runner.Effects(CFG).changed(str(tmp_path)) == ["pkg/sub/a.py"]


GOOD = "العنوان: ع" + NL + "المطلوب: م" + NL + "معايير القبول: ق" + NL + "الوسم: صغير" + NL


def test_request_that_vanishes_after_glob_makes_no_card(env, monkeypatch):
    lp, _ = env
    runner.REQUESTS.mkdir()
    gone = runner.REQUESTS / "web-1.md"
    gone.write_text(GOOD, encoding="utf-8")
    real = Path.rename

    def lost(self, target):
        if self.name == "web-1.md":
            self.unlink()
            raise FileNotFoundError
        return real(self, target)

    monkeypatch.setattr(Path, "rename", lost)
    assert runner.intake_requests(CFG, lp) == 0 and not ledger.load_events(lp)


def test_request_deleted_before_read_is_skipped(env, monkeypatch):
    lp, _ = env
    runner.REQUESTS.mkdir()
    ghost = runner.REQUESTS / "web-2.md"
    monkeypatch.setattr(Path, "glob", lambda self, pat: [ghost])
    assert runner.intake_requests(CFG, lp) == 0 and not ledger.load_events(lp)


def test_card_links_back_to_its_request_and_retry(env):
    lp, _ = env
    runner.REQUESTS.mkdir()
    (runner.REQUESTS / "web-20261105-164506.md").write_text(GOOD + "إعادة لـ: R-7" + NL, encoding="utf-8")
    assert runner.intake_requests(CFG, lp) == 1
    created = next(e for e in ledger.load_events(lp) if e["kind"] == "created")["data"]
    assert created["request_file"] == "web-20261105-164506" and created["retry_of"] == "R-7"
    assert (runner.REQUESTS / "web-20261105-164506.done").is_file()


E2E = "Playwright — e2e"


def _cancelled(fx):
    fx.ci, fx.failed, fx.cancelled = "red", [E2E, runner.GATE_SUMMARY], {E2E: "42"}
    return fx


def test_cancelled_check_is_rerun_without_the_model(env):
    lp, lock = env
    _card(lp)
    fx = _cancelled(Fake())
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_ci"
    assert fx.reruns == ["42"] and fx.runs == 1
    fx.ci = "green"
    assert runner.run_cycle(CFG, fx, lp, lock) == "published" and fx.runs == 1


def test_cancelled_shown_without_a_failed_name_still_never_passes_as_green(env):
    lp, lock = env
    _card(lp)
    fx = _cancelled(Fake())
    fx.failed = []
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_ci" and not fx.merged and fx.reruns == ["42"]


def test_repeated_cancel_closes_as_a_ci_fault_with_no_model_run(env):
    lp, lock = env
    _card(lp)
    fx = _cancelled(Fake())
    for _ in range(runner.CI_RERUN_MAX):
        assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_ci"
    assert runner.run_cycle(CFG, fx, lp, lock) == "referred" and fx.runs == 1 and not fx.merged
    assert "عطل بنية في CI" in runner.OWNER_QUEUE.read_text(encoding="utf-8")


def test_a_real_failure_beside_a_cancel_goes_to_the_model(env):
    lp, lock = env
    _card(lp)
    fx = _cancelled(Fake())
    fx.failed = [E2E, "pytest shard 1/8", runner.GATE_SUMMARY]
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_ci" and fx.runs == 2 and not getattr(fx, "reruns", [])


def test_infra_runs_reads_state_and_run_id(monkeypatch):
    rows = [{"name": "e2e", "state": "CANCELLED", "link": "https://x/actions/runs/42/job/7"},
            {"name": "ok", "state": "SUCCESS", "link": "https://x/actions/runs/43/job/8"}]
    out = runner.json.dumps(rows)
    monkeypatch.setattr(runner, "sh", lambda cmd, *a: runner.subprocess.CompletedProcess(cmd, 0, out, ""))
    assert runner.Effects(CFG).infra_runs(".", 1) == {"e2e": "42"}


def test_checks_state_treats_cancel_as_red(monkeypatch):
    monkeypatch.setattr(runner, "sh", lambda cmd, *a: runner.subprocess.CompletedProcess(cmd, 0, "e2e" + chr(9) + "cancel" + chr(9) + "5m", ""))
    assert runner.Effects(CFG).checks_state(".", 1) == "red"


def _preview_card(lp, cid="W-20261104-901"):
    _card(lp, cid, approval="معاينة")
    ledger.append_event("update", cid, {"source": "owner", "scope_page": "/quality/", "accept": ["make prepush ينجح", "علامة صح في PDF"]}, lp)


def _queue():
    return runner.OWNER_QUEUE.read_text(encoding="utf-8") if runner.OWNER_QUEUE.is_file() else ""


def test_preview_is_requested_only_after_8500_serves_the_card(env):
    lp, lock = env
    _preview_card(lp)
    fx = Fake()
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_preview"
    assert len(fx.pins) == 1 and "جاهز للمعاينة" not in _queue()
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_preview"
    line = _queue()
    assert line.count("جاهز للمعاينة") == 1 and "http://localhost:8500/quality/" in line and "99900001" in line
    assert "علامة صح في PDF" in line and "make prepush" not in line and "--approve W-20261104-901" in line
    runner.run_cycle(CFG, fx, lp, lock)
    assert _queue().count("جاهز للمعاينة") == 1 and len(fx.pins) == 1


def test_password_value_is_never_in_the_message():
    info = runner.preview_info({"id": "W", "accept": []}, 1)
    assert info["password_at"] == "tools/.preview_accounts.env" and "password" not in info


def test_approval_is_refused_until_the_head_was_served(env):
    lp, lock = env
    _preview_card(lp)
    fx = Fake()
    runner.run_cycle(CFG, fx, lp, lock)
    ok, text = runner.decide_preview("W-20261104-901", True, lpath=lp)
    assert not ok and "لم يُعرض" in text
    runner.run_cycle(CFG, fx, lp, lock)
    assert runner.decide_preview("W-20261104-901", True, lpath=lp)[0]
    assert _state(lp)["preview_approved"] is True


def test_approved_card_merges_and_its_pin_is_released(env):
    lp, lock = env
    _preview_card(lp)
    fx = Fake()
    runner.run_cycle(CFG, fx, lp, lock)
    runner.run_cycle(CFG, fx, lp, lock)
    runner.decide_preview("W-20261104-901", True, lpath=lp)
    for _ in range(3):
        runner.run_cycle(CFG, fx, lp, lock)
    assert fx.merged


def test_second_approval_records_nothing_and_says_it_was_approved(env):
    """اعتمادٌ مكرَّر قبل الدمج لا يكتب حدثًا ثانيًا ويقول إنه سبق (ميزان ثم الطرفية، 2026-12-01)."""
    lp, lock = env
    _preview_card(lp)
    fx = Fake()
    runner.run_cycle(CFG, fx, lp, lock)
    runner.run_cycle(CFG, fx, lp, lock)
    assert runner.decide_preview("W-20261104-901", True, lpath=lp)[0]
    before = len(ledger.load_events(lp))
    ok, text = runner.decide_preview("W-20261104-901", True, lpath=lp)
    assert ok and "سبق اعتمادها" in text and "دورته التالية" not in text
    assert len(ledger.load_events(lp)) == before


def test_decision_after_merge_is_refused_and_records_nothing(env):
    """بعد الدمج لا اعتماد يَعِد بدمجٍ ثانٍ ولا رفض يَعِد بتعديل؛ والدفتر لا يتغيّر (1577، 2026-12-01)."""
    lp, lock = env
    _preview_card(lp)
    fx = Fake()
    runner.run_cycle(CFG, fx, lp, lock)
    runner.run_cycle(CFG, fx, lp, lock)
    runner.decide_preview("W-20261104-901", True, lpath=lp)
    for _ in range(3):
        runner.run_cycle(CFG, fx, lp, lock)
    assert _state(lp)["state"] in ("merged", "published")
    before = len(ledger.load_events(lp))
    for approve, reason in ((True, ""), (False, "تأخّر")):
        ok, text = runner.decide_preview("W-20261104-901", approve, reason, lp)
        assert not ok and "اندمج" in text and "دورته التالية" not in text
    assert len(ledger.load_events(lp)) == before


def test_reject_needs_a_reason_then_revises_the_same_pr_without_closing(env):
    """الرفض يعدّل الطلب نفسه بسببه ثم يعيد المعاينة، فلا يُغلق ولا يُبنى طلبٌ جديد (013، 2026-11-09)."""
    lp, lock = env
    _preview_card(lp)
    fx = Fake()
    prompts = []
    orig = fx.run_model
    fx.run_model = lambda tree, prompt, model, budget: (prompts.append(prompt), orig(tree, prompt, model, budget))[1]
    runner.run_cycle(CFG, fx, lp, lock)
    assert not runner.decide_preview("W-20261104-901", False, " ", lp)[0]
    assert runner.decide_preview("W-20261104-901", False, "العلامة مائلة", lp)[0]
    runner.run_cycle(CFG, fx, lp, lock)
    assert not getattr(fx, "closed_pr", False) and not fx.merged
    assert any("العلامة مائلة" in p for p in prompts)
    card = _state(lp)
    assert card["state"] == "in_progress" and not card.get("preview_rejected") and card["runner_resume"]["revisions"] == 1


def test_reject_after_the_revision_cap_closes_card_and_pr(env):
    lp, lock = env
    _preview_card(lp)
    fx = Fake()
    runner.run_cycle(CFG, fx, lp, lock)
    r = dict(_state(lp)["runner_resume"], revisions=runner.REVISION_MAX)
    ledger.append_event("update", "W-20261104-901", {"runner_resume": r}, lp)
    assert runner.decide_preview("W-20261104-901", False, "العلامة مائلة", lp)[0]
    assert runner.run_cycle(CFG, fx, lp, lock) == "referred" and fx.closed_pr and not fx.merged
    assert "العلامة مائلة" in _queue()


def test_expired_pin_voids_the_shown_head_and_pins_again(env):
    lp, lock = env
    _preview_card(lp)
    fx = Fake()
    runner.run_cycle(CFG, fx, lp, lock)
    runner.run_cycle(CFG, fx, lp, lock)
    fx.pinned = ""
    runner.run_cycle(CFG, fx, lp, lock)
    assert len(fx.pins) == 2 and not _state(lp)["preview_seen"]


def test_second_card_is_shown_on_a_slot_beside_8500(env):
    lp, lock = env
    _preview_card(lp, "W-20261104-901")
    _preview_card(lp, "W-20261104-902")

    class Trees(Fake):
        def prepare_tree(self, card_id, round_no=1):
            return f"/t/{card_id}", "b"

    fx = Trees()
    fx.ci = "green"
    for _ in range(3):
        runner.run_cycle(CFG, fx, lp, lock)
    assert len(fx.pins) == 1 and fx.slots == [8601] and _queue().count("جاهز للمعاينة") == 2


class Pinned(Fake):
    def __init__(self, tree, beat=""):
        super().__init__()
        self.tree, self.beat = tree, beat

    def preview_state(self):
        return {"mode": "pin", "pin_tree": self.tree, "pin_until": "9999999999", "watch_hb": self.beat}


WT = {"worktrees": "C:/wt"}


def test_runner_pin_with_no_waiting_card_is_released(env):
    lp, _ = env
    fx = Pinned("C:/wt/runner-W-1-r1")
    runner.preview_cycle(WT, fx, lp)
    assert fx.releases == 1 and not getattr(fx, "ticks", 0)


def test_someone_elses_pin_is_left_alone(env):
    lp, _ = env
    fx = Pinned("D:/x/session-tree")
    runner.preview_cycle(WT, fx, lp)
    assert not getattr(fx, "releases", 0) and fx.ticks == 1


def test_dead_watch_is_reported_once_a_day_while_previews_wait(env):
    lp, lock = env
    _preview_card(lp)
    fx = Fake()
    runner.run_cycle(CFG, fx, lp, lock)
    fx.preview_state = lambda: {"watch_hb": "1000"}
    runner.preview_cycle(WT, fx, lp)
    runner.preview_cycle(WT, fx, lp)
    assert _queue().count("خادم المعاينة متوقّف") == 1


def test_preview_state_reads_the_state_files(tmp_path, monkeypatch):
    base = tmp_path / "preview-state"
    base.mkdir()
    (base / "mode").write_text("pin" + chr(10), encoding="utf-8")
    monkeypatch.setattr(runner, "sh", lambda cmd, *a: runner.subprocess.CompletedProcess(cmd, 0, str(tmp_path) + chr(10), ""))
    st = runner.Effects({**CFG, "repo": "R"}).preview_state()
    assert st["mode"] == "pin" and st["pin_tree"] == ""


def test_pin_command_lifts_the_limit_for_this_call_only(monkeypatch):
    seen = []
    monkeypatch.setattr(runner, "sh", lambda cmd, *a: seen.append(cmd) or runner.subprocess.CompletedProcess(cmd, 0, "", ""))
    runner.Effects({**CFG, "repo": "R"}).preview_pin("C:/wt/t")
    assert seen[0][0] == runner.GIT_BASH and "PREVIEW_PIN_MAX_MINUTES=720" in seen[0][2] and 'pin "C:/wt/t" 720' in seen[0][2]


def _shown(lp, lock, fx):
    _preview_card(lp)
    runner.run_cycle(CFG, fx, lp, lock)
    runner.run_cycle(CFG, fx, lp, lock)
    return _queue()


def test_seeded_record_link_reaches_the_owner_and_its_cost_counts(env):
    lp, lock = env
    line = _shown(lp, lock, Fake())
    assert "http://localhost:8500/quality/observations/1/pdf/view/" in line and "لم تُبذر" not in line
    assert runner.COST_NOTE.match("[مشغّل] بذر المعاينة: كلفة=0.0500$ أدوار=3")


def test_seed_error_goes_back_to_the_model_once(env):
    lp, lock = env
    fx = Fake()
    fx.seed_runs = [(False, "NameError: Foo"), (True, "PREVIEW_PATH=/x/")]
    assert "http://localhost:8500/x/" in _shown(lp, lock, fx)
    assert len(fx.seed_prompts) == 2 and "NameError: Foo" in fx.seed_prompts[1]


def test_failed_seed_blocks_ready_and_approval_and_is_not_retried_each_cycle(env):
    lp, lock = env
    fx = Fake()
    fx.seed_runs = [(False, "NameError: Foo")]
    line = _shown(lp, lock, fx)
    assert "تعذّرت المعاينة" in line and "جاهز للمعاينة" not in line and "--reseed" in line
    assert len(fx.seed_prompts) == runner.SEED_ATTEMPTS
    runner.run_cycle(CFG, fx, lp, lock)
    assert len(fx.seed_prompts) == runner.SEED_ATTEMPTS and _queue().count("تعذّرت المعاينة") == 1
    assert not runner.decide_preview("W-20261104-901", True, lpath=lp)[0]


def test_reseed_tries_again(env, monkeypatch):
    lp, lock = env
    fx = Fake()
    fx.seed_runs = [(False, "x")]
    _shown(lp, lock, fx)
    monkeypatch.setattr(runner.ledger, "append_event", lambda *a, _f=runner.ledger.append_event: _f(*a, lp) if len(a) == 3 else _f(*a))
    assert runner.main(["--reseed", "W-20261104-901"]) == 0
    fx.seed_runs = [(True, "PREVIEW_PATH=/ok/")]
    runner.run_cycle(CFG, fx, lp, lock)
    assert "http://localhost:8500/ok/" in _queue()


def test_link_that_the_account_cannot_open_goes_back_to_the_model(env):
    lp, lock = env
    fx = Fake()
    fx.seed_checks = [(False, "PREVIEW_STATUS=403"), (True, "PREVIEW_STATUS=200")]
    assert "جاهز للمعاينة" in _shown(lp, lock, fx)
    assert len(fx.seed_prompts) == 2 and "PREVIEW_STATUS=403" in fx.seed_prompts[1] and "99900001" in fx.seed_prompts[1]


def test_no_script_in_the_answer_never_runs_anything(env):
    lp, lock = env
    fx = Fake()
    fx.seed_q = ["لا أستطيع"]
    fx.run_seed = lambda s: pytest.fail("شُغّل نصٌّ ليس سكربتاً")
    assert "تعذّرت المعاينة" in _shown(lp, lock, fx)


def test_check_goes_through_the_real_server_and_needs_200(monkeypatch):
    seen = []
    monkeypatch.setattr(runner, "open_as", lambda account, path, base="": seen.append((account, path)) or 404)
    ok, log = runner.Effects(CFG).check_seed("/a/", "99900001")
    assert not ok and "404" in log and seen == [("99900001", "/a/")]


def test_rls_mapping_failure_stops_before_any_model_cost(env):
    lp, lock = env
    fx = Fake()
    fx.map_result = (False, "لا مدرسة")
    assert "تعذّرت المعاينة" in _shown(lp, lock, fx) and not getattr(fx, "seed_prompts", [])


def test_rls_is_mapped_for_the_preview_account_first(env):
    lp, lock = env
    fx = Fake()
    _shown(lp, lock, fx)
    assert fx.mapped == "99900001"


def test_rls_statement_runs_behind_the_pin_guard(monkeypatch):
    fx = runner.Effects(CFG)
    seen = []
    monkeypatch.setattr(fx, "run_seed", lambda s: seen.append(s) or (True, ""))
    fx.map_rls("99900001")
    assert "app_rls_role_school" in seen[0] and "employee_number='99900001'" in seen[0]


def test_seed_guard_runs_first_and_accepts_only_a_pin_copy(monkeypatch):
    seen = []
    monkeypatch.setattr(runner, "sh", lambda cmd, cwd, t=0, stdin=None: seen.append((cmd, stdin)) or runner.subprocess.CompletedProcess(cmd, 0, "", ""))
    fx = runner.Effects({**CFG, "repo": "R"})
    monkeypatch.setattr(fx, "preview_slot", lambda: "b")
    fx.run_seed("print(1)")
    cmd, stdin = seen[0]
    assert "schoolos-main-preview-b-web-1" in cmd and stdin.startswith(runner.SEED_GUARD) and stdin.endswith("print(1)")
    pattern = runner.re.search(r"r'(.+?)'", runner.SEED_GUARD).group(1)
    assert runner.re.fullmatch(pattern, "ss_runner_w_preview") and not runner.re.fullmatch(pattern, "ss_main_preview_g73")
    assert not runner.re.fullmatch(pattern, "shschool_db")


def test_seed_body_takes_the_fenced_script_only():
    assert runner.seed_body("شرح" + chr(10) + "```python" + chr(10) + "a=1" + chr(10) + "```") == "a=1" + chr(10)
    assert runner.seed_body("a=1") == ""


def test_visible_change_turns_a_direct_card_into_preview_before_the_pr(env):
    lp, lock = env
    _card(lp, approval="مباشر", source="owner")
    bodies = []

    class Opens(Fake):
        def open_pr(self, tree, branch, title, body):
            bodies.append(body)
            return super().open_pr(tree, branch, title, body)

    fx = Opens(files=("templates/quality/a.html", "tests/test_a.py"))
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_preview" and not fx.merged
    assert _state(lp)["approval"] == "معاينة"
    assert bodies and not any("مباشرةً" in b for b in bodies)


def test_static_change_counts_and_backend_change_stays_direct(env):
    lp, lock = env
    card = {"id": "W-1", "approval": "مباشر"}
    runner.require_preview(card, ["core/a.py", "tests/test_a.py"], lp)
    assert card["approval"] == "مباشر"
    runner.require_preview(card, ["static/css/a.css"], lp)
    assert card["approval"] == "معاينة"


def test_ci_repair_that_touches_a_template_requires_preview(env):
    lp, lock = env
    _card(lp, approval="مباشر", source="owner")
    fx = Fake()
    fx.ci = "red"
    runner.run_cycle(CFG, fx, lp, lock)
    fx.files = ["templates/a.html"]
    runner.run_cycle(CFG, fx, lp, lock)
    assert _state(lp)["approval"] == "معاينة"


def test_coverage_fallen_with_a_cancelled_shard_is_rerun_not_sent_to_the_model(env):
    lp, lock = env
    _card(lp)
    fx = Fake()
    fx.ci, fx.failed, fx.cancelled = "red", ["pytest shard 3/8", "pytest — تغطية", runner.GATE_SUMMARY], {"pytest shard 3/8": "42"}
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_ci" and fx.reruns == ["42"] and fx.runs == 1


def _checks(monkeypatch, rows):
    out = runner.json.dumps(rows)
    monkeypatch.setattr(runner, "sh", lambda cmd, *a: runner.subprocess.CompletedProcess(cmd, 0, out, ""))


def test_failure_in_an_infra_step_counts_as_infra(monkeypatch):
    _checks(monkeypatch, [{"name": "shard", "state": "FAILURE", "link": "https://x/actions/runs/42/job/7"},
                          {"name": "ruff", "state": "FAILURE", "link": "https://x/actions/runs/42/job/8"}])
    fx = runner.Effects(CFG)
    monkeypatch.setattr(fx, "infra_jobs", lambda tree, run: ["shard"])
    assert fx.infra_runs(".", 1) == {"shard": "42"}


def test_infra_jobs_uses_the_main_copy_of_the_judge(monkeypatch, tmp_path):
    f = tmp_path / "ci_needs_gate.py"
    f.write_text("def infra_failures(jobs):" + chr(10) + "    return [jobs]" + chr(10), encoding="utf-8")
    _checks(monkeypatch, [])
    fx = runner.Effects(CFG)
    monkeypatch.setattr(fx, "main_file", lambda rel: str(f))
    assert fx.infra_jobs(".", "42") == ["[]"]


def test_unreadable_judge_leaves_the_failure_as_code(monkeypatch):
    _checks(monkeypatch, [])
    fx = runner.Effects(CFG)
    monkeypatch.setattr(fx, "main_file", lambda rel: "")
    assert fx.infra_jobs(".", "42") == []


def test_failed_names_include_cancelled(monkeypatch):
    t = chr(9)
    out = chr(10).join([f"shard{t}cancel{t}5m", f"cov{t}fail{t}1m", f"ok{t}pass{t}1m"])
    monkeypatch.setattr(runner, "sh", lambda cmd, *a: runner.subprocess.CompletedProcess(cmd, 0, out, ""))
    assert runner.Effects(CFG).failed_names(".", 1) == ["shard", "cov"]


def test_no_change_in_ci_repair_closes_at_once_with_no_second_round(env):
    lp, lock = env
    _card(lp)
    fx = Fake()
    fx.ci = "red"
    runner.run_cycle(CFG, fx, lp, lock)
    fx.files, runs = [], fx.runs
    assert runner.run_cycle(CFG, fx, lp, lock) == "referred" and fx.runs == runs + 1 and not fx.merged
    assert "لم يُحدث" in runner.OWNER_QUEUE.read_text(encoding="utf-8")


def test_affected_env_joins_branch_and_uncommitted_files(monkeypatch, tmp_path):
    fx = runner.Effects(CFG)
    tool = tmp_path / "affected_tests.py"
    monkeypatch.setattr(fx, "main_file", lambda rel: str(tool))
    monkeypatch.setattr(fx, "changed", lambda tree: ["b.py", "c.py"])
    monkeypatch.setattr(runner, "_git", lambda tree, *a: (0, "a.py" + chr(0) + "b.py"))
    env = fx.affected_env(".")
    assert env[1] == f"{tmp_path}:/affected:ro" and "PREPUSH_AFFECTED=/affected/affected_tests.py" in env
    assert env[-1] == "PREPUSH_AFFECTED_FILES=" + chr(10).join(["a.py", "b.py", "c.py"])


def test_affected_env_is_empty_without_the_main_tool(monkeypatch):
    fx = runner.Effects(CFG)
    monkeypatch.setattr(fx, "main_file", lambda rel: "")
    monkeypatch.setattr(fx, "changed", lambda tree: ["b.py"])
    monkeypatch.setattr(runner, "_git", lambda tree, *a: (0, ""))
    assert fx.affected_env(".") == []


def _held(lp, lock, fx):
    _card(lp, merge_hold=True)
    return runner.run_cycle(CFG, fx, lp, lock)


def test_held_card_waits_green_and_reports_once(env):
    lp, lock = env
    fx = Fake()
    assert _held(lp, lock, fx) == "waiting_owner" and not fx.merged
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_owner"
    assert runner.OWNER_QUEUE.read_text(encoding="utf-8").count("--release") == 1


def test_release_merges_the_head_that_was_read(env):
    lp, lock = env
    fx = Fake()
    _held(lp, lock, fx)
    assert runner.release_merge("W-20261104-901", lp)[0]
    assert runner.run_cycle(CFG, fx, lp, lock) == "published" and fx.merged


def test_release_does_not_cover_a_later_head(env):
    lp, lock = env
    fx = Fake()
    _held(lp, lock, fx)
    runner.release_merge("W-20261104-901", lp)
    card = _state(lp)
    r = {**card["runner_resume"], "head": "other"}
    ledger.append_event("update", card["id"], {"runner_resume": r}, lp)
    assert runner.hold_for_owner(_state(lp), lp, 1, "other") == "waiting_owner"
    assert _state(lp)["merge_released"] != "other"


def test_release_refuses_a_card_that_is_not_held(env):
    lp, lock = env
    _card(lp)
    assert not runner.release_merge("W-20261104-901", lp)[0]


def test_a_card_past_three_dollars_is_not_closed_for_cost(env):
    lp, lock = env
    _card(lp)
    fx = Fake(verify=(False, True), cost=4.0)
    assert runner.run_cycle(CFG, fx, lp, lock) == "published" and fx.runs == 2


def test_ci_repair_past_three_dollars_still_runs_the_model(env):
    lp, lock = env
    _card(lp)
    fx = Fake(cost=4.0)
    fx.ci = "red"
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_ci" and fx.runs == 2


def test_a_heavy_day_does_not_stop_new_cards(env):
    lp, lock = env
    _spent(lp, "W-1", 500.0)
    _card(lp)
    assert runner.run_cycle(CFG, Fake(), lp, lock) == "published"


def test_the_single_run_cap_stays(env):
    lp, lock = env
    _card(lp)
    seen = []
    fx = Fake()
    real = fx.run_model
    fx.run_model = lambda tree, prompt, model, budget: seen.append(budget) or real(tree, prompt, model, budget)
    runner.run_cycle(CFG, fx, lp, lock)
    assert seen and seen[0] == runner._tiers(CFG, _state(lp))[0][2]


def test_a_deleted_test_is_not_handed_to_pytest(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_kept.py").write_text("", encoding="utf-8")
    assert runner.referenced_tests(str(tmp_path), ["tests/test_kept.py", "tests/test_gone.py"]) == ["tests/test_kept.py"]


def _commits(monkeypatch, outs):
    calls = []

    def sh(cmd, *a, **k):
        calls.append(cmd)
        if cmd[:2] == ["git", "commit"]:
            rc, out = outs.pop(0)
            return runner.subprocess.CompletedProcess(cmd, rc, out, "")
        if cmd[:2] == ["git", "status"]:  # بعد الإيداع: لا شيءَ من ملفّاته باقٍ خارجه
            return runner.subprocess.CompletedProcess(cmd, 0, "", "")
        return runner.subprocess.CompletedProcess(cmd, 0, "h1", "")
    monkeypatch.setattr(runner, "sh", sh)
    return calls


def test_baseline_refresh_by_the_hook_is_added_and_committed_again(monkeypatch):
    calls = _commits(monkeypatch, [(1, runner.BASELINE_UPDATED), (0, "")])
    assert runner.Effects(CFG).commit_push(".", "b", ["a.yml"], "m") == "h1"
    assert ["git", "add", "--", runner.SECRETS_BASELINE] in calls


def test_a_new_secret_still_stops_the_commit_on_the_second_pass(monkeypatch):
    _commits(monkeypatch, [(1, runner.BASELINE_UPDATED), (1, "Potential secrets")])
    with pytest.raises(runner.RunnerError, match="تعذّر الإيداع"):
        runner.Effects(CFG).commit_push(".", "b", ["a.yml"], "m")


def test_any_other_hook_failure_does_not_touch_the_baseline(monkeypatch):
    calls = _commits(monkeypatch, [(1, "ruff failed")])
    with pytest.raises(runner.RunnerError):
        runner.Effects(CFG).commit_push(".", "b", ["a.yml"], "m")
    assert ["git", "add", "--", runner.SECRETS_BASELINE] not in calls


# ── خطّافاتُ الإيداع: الساقطُ يُسمّى، والمُصلِحُ يُعاد (W-20261201-005، 2026-12-01) ──
PRE_COMMIT_OUT = (
    "ruff — فحص الكود....................................................Passed\n"
    "إصلاح نهاية الملف...................................................Failed\n"
    "- hook id: end-of-file-fixer\n- exit code: 1\n- files were modified by this hook\n\n"
    "Fixing templates/wings/coverage.html\n\n"
    "فحص صحة JSON.......................................(no files to check)Skipped\n"
    "كشف print/breakpoint/pdb............................................Passed\n"
    "كشف الأسرار المرفوعة................................................Passed\n"
)


def test_the_report_names_the_failed_hook_not_the_passed_tail():
    got = runner.hook_failures(PRE_COMMIT_OUT)
    assert got.startswith("إصلاح نهاية الملف") and "templates/wings/coverage.html" in got
    assert "Passed" not in got and "كشف الأسرار" not in got


def test_without_a_failed_hook_the_report_keeps_the_tail():
    assert runner.hook_failures("fatal: unable to write index") == "fatal: unable to write index"


def test_a_fixing_hook_is_added_again_and_committed(monkeypatch):
    calls = _commits(monkeypatch, [(1, PRE_COMMIT_OUT), (0, "")])
    assert runner.Effects(CFG).commit_push(".", "b", ["templates/wings/coverage.html"], "m") == "h1"
    assert calls.count(["git", "add", "--", "templates/wings/coverage.html"]) == 2
    assert ["git", "add", "--", runner.SECRETS_BASELINE] not in calls


def test_a_real_failure_after_the_fix_is_reported_by_name(monkeypatch):
    ruff = "ruff — فحص الكود.......Failed\n- hook id: ruff\n- exit code: 1\n\nwings/services.py:3:1: F401 unused\n"
    _commits(monkeypatch, [(1, PRE_COMMIT_OUT), (1, ruff)])
    with pytest.raises(runner.RunnerError, match="F401"):
        runner.Effects(CFG).commit_push(".", "b", ["wings/services.py"], "m")


# ── حذفٌ بـ`git rm` لا يُسقط بقيّةَ الإيداع (W-20261202-004، 2026-12-02) ──
def test_a_staged_deletion_does_not_drop_the_rest_of_the_commit(tmp_path):
    """النموذجُ حذف أمرًا بـ`git rm` فغاب مسارُه عن القرص والفهرس معًا، فأسقط `git add` الملفّاتِ الأربعةَ كلَّها
    بـ«pathspec did not match» ورمزُه لا يُفحص، وأودع `git commit` الحذفَ وحده: طلبٌ بلا هجرةٍ ولا نموذجٍ ولا اختبارات."""
    origin, repo = tmp_path / "origin.git", tmp_path / "repo"
    runner.subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True)
    repo.mkdir()

    def git(*a):
        return runner.subprocess.run(["git", *a], cwd=repo, check=True, capture_output=True, text=True)
    git("init", "-q")
    git("config", "user.email", "t@t")
    git("config", "user.name", "t")
    git("remote", "add", "origin", str(origin))
    for name in ("old.py", "model.py"):
        (repo / name).write_text("x = 1\n", encoding="utf-8", newline="\n")
    git("add", "old.py", "model.py")
    git("commit", "-q", "-m", "base")
    git("rm", "-q", "old.py")
    (repo / "model.py").write_text("x = 2\n", encoding="utf-8", newline="\n")
    (repo / "0091_new.py").write_text("y = 1\n", encoding="utf-8", newline="\n")
    fx = runner.Effects(dict(runner.DEFAULT_CONFIG))
    files = fx.changed(str(repo))
    assert "old.py" in files and len(files) == 3

    head = fx.commit_push(str(repo), "b", files, "m")

    assert set(git("show", "--name-only", "--format=", head).stdout.split()) == {"old.py", "model.py", "0091_new.py"}
    assert git("status", "--porcelain").stdout == ""


def test_a_failed_add_stops_before_the_commit(monkeypatch):
    calls = []

    def sh(cmd, *a, **k):
        calls.append(cmd)
        rc = 128 if cmd[:2] == ["git", "add"] else 0
        return runner.subprocess.CompletedProcess(cmd, rc, "", "fatal: pathspec 'x' did not match any files" if rc else "")
    monkeypatch.setattr(runner, "sh", sh)
    with pytest.raises(runner.RunnerError, match="did not match"):
        runner.Effects(CFG).commit_push(".", "b", ["x"], "m")
    assert not any(c[:2] == ["git", "commit"] for c in calls)


def test_a_commit_that_leaves_its_files_out_is_not_pushed(monkeypatch):
    calls = []

    def sh(cmd, *a, **k):
        calls.append(cmd)
        out = " M core/models/user.py\n" if cmd[:2] == ["git", "status"] else "h1"
        return runner.subprocess.CompletedProcess(cmd, 0, out, "")
    monkeypatch.setattr(runner, "sh", sh)
    with pytest.raises(runner.RunnerError, match="إيداعٌ ناقص.*core/models/user.py"):
        runner.Effects(CFG).commit_push(".", "b", ["core/models/user.py"], "m")
    assert not any(c[:2] == ["git", "push"] for c in calls)


def test_a_failed_commit_keeps_the_diff_for_investigation(env):
    lp, lock = env
    _card(lp)

    class NoCommit(Fake):
        def diff(self, tree): return "الفرق قبل الإيداع"
        def commit_push(self, tree, branch, files, msg): raise runner.RunnerError("تعذّر الإيداع: ruff")

    runner.run_cycle(CFG, NoCommit(), lp, lock)
    assert (runner.FAIL_DIFFS / "W-20261104-901.diff").read_text(encoding="utf-8") == "الفرق قبل الإيداع"


def test_security_summary_fallen_with_a_cancelled_audit_is_not_sent_to_the_model(env):
    lp, lock = env
    _card(lp)
    fx = Fake()
    fx.ci, fx.failed = "red", ["pip-audit", "Security Summary", "pytest shard 6/8", "pytest — تغطية", runner.GATE_SUMMARY]
    fx.cancelled = {"pip-audit": "41", "pytest shard 6/8": "42"}
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_ci" and sorted(fx.reruns) == ["41", "42"] and fx.runs == 1


def test_parallel_hook_passes_need_several_baseline_retries(monkeypatch):
    _commits(monkeypatch, [(1, runner.BASELINE_UPDATED)] * 3 + [(0, "")])
    assert runner.Effects(CFG).commit_push(".", "b", ["a.yml"], "m") == "h1"


def test_baseline_retries_stop_at_the_limit(monkeypatch):
    _commits(monkeypatch, [(1, runner.BASELINE_UPDATED)] * (runner.BASELINE_TRIES + 1))
    with pytest.raises(runner.RunnerError, match="تعذّر الإيداع"):
        runner.Effects(CFG).commit_push(".", "b", ["a.yml"], "m")


def test_a_pdf_with_fallback_fonts_never_reaches_the_owner(env):
    lp, lock = env
    fx = Fake()
    fx.fallback = ["DejaVu-Sans"]
    text = _shown(lp, lock, fx)
    assert "خطوط احتياطية" in text and "جاهز للمعاينة" not in text
    assert not _state(lp).get("preview_seen")


def test_only_pdf_pages_are_checked_and_view_is_stripped(monkeypatch):
    seen = []
    monkeypatch.setattr(runner, "fetch_as", lambda a, p, base="": seen.append(p) or (404, b""))
    fx = runner.Effects(CFG)
    assert fx.pdf_fallback_fonts("/students/", "1") == [] and not seen
    assert fx.pdf_fallback_fonts("/q/1/pdf/view/", "1") == ["لم يُفحص: HTTP 404"] and seen == ["/q/1/pdf/"]


def test_unreadable_pdf_is_reported_not_passed(monkeypatch):
    monkeypatch.setattr(runner, "fetch_as", lambda a, p, base="": (200, b"not a pdf"))
    assert runner.Effects(CFG).pdf_fallback_fonts("/q/1/pdf/", "1")[0].startswith("لم يُفحص")


def test_real_owner_file_fonts_are_named_by_the_check(monkeypatch):
    import fitz
    doc = fitz.open()
    doc.new_page()
    monkeypatch.setattr(runner, "fetch_as", lambda a, p, base="": (200, doc.tobytes()))
    assert runner.Effects(CFG).pdf_fallback_fonts("/q/1/pdf/", "1") == []


def test_a_conflicted_pr_stops_waiting_for_the_queue_and_frees_its_slot(env):
    lp, lock = env
    _card(lp)
    fx = Fake()
    fx.merge_state, fx.conflicted = "OPEN", True
    closed = []
    fx.close_pr = lambda tree, pr: closed.append(pr)
    runner.run_cycle(CFG, fx, lp, lock)
    runner.run_cycle(CFG, fx, lp, lock)
    assert closed and _state(lp)["state"] == "closed" and "تعارض دمج" in runner.OWNER_QUEUE.read_text(encoding="utf-8")


def _attempt(cid, request, retry_of, lp):
    ledger.append_event("created", cid, {"problem": "x", "request_file": request, "retry_of": retry_of}, lp)


def test_a_retry_finds_every_earlier_attempt(env):
    lp, _ = env
    _attempt("W-1", "web-1", "", lp)
    _attempt("W-2", "web-2", "web-1", lp)
    assert runner.earlier_attempts({"id": "W-3", "retry_of": "web-2"}, lp) == ["W-2", "W-1"]


def test_a_card_without_retry_has_no_earlier_attempt(env):
    lp, _ = env
    _attempt("W-1", "web-1", "", lp)
    assert runner.earlier_attempts({"id": "W-2", "retry_of": ""}, lp) == []


def test_a_retry_loop_in_the_ledger_ends(env):
    lp, _ = env
    _attempt("W-1", "web-1", "web-2", lp)
    _attempt("W-2", "web-2", "web-1", lp)
    assert runner.earlier_attempts({"id": "W-3", "retry_of": "web-1"}, lp) == ["W-1", "W-2"]


def _running(cid, files=(), **extra):
    return {"id": cid, "state": "in_progress", "scope_files": list(files), "runner_resume": {"head": "h1"}, **extra}


def test_card_shown_to_owner_does_not_hold_a_slot():
    assert runner.awaiting_owner(_running("a", approval="معاينة", preview_seen="h1"))
    assert not runner.awaiting_owner(_running("a", approval="معاينة", preview_seen="old"))
    assert not runner.awaiting_owner(_running("a", approval="معاينة", preview_seen="h1", preview_approved=True))
    assert not runner.awaiting_owner(_running("a", approval="مباشر"))


def test_card_held_for_diff_reading_does_not_hold_a_slot():
    assert runner.awaiting_owner(_running("a", merge_hold_told="h1"))
    assert not runner.awaiting_owner(_running("a", merge_hold_told="h1", merge_released="h1"))


def test_shared_file_clashes_even_with_a_card_awaiting_owner():
    waiting = _running("a", ["x.py"], approval="معاينة", preview_seen="h1")
    assert runner.clashes({"scope_files": ["x.py"]}, [waiting])
    assert not runner.clashes({"scope_files": ["y.py"]}, [waiting])


def test_unknown_scope_runs_alone_among_working_cards():
    working = _running("a", ["x.py"])
    assert runner.clashes({"scope_files": []}, [working])
    assert runner.clashes({"scope_files": ["y.py"]}, [_running("b")])
    assert not runner.clashes({"scope_files": []}, [])


def test_unknown_scope_card_awaiting_owner_blocks_nothing():
    waiting = _running("a", approval="معاينة", preview_seen="h1")
    assert not runner.clashes({"scope_files": ["y.py"]}, [waiting])
    assert not runner.clashes({"scope_files": []}, [waiting])


# ── القائمة: بطاقتان لا تلمسانها معًا (W-20261130-014 أُغلقت بعد اعتماد المالك بتعارضٍ فيها، 2026-12-01) ──
def _menu_toucher(**extra):
    other = _running("a", ["clinic/views.py"], approval="معاينة", preview_seen="h1", **extra)
    other["runner_resume"]["files"] = ["clinic/views.py", runner.MENU_FILE]
    return other


def test_a_page_card_waits_for_a_card_that_touched_the_menu_even_while_shown_to_owner():
    page_card = {"scope_files": ["clinic/urls.py"], "scope_page": "/clinic/statistics/"}
    assert runner.clashes(page_card, [_menu_toucher()])


def test_a_card_declaring_the_menu_or_no_scope_waits_too():
    assert runner.clashes({"scope_files": [runner.MENU_FILE]}, [_menu_toucher()])
    assert runner.clashes({"scope_files": []}, [_menu_toucher()])


def test_a_card_without_page_or_menu_runs_beside_the_menu_card():
    assert not runner.clashes({"scope_files": ["clinic/supplies.py"]}, [_menu_toucher()])


def test_a_page_card_runs_beside_a_card_that_left_the_menu_alone():
    other = _running("a", ["clinic/views.py"], approval="معاينة", preview_seen="h1")
    other["runner_resume"]["files"] = ["clinic/views.py"]
    assert not runner.clashes({"scope_files": ["clinic/urls.py"], "scope_page": "/clinic/x/"}, [other])


def test_a_declared_menu_counts_before_its_files_are_known():
    other = _running("a", ["clinic/dashboard.html", runner.MENU_FILE])
    assert runner.clashes({"scope_files": ["clinic/urls.py"], "scope_page": "/clinic/x/"}, [other])


# ── حقلُ الصفحة وصفٌ لا مسار: W-20261204-006 و007 انتظرتا بطاقةَ الخطط من 08:10 بلا ملفٍّ مشترك (2026-12-04) ──
CI_CARD = {"scope_files": [".github/workflows/quality-gate.yml", "tests/test_ci_axe_apt_cache.py"],
           "scope_page": "بوابة الجودة في CI (quality-gate.yml)", "runner_checks": ["tests_in_diff", "scope_only", "no_migrations"]}
ROADMAP_CARD = {"scope_files": ["roadmap/migrations/0112_sync.py", "tests/test_roadmap_sync_migration.py"],
                "scope_page": "/roadmap/", "runner_checks": ["tests_in_diff", "scope_only"]}


def test_a_bounded_card_that_cannot_add_a_route_runs_beside_the_menu_card():
    assert not runner.menu_bound(CI_CARD) and not runner.clashes(CI_CARD, [_menu_toucher()])
    assert not runner.menu_bound(ROADMAP_CARD) and not runner.clashes(ROADMAP_CARD, [_menu_toucher()])


def test_a_page_card_still_waits_when_it_may_add_a_route_or_its_page_sits_in_an_app():
    def bound(**change):
        return runner.clashes({**ROADMAP_CARD, **change}, [_menu_toucher()])
    assert bound(runner_checks=["tests_in_diff"])  # بلا معيار النطاق: الملفّات المعلنة تلميحٌ فقد يضيف مسارًا
    assert bound(scope_files=[*ROADMAP_CARD["scope_files"], "shschool/urls.py"])  # urls.py معلنٌ ولو في مجلّدٍ مشترك
    assert bound(scope_files=[*ROADMAP_CARD["scope_files"], "core/api_urls.py"])  # menu_gap يفحص *urls.py لا urls.py وحده
    assert bound(scope_files=[*ROADMAP_CARD["scope_files"], "roadmap/views.py"])  # تطبيقٌ معلن: urls.py فيه داخل النطاق
    assert bound(scope_files=["roadmap/tests/test_x.py"])  # ملفّ اختبارٍ داخل التطبيق يفتح مجالَه كلَّه
    assert bound(scope_page="/roadmap/items/?x=1")  # صفحةٌ داخل تطبيق: قد يطلب menu_sibling_gap رابطَها
    assert bound(scope_files=[*ROADMAP_CARD["scope_files"], runner.MENU_FILE])


def test_templates_or_shared_files_alone_cannot_add_a_route():
    card = {**ROADMAP_CARD, "scope_files": ["templates/roadmap/board.html", "core/permissions.py", "static/css/x.css"]}
    assert not runner.menu_bound(card)


def test_pr_files_accumulate_across_commits():
    r = {"files": ["b.py"]}
    runner.note_files(r, ["a.py", "b.py"])
    assert r["files"] == ["a.py", "b.py"]


def test_opened_pr_records_its_files(env):
    lp, lock = env
    _card(lp)
    runner.run_cycle(CFG, Fake(files=("a.py", runner.MENU_FILE)), lp, lock)
    opened = next(e["data"]["runner_resume"] for e in ledger.load_events(lp) if (e.get("data") or {}).get("pr"))
    assert opened["files"] == sorted(["a.py", runner.MENU_FILE])


class VisualRed(Fake):
    """فحصُ اللقطات أحمرُ بفرق صفحات؛ وبعد الوسم يخضرّ."""

    def __init__(self, log="E   mobile/light/a--b.png: 0.838%\nE   desktop/light/a--b.png: 0.317%"):
        super().__init__()
        self.ci, self.log, self.marked = "red", log, 0

    def failed_names(self, tree, pr): return ["لقطات الهويّة — حتميّةٌ ومقارنة"]
    def infra_runs(self, tree, pr): return {}
    def ci_log(self, tree, pr): return self.log
    def mark_visual(self, tree, pr): self.marked += 1


def test_visual_diff_on_a_preview_card_is_labelled_and_named_not_repaired(env):
    lp, lock = env
    _preview_card(lp)
    fx = VisualRed()
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_ci"
    assert fx.marked == 1 and fx.runs == 1
    assert "mobile/light/a--b.png" in fx.pr_bodies[-1] and "mobile/light/a--b.png" in _queue()


def test_visual_diff_is_marked_once_per_head_then_goes_to_the_model(env):
    lp, lock = env
    _preview_card(lp)
    fx = VisualRed()
    runner.run_cycle(CFG, fx, lp, lock)
    runner.run_cycle(CFG, fx, lp, lock)
    assert fx.marked == 1 and fx.runs >= 2


def test_a_failure_without_page_diffs_is_not_labelled(env):
    lp, lock = env
    _preview_card(lp)
    fx = VisualRed(log="E   determinism failed")
    runner.run_cycle(CFG, fx, lp, lock)
    assert fx.marked == 0 and fx.runs >= 2


def test_a_direct_card_is_never_labelled(env):
    lp, lock = env
    _card(lp)
    fx = VisualRed()
    runner.run_cycle(CFG, fx, lp, lock)
    assert fx.marked == 0


def test_added_lines_reads_zero_context_hunks():
    assert runner.added_lines("@@ -3,0 +4,2 @@ x" + chr(10) + "@@ -9 +12 @@") == {4, 5, 12}


def test_new_mypy_errors_prefers_added_lines_then_the_whole_file():
    out = chr(10).join(["a/b.py:4: error: new  [x]", "a/b.py:9: error: old  [x]", "c.py:4: error: other  [x]"])
    assert runner.new_mypy_errors(out, {"a/b.py": {4}}) == ["a/b.py:4: error: new  [x]"]
    assert len(runner.new_mypy_errors(out, {"a/b.py": {50}})) == 2


def test_fewer_mypy_errors_is_not_the_same_failure_twice():
    one = runner.failure_fingerprint("✘ mypy ratchet: فشل" + chr(10) + "    زاد: b/s.py: 17 → 19")
    two = runner.failure_fingerprint("✘ mypy ratchet: فشل" + chr(10) + "    زاد: b/s.py: 17 → 18")
    assert one != two and one == runner.failure_fingerprint("✘ mypy ratchet: فشل" + chr(10) + "    زاد: b/s.py: 17 → 19")


def _on_preview(lp, cid, tree="/t"):
    _preview_card(lp, cid)
    ledger.append_event("update", cid, {"runner_resume": {"pr": 1, "branch": "b", "head": "h1", "tree": tree, "spent": 0}}, lp)
    return ledger.reduce_state(ledger.load_events(lp))[cid]


def test_busy_8500_gives_the_card_a_slot_and_shows_it_there(env):
    lp, _ = env
    card = _on_preview(lp, "W-20261104-902")
    fx = Fake()
    fx.pinned = "/other"
    assert runner.preview_step(card, fx, lp, "/t", "h1", 1) == "waiting_preview"
    got = ledger.reduce_state(ledger.load_events(lp))["W-20261104-902"]
    assert fx.slots == [8601] and got["preview_slot_port"] == 8601 and got["preview_seen"] == "h1"
    assert got["preview_info"]["url"].startswith("http://localhost:8601/") and fx.target == 0


def test_free_8500_is_used_before_any_slot(env):
    lp, _ = env
    card = _on_preview(lp, "W-20261104-902")
    fx = Fake()
    runner.preview_step(card, fx, lp, "/t", "h1", 1)
    assert fx.pins == ["/t"] and not getattr(fx, "slots", [])


def test_all_slots_busy_keeps_the_card_waiting(env):
    lp, _ = env
    for n, port in (("903", 8601), ("904", 8602)):
        _preview_card(lp, "W-20261104-" + n)
        ledger.append_event("update", "W-20261104-" + n, {"preview_slot_port": port}, lp)
    card = _on_preview(lp, "W-20261104-902")
    fx = Fake()
    fx.pinned = "/other"
    assert runner.preview_step(card, fx, lp, "/t", "h1", 1) == "waiting_preview"
    assert not getattr(fx, "slots", [])


def test_failed_slot_is_reported_once_per_head(env):
    lp, _ = env
    card = _on_preview(lp, "W-20261104-902")
    fx = Fake()
    fx.pinned, fx.slot_ok = "/other", False
    runner.preview_step(card, fx, lp, "/t", "h1", 1)
    card = ledger.reduce_state(ledger.load_events(lp))["W-20261104-902"]
    runner.preview_step(card, fx, lp, "/t", "h1", 1)
    assert len(fx.slots) == 1


def test_a_decided_card_frees_its_slot(env):
    lp, _ = env
    _on_preview(lp, "W-20261104-902")
    ledger.append_event("update", "W-20261104-902", {"preview_slot_port": 8601, "preview_approved": True}, lp)
    fx = Fake()
    runner.preview_cycle(CFG, fx, lp)
    assert fx.downs == [8601] and ledger.reduce_state(ledger.load_events(lp))["W-20261104-902"]["preview_slot_port"] == 0
    assert runner.free_slot(lp) == 8601


def test_a_slot_that_fell_is_claimed_again_and_reseeded(env):
    lp, _ = env
    _on_preview(lp, "W-20261104-902")
    ledger.append_event("update", "W-20261104-902", {"preview_slot_port": 8601, "preview_seen": "h1"}, lp)
    card = ledger.reduce_state(ledger.load_events(lp))["W-20261104-902"]
    fx = Fake()
    fx.pinned, fx.slot_live = "/other", False
    runner.preview_step(card, fx, lp, "/t", "h1", 1)
    got = ledger.reduce_state(ledger.load_events(lp))["W-20261104-902"]
    assert fx.slots == [8601] and got["preview_slot_port"] == 8601 and got["preview_seen"] == "h1"


def test_a_different_mypy_error_with_the_same_count_is_not_a_repeat():
    head = "✘ mypy ratchet: فشل" + chr(10) + "    زاد: b/s.py: 0 → 1" + chr(10)
    one = runner.failure_fingerprint(head + 'b/s.py:166: error: Argument 1 has incompatible type "F"  [arg-type]')
    two = runner.failure_fingerprint(head + 'b/s.py:166: error: Argument 1 has incompatible type "str"  [arg-type]')
    moved = runner.failure_fingerprint(head + 'b/s.py:170: error: Argument 1 has incompatible type "F"  [arg-type]')
    assert one != two and one == moved


URLS_DIFF = """+++ b/behavior/urls.py
+    path("daily/", views_daily.daily_report, name="daily"),
+    path(
+        "daily/export/pdf/",
+        views_daily.export_pdf,
+        name="daily_pdf",
+    ),
"""


def test_a_new_page_without_a_menu_link_goes_back_to_the_model():
    gap = runner.menu_gap("behavior/daily/?date=2026-11-07", URLS_DIFF, "{% url 'behavior:statistics' %}")
    assert len(gap) == 1 and runner.MENU_FILE in gap[0]
    assert runner.menu_gap("/behavior/daily/", URLS_DIFF, "{% url 'behavior:daily' %}") == []


def test_only_the_cards_own_new_page_needs_a_link():
    assert runner.menu_gap("behavior/statistics/", URLS_DIFF, "") == []  # صفحة قائمة: لا مسار مضاف لها
    detail = '+    path("student/<uuid:pk>/", v, name="student"),'
    assert runner.menu_gap("behavior/student/1/", detail, "") == []
    assert runner.menu_gap("", URLS_DIFF, "") == []


def test_menu_link_to_an_unnamespaced_route_counts_as_present():
    """W-20261114-007: صفحةُ asc_import في تطبيقٍ بلا نطاق، ورابطُها بـcan_open:"asc_import" فرفضه الفحصُ خمسَ جولاتٍ مرّتين."""
    diff = '+    path("smart-schedule/asc-import/", asc_import_page, name="asc_import"),'
    page = "teacher/smart-schedule/asc-import/"
    assert runner.menu_gap(page, diff, '{% if request.user|can_open:"asc_import" %}<a href="{% url "asc_import" %}">') == []
    assert runner.menu_gap(page, diff, "{% url 'operations:asc_import' %}") == []
    assert runner.menu_gap(page, diff, "{% url 'other_page' %}")


def test_the_menu_file_is_inside_any_declared_scope():
    card = {"runner_checks": ["scope_only"], "scope_files": ["app/views.py"]}
    assert runner.criteria_failures(card, ["app/views.py", runner.MENU_FILE]) == []


def test_an_advisory_red_alone_does_not_send_the_card_to_repair(env):
    lp, _ = env
    card = _on_preview(lp, "W-20261104-902")
    fx = Fake()
    fx.ci, fx.failed = "red", ["روابطُ المسارات الجديدة — استشاري", runner.APPROVAL_CHECK]
    assert runner.finish(card, CFG, fx, lp, "/t", "b", "h1", 1) == "waiting_preview"


def test_brief_names_the_synthetic_number_ranges():
    assert "2900000000x" in runner.brief({"id": "W-1", "accept": ["x"]}, [])


def test_new_files_are_visible_and_formatted_before_the_checks(monkeypatch):
    import flow_pump as fp

    calls, docker = [], []
    monkeypatch.setattr(runner, "sh", lambda cmd, cwd=None, *a: calls.append(cmd) or __import__("types").SimpleNamespace(stdout=" A new.py" + chr(10), stderr="", returncode=0))
    monkeypatch.setattr(fp, "_image_present", lambda d: True)
    monkeypatch.setattr(fp, "_docker", lambda cmd, t: docker.append(cmd) or (0, ""))
    monkeypatch.setattr(runner.Path, "is_file", lambda self: True)
    runner.Effects(CFG).prepare_for_checks("/t")
    assert calls[0] == ["git", "add", "-N", "--", "."]
    assert [c[c.index("ruff") + 1] for c in docker] == ["check", "format"] and all(c[-1] == "new.py" for c in docker)


def test_an_advisory_red_does_not_hold_an_approved_card_from_merging(env, monkeypatch):
    lp, _ = env
    card = _on_preview(lp, "W-20261104-902")
    card["preview_approved"] = True
    fx = Fake()
    fx.ci, fx.failed = "red", ["روابطُ المسارات الجديدة — استشاري"]
    monkeypatch.setattr(runner, "pr_body", lambda c, h: fx.pr_body_of("/t", 1))
    assert runner.finish(card, CFG, fx, lp, "/t", "b", "h1", 1) != "waiting_ci"


def test_scope_covers_the_declared_app_but_not_shared_code():
    card = {"runner_checks": ["scope_only"], "scope_files": ["behavior/views.py", "templates/behavior/s.html", "core/print_policy.py"]}
    ok = ["behavior/selectors.py", "behavior/urls.py", "templates/behavior/partials/rows.html"]
    assert runner.criteria_failures(card, ok) == []
    for bad in ("behavior/models.py", "behavior/migrations/0002_x.py", "core/permissions.py", "clinic/views.py", "templates/clinic/a.html", "scripts/x.py"):
        assert bad in runner.criteria_failures(card, [bad])[0], bad


def test_mypy_drops_are_recorded_without_a_model_round(tmp_path):
    (tmp_path / "tests").mkdir()
    base = tmp_path / "tests" / "mypy_ratchet_baseline.json"
    base.write_text('{"files": {"a/x.py": 3, "b/y.py": 2, "c/z.py": 5}, "total": 10}', encoding="utf-8")
    log = "✘ mypy ratchet: فشل" + chr(10) + "    نقص ولم يُسجَّل (python -m tests.mypy_ratchet --update): a/x.py: 3 → 2" + chr(10)
    log += "    نقص ولم يُسجَّل (python -m tests.mypy_ratchet --update): b/y.py: 2 → 0" + chr(10)
    assert runner.record_mypy_drops(str(tmp_path), log)
    got = __import__("json").loads(base.read_text(encoding="utf-8"))
    assert got == {"files": {"a/x.py": 2, "c/z.py": 5}, "total": 7}
    assert not runner.record_mypy_drops(str(tmp_path), "لا شيء")


BEHAVIOR_URLS = """app_name = "behavior"
urlpatterns = [
    path("statistics/", views.behavior_statistics, name="statistics"),
    path("daily/", views_daily.daily_report, name="daily_report"),
    path("student/<uuid:pk>/", views.student, name="student"),
]
"""
MENUS = """<div class="sd-menu" id="m-sa"><a href="{% url 'behavior:daily_report' %}">x</a></div>
<div class="sd-menu" id="m-sw"><a href="{% url 'behavior:statistics' %}">x</a></div>
<div class="sd-menu" id="m-staff"><a href="{% url 'staff_list' %}">x</a></div>
"""


def test_an_existing_page_is_linked_in_every_menu_of_its_app():
    gap = runner.menu_sibling_gap("behavior/statistics/?month=2026-10", BEHAVIOR_URLS, MENUS)
    assert len(gap) == 1 and "m-sa" in gap[0] and "m-sw" not in gap[0] and "m-staff" not in gap[0]
    fixed = MENUS.replace("behavior:daily_report' %}\">x</a>", "behavior:daily_report' %}\">x</a>{% url 'behavior:statistics' %}")
    assert runner.menu_sibling_gap("behavior/statistics/", BEHAVIOR_URLS, fixed) == []


def test_sibling_rule_skips_the_personal_user_menu_and_names_the_snippet():
    link = "{% url " + chr(39) + "behavior:daily_report" + chr(39) + " %}"
    user = '<div class="sd-menu" id="m-user"><a href="' + link + '">x</a></div>' + chr(10)
    gap = runner.menu_sibling_gap("behavior/statistics/", BEHAVIOR_URLS, MENUS + user)
    assert len(gap) == 1 and "m-user" not in gap[0] and "m-sa" in gap[0]
    assert "can_open" in gap[0] and "behavior:statistics" in gap[0]
    assert runner.menu_sibling_gap("behavior/statistics/", BEHAVIOR_URLS, user) == []


def test_sibling_gap_names_the_line_inside_the_menu_and_the_link_that_does_not_count():
    """W-20261130-006: الرابط في الشريط العلويّ جعل المنفّذ يعدّ المطلوب موجوداً؛ الرسالة تسمّي سطر القائمة وسطر الرابط الخارج عنها."""
    top = "<nav>" + chr(10) + "<a href=" + chr(34) + "{% url 'behavior:statistics' %}" + chr(34) + ">x</a>" + chr(10) + "</nav>" + chr(10)
    menus = top + MENUS.replace("{% url 'behavior:statistics' %}", "{% url 'behavior:other' %}")
    gap = runner.menu_sibling_gap("behavior/statistics/", BEHAVIOR_URLS, menus)
    assert len(gap) == 1 and "m-sa (آخر رابط behavior فيها عند السطر 4)" in gap[0] and "m-sw (آخر رابط behavior فيها عند السطر 5)" in gap[0]
    assert "الرابط الموجود عند السطر 2 خارج هذه القوائم" in gap[0]
    assert "خارج هذه القوائم" not in runner.menu_sibling_gap("behavior/statistics/", BEHAVIOR_URLS, menus.replace(top, ""))[0]


def test_sibling_rule_skips_detail_pages_and_unknown_apps():
    assert runner.menu_sibling_gap("behavior/student/1/", BEHAVIOR_URLS, MENUS) == []
    assert runner.menu_sibling_gap("behavior/statistics/", "", MENUS) == []
    assert runner.menu_sibling_gap("", BEHAVIOR_URLS, MENUS) == []


def test_docker_down_mid_card_requeues_instead_of_closing(monkeypatch):
    fx = runner.Effects(CFG)
    monkeypatch.setattr(fx, "changed", lambda tree: ["a.py"])
    monkeypatch.setattr(runner.Path, "is_file", lambda self: True)

    def down(*a, **k):
        raise runner.EnvDown("docker متوقّف")

    monkeypatch.setattr(fx, "preflight", down)
    with pytest.raises(runner.EnvDown):
        fx.autoformat("/t")


def test_a_lock_left_by_a_dead_process_is_taken_over(tmp_path):
    lock = tmp_path / "runner.lock"
    lock.write_text("21892", encoding="utf-8")
    assert not runner.acquire_lock(lock, alive=lambda pid: True)  # صاحبُه حيّ: يُنتظر
    assert runner.acquire_lock(lock, alive=lambda pid: False)  # صاحبُه ميّت: يؤخذ فورًا
    assert lock.read_text(encoding="utf-8") == str(runner.os.getpid())


def test_an_orphaned_build_goes_back_to_the_queue_but_an_open_request_does_not(env):
    lp, _ = env
    for cid in ("W-20261107-990", "W-20261107-991"):
        ledger.append_event("created", cid, {"problem": "x"}, lp)
        ledger.append_event("state", cid, {"state": "in_progress", "by": "runner", "held_by": "runner"}, lp)
    ledger.append_event("update", "W-20261107-991", {"runner_resume": {"pr": 1, "tree": "/t"}}, lp)
    assert runner.requeue_orphans(lp) == ["W-20261107-990"]
    assert _state(lp, "W-20261107-990")["state"] == "routed"
    assert _state(lp, "W-20261107-991")["state"] == "in_progress"


def test_brief_warns_about_the_guards_that_keep_failing_cards(monkeypatch):
    import types

    src = "MAX_LINES = 60" + chr(10) + "MAX_ORM = 5" + chr(10)
    monkeypatch.setattr(runner, "sh", lambda *a, **k: types.SimpleNamespace(stdout=src, stderr="", returncode=0))
    text = runner.brief({"id": "W-1", "accept": ["x"]}, [])
    assert "≤ 60 سطرًا" in text and "pin_clock" in text and "mypy" in text


def _slot_card(lp, cid, port, since):
    ledger.append_event("created", cid, {"problem": "x"}, lp)
    ledger.append_event("state", cid, {"state": "in_progress", "by": "runner"}, lp)
    ledger.append_event("update", cid, {"preview_slot_port": port, "preview_slot_since": since, "runner_resume": {"head": "h1", "tree": "/t"}}, lp)


def test_sweep_closes_orphan_slots_and_idle_ones_but_keeps_a_fresh_one(env):
    lp, _ = env
    now = 1_000_000
    _slot_card(lp, "W-20261107-980", 8601, now - 60)  # حيّة وحديثة
    _slot_card(lp, "W-20261107-981", 8602, now - runner.PREVIEW_PIN_MINUTES * 60 - 1)  # خاملة
    fx = Fake()
    fx.projects = [8601, 8602, 8603]  # 8603 بلا بطاقة: يتيمة
    items = ledger.reduce_state(ledger.load_events(lp))
    assert runner.sweep_slots(fx, items, lp, now=now) == [8602, 8603]
    assert sorted(fx.downs) == [8602, 8603]
    idle = ledger.reduce_state(ledger.load_events(lp))["W-20261107-981"]
    assert idle["preview_slot_port"] == 0 and idle["preview_idle_closed"] == "h1"


def test_a_slot_that_failed_to_start_is_torn_down(env):
    lp, _ = env
    card = _on_preview(lp, "W-20261104-903")
    fx = Fake()
    fx.slot_ok = False
    assert runner.claim_slot(card, fx, lp, "/t", "h1") == 0
    assert fx.downs == [runner.PREVIEW_SLOTS[0]]



def test_sweep_containers_closes_finished_old_and_idle_stacks_but_keeps_resident(env):
    lp, _ = env
    ledger.append_event("created", "W-20261107-022", {"problem": "x"}, lp)
    ledger.append_event("state", "W-20261107-022", {"state": "closed", "by": "runner"}, lp)
    ledger.append_event("created", "W-20261107-023", {"problem": "x"}, lp)
    ledger.append_event("state", "W-20261107-023", {"state": "in_progress", "by": "runner"}, lp)
    fx = Fake()
    fx.boxes = [
        {"name": "runner-runner-w-20261107-022-x-pg", "project": "", "age": 60},  # بطاقتُها أُغلقت
        {"name": "runner-runner-w-20261107-023-x", "project": "", "age": 60},  # حيّة وحديثة
        {"name": "runner-runner-w-20261107-024-x", "project": "", "age": runner.RUNNER_CONTAINER_TTL_S + 1},  # قديمة
        {"name": "schoolos-t1-web-1", "project": "schoolos-t1", "age": runner.SESSION_STACK_TTL_S + 1},
        {"name": "schoolos-t1-worker-1", "project": "schoolos-t1", "age": runner.SESSION_STACK_TTL_S + 1},
        {"name": "schoolos-t2-web-1", "project": "schoolos-t2", "age": 60},  # جلسةٌ حديثة
        {"name": "schoolos-main-preview-a-web-1", "project": "schoolos-main-preview-a", "age": 10**7},  # مقيمة
        {"name": "shschool-dev-web", "project": "shschool-dev", "age": 10**7},  # ليست لنا
    ]
    items = ledger.reduce_state(ledger.load_events(lp))
    closed = runner.sweep_containers(fx, items)
    assert fx.rm_boxes == ["runner-runner-w-20261107-022-x-pg", "runner-runner-w-20261107-024-x"]
    assert fx.downed == ["schoolos-t1"]
    assert closed == [*fx.rm_boxes, "schoolos-t1"]



def test_legal_flag_from_field_check_or_regulatory_words():
    assert runner.legal_flagged({"legal": True})
    assert runner.legal_flagged({"runner_checks": ["legal_source"]})
    assert runner.legal_flagged({"problem": "إجراء المخالفة بحسب سلّم المخالفات"})
    assert not runner.legal_flagged({"problem": "لون زر الحفظ", "impact": "تحسين", "accept": ["الاتجاه سليم"]})


def test_legal_gap_requires_marker_and_a_citation_that_exists_in_the_source(tmp_path):
    src = tmp_path / "AAdocs" / "x.md"
    src.parent.mkdir()
    src.write_text("مادة 5.3 منسق شؤون الطلبة", encoding="utf-8")
    ok = '"""[LEGAL] عتبة الإحالة.\nالمصدر: AAdocs/x.md م5.3"""'
    assert runner.legal_gap(ok, str(tmp_path)) == []
    assert "[LEGAL]" in runner.legal_gap("def f(): pass", str(tmp_path))[0]
    assert "لا إسناد" in runner.legal_gap("[LEGAL] بلا مصدر", str(tmp_path))[0]
    assert "غير موجود" in runner.legal_gap("[LEGAL]\nالمصدر: AAdocs/none.md م1", str(tmp_path))[0]
    assert "غير وارد" in runner.legal_gap("[LEGAL]\nالمصدر: AAdocs/x.md م9.9", str(tmp_path))[0]


def test_brief_asks_to_read_the_source_for_a_legal_card():
    card = {"id": "W-1", "problem": "سلّم المخالفات", "req_type": "", "accept": ["a"]}
    assert "مصدر الحقيقة" in runner.brief(card, [])
    assert "مصدر الحقيقة" not in runner.brief({"id": "W-2", "problem": "لون زر", "req_type": "", "accept": ["a"]}, [])


def test_fail_kind_classifies_the_closing_reason_into_a_fixed_family():
    assert runner.fail_kind("فشل النموذج بعد السلّم الكامل: x") == "نموذج"
    assert runner.fail_kind("لم يُحدث النموذجُ أيَّ تغيير بعد السلّم الكامل؛ أوّلُ جوابه: x") == "بلا_تغيير"
    assert runner.fail_kind("فحوصُ CI حمراء على الطلب 5") == "ci"
    assert runner.fail_kind("تعذّر الدفع: behind") == "إيداع"
    assert runner.fail_kind("شيءٌ آخر") == "أخرى"


def test_pick_waits_for_published_dependencies(env):
    """بطاقةٌ تعتمد على أخرى لا تُلتقط قبل أن تُنشر الأخرى (002 إلى 009، 2026-11-09)."""
    lp, _ = env
    _card(lp, "W-20261104-901", state="in_progress")
    _card(lp, "W-20261104-902")
    ledger.append_event("update", "W-20261104-902", {"depends_on": ["W-20261104-901"]}, lp)
    items = ledger.reduce_state(ledger.load_events(lp))
    assert runner.unmet_deps(items["W-20261104-902"], items) == ["W-20261104-901"]
    assert runner.pick_card(items, CFG) is None
    ledger.append_event("state", "W-20261104-901", {"state": "published"}, lp)
    items = ledger.reduce_state(ledger.load_events(lp))
    assert runner.pick_card(items, CFG)["id"] == "W-20261104-902"


def test_waiting_reason_is_written_once_per_stage(env):
    lp, _ = env
    _card(lp, "W-20261104-901", state="in_progress")
    card = _state(lp)
    runner.note_waiting(card, "waiting_ci", lp, now=lambda: 50)
    card = _state(lp)
    assert card["waiting"] == {"stage": "waiting_ci", "text": runner.WAIT_TEXT["waiting_ci"], "since": 50}
    runner.note_waiting(card, "waiting_ci", lp, now=lambda: 90)  # لا يُصفَّر الزمنُ والمرحلةُ ثابتة
    assert _state(lp)["waiting"]["since"] == 50


def test_reopen_resumes_a_closed_card_on_its_open_pr(env):
    """بطاقةٌ أُغلقت وطلبها مفتوح تعود إلى الفحوص على الطلب نفسه بلا بناءٍ جديد (013، 2026-11-09)."""
    lp, _ = env
    _card(lp, "W-20261104-901", state="in_progress")
    rr = {"pr": 9, "branch": "claude/x", "head": "abc", "tree": "/t", "ci_fixes": 2, "spent": 1.0}
    ledger.append_event("update", "W-20261104-901", {"runner_resume": rr}, lp)
    ledger.append_event("update", "W-20261104-901", {"runner_resume": None}, lp)
    ledger.append_event("state", "W-20261104-901", {"state": "closed"}, lp)
    fx, restored = Fake(), []
    fx.merge_state, fx.main_head = "OPEN", "abc"  # الفرعُ يحوي main أصلًا: الرأسُ نفسُه
    fx.restore_tree = lambda branch, tree: restored.append((branch, tree))
    ok, _ = runner.reopen_card("W-20261104-901", fx, lp)
    card = _state(lp)
    assert ok and restored == [("claude/x", "/t")] and card["state"] == "in_progress"
    assert card["runner_resume"]["pr"] == 9 and "ci_fixes" not in card["runner_resume"] and card["runner_resume"]["spent"] == 1.0


def test_reopen_drops_the_stale_merge_wait_clock(env):
    """أُغلقت وهي تنتظر الطابور: الاستئنافُ يعود إلى الفحوص لا إلى مهلةٍ انقضت أمس (002، 2026-11-16)."""
    lp, _ = env
    _card(lp, "W-20261104-901", state="in_progress")
    rr = {"pr": 9, "branch": "claude/x", "head": "abc", "tree": "/t", "good": "g", "stage": "merged_wait", "merged_wait_since": 1.0}
    ledger.append_event("update", "W-20261104-901", {"runner_resume": rr}, lp)
    ledger.append_event("update", "W-20261104-901", {"runner_resume": None}, lp)
    ledger.append_event("state", "W-20261104-901", {"state": "closed"}, lp)
    fx = Fake()
    fx.merge_state, fx.main_head = "OPEN", "abc"  # رأسٌ لم يتغيّر فيبقى good
    fx.restore_tree = lambda branch, tree: None
    assert runner.reopen_card("W-20261104-901", fx, lp)[0]
    assert _state(lp)["runner_resume"] == {"pr": 9, "branch": "claude/x", "head": "abc", "tree": "/t", "good": "g"}


def test_reopen_refuses_an_unrecorded_pr_and_adopts_a_merged_one(env):
    """طلبٌ دُمج بعد إغلاق بطاقته (W-20261204-002، #1595): تُسجَّل مدموجةً بـcommit الدمج ثمّ منشورةً حين يحمله الإنتاج."""
    lp, _ = env
    _card(lp, "W-20261104-901", state="closed")
    assert not runner.reopen_card("W-20261104-901", Fake(), lp)[0]  # لا طلبَ مسجَّلاً
    ledger.append_event("update", "W-20261104-901", {"runner_resume": {"pr": 9, "branch": "b", "tree": "/t"}}, lp)
    ledger.append_event("update", "W-20261104-901", {"runner_resume": None, "runner_hold": True}, lp)
    fx, restored = Fake(), []
    fx.restore_tree = lambda branch, tree: restored.append(branch)
    ok, text = runner.reopen_card("W-20261104-901", fx, lp)  # Fake: MERGED وcommit الدمج oid1
    card = _state(lp)
    assert ok and "مدموج" in text and restored == []  # لا شجرةَ ولا فحوص
    assert card["state"] == "merged" and not card.get("runner_hold") and not card.get("runner_resume")
    merge = [e for e in ledger.load_events(lp) if e["kind"] == "state" and e["data"].get("merge_commit")]
    assert merge[-1]["data"]["merge_commit"] == "oid1"
    fx.contains = lambda tree, oid, prod: oid == "oid1"
    assert runner.settle_late_deploys(fx, lp) == ["W-20261104-901"] and _state(lp)["state"] == "published"
    assert not runner.reopen_card("W-20261104-901", fx, lp)[0]  # لم تعد مغلقة


def _closed_with_pr(lp, cid, pr, **extra):
    _card(lp, cid, state="in_progress")
    ledger.append_event("update", cid, {"runner_resume": {"pr": pr, "branch": "b", "tree": "/t"}}, lp)
    ledger.append_event("update", cid, {"runner_resume": None, "runner_hold": True, **extra}, lp)
    ledger.append_event("state", cid, {"state": "closed"}, lp)


def _merge_events(lp, cid="W-20261104-901"):
    return [e for e in ledger.load_events(lp) if e["id"] == cid and e["kind"] == "state" and e["data"].get("merge_commit")]


def test_a_closed_card_whose_pr_merged_later_is_adopted_and_published_by_the_cycle(env):
    """W-20261208-005: أغلقها المشغّل بعطل CI ودمج المالكُ #1633 بعد ساعتين، فبقيت «تحتاج قرارك» وعملُها منشور.
    الدورةُ تتبنّاها «مدموجة» بـcommit الدمج ثمّ «منشورة» حين يحمله الإنتاج، بلا شجرةٍ ولا فحوص، ومرّةً واحدة."""
    lp, lock = env
    _closed_with_pr(lp, "W-20261104-901", 9)
    fx = Fake()
    fx.merged_prs = {9: "oid1"}
    fx.contains = lambda tree, oid, prod: oid == "oid1"  # في main وفي الإنتاج
    runner.run_cycle(CFG, fx, lp, lock)
    card = _state(lp)
    assert card["state"] == "published" and not card.get("runner_hold") and not card.get("runner_resume")
    assert [m["data"]["merge_commit"] for m in _merge_events(lp)] == ["oid1"]
    notes = [e["data"]["text"] for e in ledger.load_events(lp) if e["kind"] == "note"]
    assert any(t.startswith("[مشغّل] الطلب 9 دُمج") for t in notes)
    runner.run_cycle(CFG, fx, lp, lock)
    assert len(_merge_events(lp)) == 1 and fx.runs == 0


def test_the_sweep_leaves_cancelled_cards_cards_closed_after_their_own_merge_and_unmerged_prs(env):
    """الملغاةُ بقرار المالك لا تُمسّ؛ والمغلقةُ بعد دمج المشغّل نفسِه (فشلُ الصحّة ثمّ التراجع) طلبُها MERGED
    ولم يُدمج بعد إغلاقها فلا تُقلب «منشورة»؛ وcommitُ دمجٍ ليس من سلالة main (#1619 بعد تغيّر التاريخ) لا يُتبنّى؛
    والمغلقةُ التي لم يُدمج طلبُها تبقى مغلقة."""
    lp, _ = env
    _closed_with_pr(lp, "W-20261104-901", 9, owner_cancelled="مكرّرة")
    _card(lp, "W-20261104-902", state="in_progress")
    ledger.append_event("update", "W-20261104-902", {"runner_resume": {"pr": 10, "branch": "b", "tree": "/t"}}, lp)
    ledger.append_event("state", "W-20261104-902", {"state": "merged", "merge_commit": "oid2"}, lp)
    ledger.append_event("update", "W-20261104-902", {"runner_resume": None, "runner_hold": True}, lp)
    ledger.append_event("state", "W-20261104-902", {"state": "closed"}, lp)
    _closed_with_pr(lp, "W-20261104-903", 11)
    _closed_with_pr(lp, "W-20261104-904", 12)
    fx = Fake()
    fx.merged_prs = {9: "oid1", 10: "oid2", 11: "old"}
    fx.contains = lambda tree, oid, prod: oid != "old"
    assert runner.adopt_merged_closed(fx, lp) == []
    assert all(_state(lp, c)["state"] == "closed" for c in ("W-20261104-901", "W-20261104-902", "W-20261104-903", "W-20261104-904"))


def test_the_sweep_makes_no_gh_call_without_a_closed_card_that_has_a_pr(env):
    lp, _ = env
    _card(lp, "W-20261104-901", state="closed")  # أُغلقت قبل أن يُفتح لها طلب
    fx = Fake()
    assert runner.adopt_merged_closed(fx, lp) == [] and not getattr(fx, "merged_scans", 0)


def test_recent_merged_reads_merge_commits_in_one_call_and_fails_closed(monkeypatch):
    """طلبٌ واحدٌ بقائمة المدموجة؛ وأيُّ عطلٍ في gh أو مخرجِه يعيد {} فلا يُتبنّى شيءٌ بظنّ."""
    calls = []

    def fake_sh(out):
        def _sh(cmd, cwd=None, **kw):
            calls.append(cmd)
            return types.SimpleNamespace(returncode=0 if out.startswith("[") else 1, stdout=out, stderr="")
        return _sh

    fx = runner.Effects(CFG)
    monkeypatch.setattr(runner, "sh", fake_sh('[{"number": 9, "mergeCommit": {"oid": "abc"}}, {"number": 10, "mergeCommit": null}]'))
    assert fx.recent_merged("/t") == {9: "abc"}
    assert calls[-1][:7] == ["gh", "pr", "list", "--state", "merged", "--base", "main"]
    for bad in ("", "خطأ في الشبكة", '{"message": "x"}'):
        monkeypatch.setattr(runner, "sh", fake_sh(bad))
        assert fx.recent_merged("/t") == {}


def test_decision_events_record_who_decided(env):
    """كلُّ اعتمادٍ ورفضٍ يحمل مصدرَه، فلا يبقى فاعلٌ مجهول (013، 2026-11-09)."""
    lp, lock = env
    _preview_card(lp)
    fx = Fake()
    runner.run_cycle(CFG, fx, lp, lock)
    runner.run_cycle(CFG, fx, lp, lock)
    assert runner.decide_preview("W-20261104-901", True, lpath=lp, via="mizan ip=127.0.0.1 ua=Chrome")[0]
    notes = [e for e in ledger.load_events(lp) if e.get("kind") == "note" and "اعتمد" in e["data"].get("text", "")]
    assert notes[-1]["data"]["via"] == "mizan ip=127.0.0.1 ua=Chrome"
    assert runner.decide_preview("W-20261104-901", False, "س", lp)[0]
    assert ledger.load_events(lp)[-2]["data"]["via"].startswith("cli pid=")


def test_pinned_on_the_same_tree_but_serving_an_older_head_repins_once(env):
    """8500 مثبَّتٌ على شجرة البطاقة لكنّه يخدم رأساً أقدم بعد رفضٍ عُدّل: يُعاد التثبيتُ مرّةً لكلّ رأس ولا يبقى بلا معاينة (005)."""
    lp, lock = env
    _preview_card(lp)
    fx = Fake()
    runner.run_cycle(CFG, fx, lp, lock)
    runner.run_cycle(CFG, fx, lp, lock)
    pins = len(getattr(fx, "pins", []))
    fx.slot_serves = lambda port, head: False  # 8500 ما زال على الرأس القديم
    runner.run_cycle(CFG, fx, lp, lock)
    assert len(fx.pins) == pins + 1 and _state(lp)["repin_head"]
    runner.run_cycle(CFG, fx, lp, lock)
    assert len(fx.pins) == pins + 1  # مرّةٌ واحدةٌ لهذا الرأس لا كلَّ دورة


def test_reopen_reopens_a_pr_the_runner_closed(env):
    lp, _ = env
    _card(lp, "W-20261104-901", state="closed")
    ledger.append_event("update", "W-20261104-901", {"runner_resume": {"pr": 9, "branch": "b", "tree": "/t"}}, lp)
    ledger.append_event("update", "W-20261104-901", {"runner_resume": None}, lp)
    fx, calls = Fake(), []
    fx.merge_state, fx.main_head = "CLOSED", "h1"
    fx.reopen_pr = lambda pr: (calls.append(pr), setattr(fx, "merge_state", "OPEN"))
    fx.restore_tree = lambda branch, tree: None
    assert runner.reopen_card("W-20261104-901", fx, lp)[0] and calls == [9]


def _closed_on_pr(lp, **extra):
    _card(lp, "W-20261104-901", state="in_progress", **extra)
    rr = {"pr": 9, "branch": "claude/x", "head": "abc", "tree": "/t", "good": "g", "ci_fixes": 1}
    ledger.append_event("update", "W-20261104-901", {"runner_resume": rr}, lp)
    ledger.append_event("update", "W-20261104-901", {"runner_resume": None, "runner_hold": True}, lp)
    ledger.append_event("state", "W-20261104-901", {"state": "closed"}, lp)


def test_reopen_merges_main_so_ci_reruns_on_a_fresh_head(env):
    """W-20261212-001 (2026-12-12): أُغلقت بأحمر pip-audit، وأُصلح في main بترقية Django (#1646)، فاستؤنفت على رأسها القديم
    وأُرسلت فحوصُه الحمراءُ القديمة إلى النموذج فأُغلقت بـ«لم يُحدث النموذجُ أيَّ تغيير». الاستئنافُ يدمج main في الفرع أوّلًا."""
    lp, _ = env
    _closed_on_pr(lp, source="owner", approval="مباشر")
    fx = Fake()
    fx.merge_state, fx.main_head = "OPEN", "def45678"
    fx.restore_tree = lambda branch, tree: None
    ok, text = runner.reopen_card("W-20261104-901", fx, lp)
    r = _state(lp)["runner_resume"]
    assert ok and fx.main_merges == ["claude/x"] and "def45678" in text
    assert r["head"] == "def45678" and "good" not in r and "main_syncs" not in r  # الاستئنافُ لا يستهلك سقفَ دمج التعارض
    assert "الرأس def45678" in fx.pr_bodies[-1]  # سطرُ اعتماد المالك على الرأس الجديد
    assert "دُمج main" in _state(lp)["notes"][-1]["text"]


def test_reopen_refuses_an_unresolvable_main_conflict_before_a_paid_round(env):
    """تعارضٌ لا يُحلّ آليًّا: لا تُستأنف ولا يُترك طلبٌ أعاد فتحَه الاستئنافُ مفتوحًا."""
    lp, _ = env
    _closed_on_pr(lp)
    fx, calls = Fake(), []
    fx.merge_state = "CLOSED"  # main_head فارغ: Fake يحاكي التعارض
    fx.reopen_pr = lambda pr: (calls.append(pr), setattr(fx, "merge_state", "OPEN"))
    fx.restore_tree = lambda branch, tree: None
    ok, text = runner.reopen_card("W-20261104-901", fx, lp)
    assert not ok and "تعارض" in text and calls == [9] and fx.closed_pr == 9
    assert _state(lp)["state"] == "closed"


def test_reopen_keeps_the_head_of_a_preview_card(env):
    """بطاقةُ المعاينة لا يُدمج فيها main عند الاستئناف: اعتمادُ المالك مربوطٌ برأسٍ رآه (كما في sync_conflicted)."""
    lp, _ = env
    _closed_on_pr(lp, approval="معاينة")
    fx = Fake()
    fx.merge_state, fx.main_head = "OPEN", "def45678"
    fx.restore_tree = lambda branch, tree: None
    assert runner.reopen_card("W-20261104-901", fx, lp)[0]
    assert not getattr(fx, "main_merges", []) and _state(lp)["runner_resume"]["head"] == "abc"


def test_live_tracker_shows_gate_and_waiting_for_a_resumed_card(tmp_path):
    """بطاقةٌ استؤنفت على طلبها تظهر في «البوّابة» بسبب انتظارها لا «النموذج يكتب» (005، 2026-11-10)."""
    import json

    import runner_live
    path = tmp_path / "events.jsonl"
    rows = [
        {"id": "W-1", "kind": "created", "data": {"problem": "ع", "runner_size": "صغير"}},
        {"id": "W-1", "kind": "state", "data": {"state": "in_progress", "by": "runner"}},
        {"id": "W-1", "kind": "update", "data": {"runner_resume": {"pr": 7, "head": "abc"}}},
        {"id": "W-1", "kind": "update", "data": {"waiting": {"stage": "waiting_ci", "text": "ينتظر فحوص CI على الطلب", "since": 1}}},
    ]
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    cur = runner_live.Ledger(path).snapshot()["current"]
    assert cur["stage"] == "gate" and cur["pr"] == 7 and cur["waiting"] == "ينتظر فحوص CI على الطلب"


def test_docker_down_during_seed_waits_without_spending_retries(env, monkeypatch):
    lp, _ = env
    card = {"id": "W-1", "runner_resume": {"tree": "t"}}
    monkeypatch.setattr(runner, "seed_preview", lambda *a, **k: ("", "failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine"))
    monkeypatch.setattr(runner, "preview_info", lambda c, pr: {"account": "x"})
    seen = []
    monkeypatch.setattr(runner.ledger, "append_event", lambda *a, **k: seen.append(a))
    assert runner.seed_and_announce(card, None, lp, "h1", 1, "http://x") == "waiting_preview"
    assert not card.get("preview_seed_failed") and card["preview_env_wait"] == "h1"
    runner.seed_and_announce(card, None, lp, "h1", 1, "http://x")
    assert sum(1 for e in seen if e[0] == "note") == 1  # الملاحظةُ مرّةً لكلّ رأس


def test_fail_detail_keeps_the_assertion_lines_the_model_needs():
    log = "tests/test_x.py F\nE   AssertionError: زادت\nE     student_affairs/views.py::student_list: 88 → 91\nFAILED tests/test_layering.py::test_a\n1 failed"
    out = runner.fail_detail(log)
    assert "88 → 91" in out and "FAILED tests/test_layering.py::test_a" in out and "1 failed" not in out
    assert runner.fail_detail("لا شيء مفيد") == runner.failure_summary("لا شيء مفيد")


def test_settle_layering_records_an_improvement_but_never_licenses_growth(tmp_path, monkeypatch):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "layering_ratchet.py").write_text("", encoding="utf-8")
    fx = runner.Effects.__new__(runner.Effects)
    calls = []

    def fake_sh(cmd, cwd=None, timeout=None):
        calls.append(cmd)
        return types.SimpleNamespace(returncode=0, stdout=answer[0], stderr="")

    monkeypatch.setattr(runner, "sh", fake_sh)
    answer = ["[0, 1]"]
    assert fx.settle_layering(str(tmp_path)) is True and calls[-1][-1] == "--update"
    answer[0], n = "[1, 1]", len(calls)
    assert fx.settle_layering(str(tmp_path)) is False and len(calls) == n + 1  # زيادةٌ قائمة: لا تثبيت
    answer[0] = "[0, 0]"
    assert fx.settle_layering(str(tmp_path)) is False


def test_preview_step_wakes_docker_and_waits_without_touching_the_card_budget(env):
    lp, _ = env
    fx = Fake()
    fx.docker_alive = False
    card = {"id": "W-1", "preview_retries": 0}
    assert runner.preview_step(card, fx, lp, "t", "h1", 1) == "waiting_preview"
    assert card["preview_env_wait"] == "h1" and not card.get("preview_seed_failed") and card["preview_retries"] == 0


def test_a_seed_script_that_worked_is_rerun_without_the_model(env):
    lp, _ = env
    fx = Fake()
    card, info = {"id": "W-9", "runner_resume": {"tree": "t"}}, {"account": "99900001", "role": "المدير", "checks": ["يظهر"]}
    assert runner.seed_preview(card, info, fx, lp)[0] == "/quality/observations/1/pdf/view/"
    assert len(fx.seed_prompts) == 1 and (runner.SEED_SCRIPTS / "W-9.py").is_file()
    assert runner.seed_preview(card, info, fx, lp)[0] == "/quality/observations/1/pdf/view/"
    assert len(fx.seed_prompts) == 1  # الثانية من المحفوظ: لا نموذج
    fx.seed_runs = [(False, "IntegrityError"), (True, "PREVIEW_PATH=/x/")]  # المحفوظ تعطّل (تغيّر النموذج): يعود إلى النموذج بخطئه
    assert runner.seed_preview(card, info, fx, lp)[0] == "/x/"
    assert len(fx.seed_prompts) == 2 and "IntegrityError" in fx.seed_prompts[-1]


def test_a_revision_that_fails_local_checks_is_not_a_round_and_stops_after_three_tries(env):
    """سقوطُ الفحص المحلّي لا يُحسب جولةً على المالك؛ وثلاثُ محاولاتٍ فاشلةٍ لرفضٍ واحد تُغلق بتقرير (005، 2026-11-10)."""
    lp, lock = env
    _preview_card(lp)
    fx = Fake()
    runner.run_cycle(CFG, fx, lp, lock)
    assert runner.decide_preview("W-20261104-901", False, "العلامة مائلة", lp)[0]
    fx.verify_q = [False]
    for n in range(1, runner.REVISE_TRIES_MAX + 1):
        runner.run_cycle(CFG, fx, lp, lock)
        r = _state(lp)["runner_resume"]
        assert r["revise_tries"] == n and not r.get("revisions") and _state(lp)["state"] == "in_progress"
    assert runner.run_cycle(CFG, fx, lp, lock) == "referred" and "أسقط الفحصَ المحلّي" in _queue()


def test_revision_failures_accumulate_and_reopen_resets_the_try_counter(env):
    """003 (2026-11-17): تأرجح النموذجُ بين سقوطين لأنه لا يرى إلا آخرَهما، والاستئنافُ أبقى عدّادَ المحاولات فتُغلق عند أوّل رفض."""
    lp, lock = env
    _preview_card(lp)
    fx = Fake()
    runner.run_cycle(CFG, fx, lp, lock)
    assert runner.decide_preview("W-20261104-901", False, "الخط كبير", lp)[0]
    for log in ("E   كتلة style 0 → 1", "E   صنف بلا تعريف: sig", "E   كتلة style 0 → 1"):
        fx.verify = lambda tree, _l=log: (False, _l)
        runner.run_cycle(CFG, fx, lp, lock)
    fail = _state(lp)["runner_resume"]["revise_fail"]
    assert "صنف بلا تعريف" in fail and fail.count("كتلة style") == 1
    assert fail.split(runner.REVISE_SEP)[-1] == "E   كتلة style 0 → 1"  # المتكرّرُ يُنقل إلى الآخر
    assert runner.run_cycle(CFG, fx, lp, lock) == "referred"
    assert "كتلة style" in _queue() and "صنف بلا تعريف" not in _queue()  # التقريرُ يذكر آخرَ سقوطٍ وحدَه
    fx.merge_state, fx.restore_tree = "OPEN", lambda branch, tree: None
    ok, why = runner.reopen_card("W-20261104-901", fx, lp)
    assert ok, why
    r = _state(lp)["runner_resume"]
    assert "revise_tries" not in r and "صنف بلا تعريف" in r["revise_fail"]


def test_model_runs_with_a_test_environment_and_is_told_how_to_verify(monkeypatch, tmp_path):
    """W-20261111-001: كلُّ pytest سقط بلا SECRET_KEY، والأوامرُ المركّبة رُفضت، فعدّل النموذجُ خمسَ جولاتٍ على العمى."""
    seen = {}

    def fake_sh(cmd, cwd=None, timeout=0, inp=None, env_extra=None):
        seen["env"] = env_extra
        return runner.subprocess.CompletedProcess(cmd, 0, '{"result": "ok", "total_cost_usd": 0.1, "num_turns": 2}', "")

    monkeypatch.setattr(runner, "sh", fake_sh)
    res = runner.Effects(dict(runner.DEFAULT_CONFIG)).run_model(str(tmp_path), "x", "sonnet", 1.0)
    assert res.ok and seen["env"]["DJANGO_SETTINGS_MODULE"] == "shschool.settings.testing"
    assert seen["env"]["SECRET_KEY"].startswith("runner-local-testing-only-")
    monkeypatch.setattr(runner, "sh", lambda cmd, *a, **k: runner.subprocess.CompletedProcess(cmd, 0, "MAX_ORM = 5\n", ""))
    rules = "\n".join(runner.guard_rules())
    assert "python -m tests.layering_ratchet" in rules and "بلا `cd`" in rules
    assert "python -m tests.layering_ratchet:*" in " ".join(runner.DEFAULT_CONFIG["allowed_tools"])
    # W-20261112-001 و003: الجولةُ الأولى سقطت على حارس الهويّة البصريّة؛ يُقال للنموذج قبل أن يكتب القالب
    assert "tests/test_design_ratchet.py" in rules and "python -m pytest:*" in " ".join(runner.DEFAULT_CONFIG["allowed_tools"])


def test_owner_cancel_closes_the_pr_and_the_card_and_marks_it_not_retryable(tmp_path):
    """W-20261111-002: بطاقةٌ ألغاها المالك ظهرت فاشلةً فأُعيدت بزرّ؛ الإلغاءُ الآن يغلق طلبها ويسمها."""
    lp = tmp_path / "events.jsonl"
    ledger.append_event("created", "W-1", {"problem": "ميزة"}, lp)
    ledger.append_event("state", "W-1", {"state": "in_progress", "by": "runner"}, lp)
    ledger.append_event("update", "W-1", {"pr": 77, "runner_resume": {"pr": 77}}, lp)
    seen = []

    def run(cmd, cwd):
        seen.append(cmd)
        return runner.subprocess.CompletedProcess(cmd, 0, "", "")

    assert runner.cancel_card("W-1", "", lp, run, "repo")[0] is False
    ok, text = runner.cancel_card("W-1", "لا حاجة للميزة", lp, run, "repo")
    assert ok and "77" in text and seen[0][:4] == ["gh", "pr", "close", "77"]
    card = ledger.reduce_state(ledger.load_events(lp))["W-1"]
    assert card["state"] == "closed" and card["owner_cancelled"] == "لا حاجة للميزة"
    assert card["owner_dismissed"] and card["runner_hold"]
    assert runner.cancel_card("W-404", "x", lp, run, "repo")[0] is False


def test_network_outage_in_any_setup_step_is_infra_not_code(monkeypatch, tmp_path):
    """W-20261111-006: خادم CI لم يحلّ اسم مستودع الحزم، فسقطت خطواتُ تثبيتٍ ليست في INFRA_STEPS وأُرسلت للنموذج."""
    jobs = {"jobs": [
        {"id": 1, "name": "mypy", "conclusion": "failure"},
        {"id": 2, "name": "pytest shard 1/8", "conclusion": "failure"},
        {"id": 3, "name": "ruff", "conclusion": "success"},
        {"id": 4, "name": runner.GATE_SUMMARY, "conclusion": "failure"},
        {"id": 5, "name": "known", "conclusion": "failure"},
    ]}
    logs = {"1": "W: Failed to fetch  Temporary failure resolving 'azure.archive.ubuntu.com'\n##[error]timed out",
            "2": "Temporary failure resolving 'x'\nFAILED tests/test_a.py::test_b - AssertionError", "4": "", "5": ""}

    def fake_sh(cmd, *a, **k):
        out = runner.json.dumps(jobs) if cmd[1] == "api" else logs.get(cmd[5], "")
        return runner.subprocess.CompletedProcess(cmd, 0, out, "")

    monkeypatch.setattr(runner, "sh", fake_sh)
    fx = runner.Effects(dict(runner.DEFAULT_CONFIG))
    assert fx.network_jobs("t", "9", runner.json.dumps(jobs), ["known"]) == ["mypy"]
    monkeypatch.setattr(fx, "main_file", lambda rel: "")
    assert fx.infra_jobs("t", "9") == ["mypy"]


def test_a_retry_starts_from_the_failed_attempts_diff_not_from_scratch(tmp_path, monkeypatch):
    """W-20261112-003: خمسُ جولاتٍ و2.71$ ثمّ أُغلقت على حارسٍ واحد، وزرُّ الإعادة كان يعيد كتابة ثمانية عشر ملفًّا من الصفر."""
    repo = tmp_path / "repo"
    repo.mkdir()
    git = lambda *a: runner.subprocess.run(["git", *a], cwd=repo, check=True, capture_output=True)  # noqa: E731
    git("init", "-q")
    git("config", "user.email", "t@t")
    git("config", "user.name", "t")
    (repo / "a.py").write_text("x = 1\n", encoding="utf-8", newline="\n")
    git("add", "a.py")
    git("commit", "-q", "-m", "base")
    (repo / "a.py").write_text("x = 2\n", encoding="utf-8", newline="\n")
    (repo / "new.py").write_text("y = 1\n", encoding="utf-8", newline="\n")
    fx = runner.Effects(dict(runner.DEFAULT_CONFIG))
    diff = fx.review_diff(str(repo))
    git("reset", "-q")
    git("checkout", "-q", "--", "a.py")
    (repo / "new.py").unlink()
    monkeypatch.setattr(runner, "FAIL_DIFFS", tmp_path / "diffs")
    runner.save_fail_diff("W-1", diff)
    assert b"\r\n" not in (tmp_path / "diffs" / "W-1.diff").read_bytes()

    lp = tmp_path / "events.jsonl"
    ledger.append_event("created", "W-1", {"problem": "ميزة", "request_file": "web-1"}, lp)
    ledger.append_event("created", "W-2", {"problem": "ميزة", "request_file": "web-2", "retry_of": "web-1"}, lp)
    monkeypatch.setattr(fx, "verify", lambda tree: (False, "FAILED tests/test_layering.py::x"))
    card = ledger.reduce_state(ledger.load_events(lp))["W-2"]
    seed = runner.seed_from_earlier(card, str(repo), fx, lp)
    assert (repo / "a.py").read_text(encoding="utf-8") == "x = 2\n" and (repo / "new.py").is_file()
    assert "W-1" in seed and "FAILED tests/test_layering.py::x" in seed and "لا تُعد كتابته" in seed
    assert any("بدأت من فرق المحاولة السابقة W-1" in n["text"] for n in ledger.reduce_state(ledger.load_events(lp))["W-2"]["notes"])

    # الفرقُ لم يعد ينطبق (main تحرّك): لا تطبيقَ جزئيّاً، وتبدأ من الصفر
    (repo / "a.py").write_text("x = 9\n", encoding="utf-8", newline="\n")
    (repo / "new.py").unlink()
    assert runner.seed_from_earlier(card, str(repo), fx, lp) == "" and not (repo / "new.py").exists()
    # بطاقةٌ ليست إعادة: لا بذر
    assert runner.seed_from_earlier({"id": "W-9"}, str(repo), fx, lp) == ""


def test_engine_death_mid_check_is_environment_not_a_card_failure():
    """W-20261113-002: مات المحرّك وسط الفحص (رمز 125، unexpected EOF) فأُغلقت البطاقة بتقرير بعد 1.13$؛ هي علّةُ بيئةٍ تعيدها إلى الطابور."""
    assert runner.ENGINE_DIED.search('level=error msg="error waiting for container: unexpected EOF"')
    assert not runner.ENGINE_DIED.search("FAILED tests/test_x.py::test_y - AssertionError")
    src = Path(runner.__file__).read_text(encoding="utf-8")
    assert "raise EnvDown(f\"المحرّكُ انقطع وسط الفحص" in src
    assert '(card["id"], *earlier_attempts(card, lpath))' in src


def test_preview_dependencies_are_started_when_found_stopped():
    """W-20261113-004: قاعدةُ المعاينة متوقّفةٌ بعد إعادة تشغيل الجهاز فبقيت البطاقةُ «تجهّز المعاينة» ساعات."""
    calls = []

    def docker(args, timeout):
        calls.append(args)
        return (0, "shschool-dev-db\nother-thing\n") if args[0] == "ps" else (0, "")

    assert runner.Effects.wake_preview_deps(docker) == ["shschool-dev-db"]
    assert calls[-1] == ["start", "shschool-dev-db"]
    calls.clear()
    assert runner.Effects.wake_preview_deps(lambda a, t: (0, "other-thing\n")) == []


def test_preview_waits_until_its_dependencies_are_healthy():
    """W-20261114-004: ثُبّتت المعاينةُ والقاعدةُ ما زالت تقلع، ففشل نسخُ قاعدتها وأقلعت الخانةُ على قاعدةٍ غير موجودة."""
    assert runner.Effects.preview_deps_ready(lambda a, t: (0, "healthy\nhealthy\n"))
    assert runner.Effects.preview_deps_ready(lambda a, t: (0, "healthy\nrunning\n"))  # حاويةٌ بلا فحص صحّة
    assert not runner.Effects.preview_deps_ready(lambda a, t: (0, "starting\nhealthy\n"))
    assert not runner.Effects.preview_deps_ready(lambda a, t: (0, "unhealthy\nhealthy\n"))
    assert not runner.Effects.preview_deps_ready(lambda a, t: (1, ""))  # حاويةٌ غائبة
    fx = runner.Effects.__new__(runner.Effects)
    fx.docker_up = lambda docker: True
    assert fx.wake_docker(lambda a, t: (0, "starting\nhealthy\n") if a[0] == "inspect" else (0, "")) is False
    assert fx.wake_docker(lambda a, t: (0, "healthy\nhealthy\n") if a[0] == "inspect" else (0, "")) is True


def test_a_page_closed_to_the_preview_account_skips_seeding_and_goes_direct(env):
    """403 قبل البذر صلاحيّةٌ لا بيانات: لا نموذجَ يُستدعى، والبطاقةُ تمضي مباشرةً ولا تعود «معاينة» (W-20261114-003)."""
    lp, lock = env
    fx = Fake()
    fx.page_code = 403
    _preview_card(lp)
    for _ in range(4):
        runner.run_cycle(CFG, fx, lp, lock)
    card = _state(lp)
    assert not getattr(fx, "seed_prompts", [])
    assert card["approval"] == "مباشر" and "403" in card["preview_waived"]
    assert "أُعفي الطلب" in _queue() and "تعذّرت المعاينة" not in _queue()
    assert any("مباشرةً بلا معاينة 8500" in b for b in fx.pr_bodies)
    runner.require_preview(card, ["templates/x.html"], lp)
    assert _state(lp)["approval"] == "مباشر"
    assert card["state"] in ("published", "closed")


# ───────── التوليد الآليّ قبل الفحص (مرجع الهويّة وسجلّا الطبقات والحجم) ─────────
def test_regenerate_runs_before_every_verify_and_is_noted(env):
    lp, lock = env
    _card(lp)
    fx = Fake(verify=(False, True))
    fx.regen_made = ["tests/file_size_baseline.json"]
    assert runner.run_cycle(CFG, fx, lp, lock) == "published"
    assert fx.regens == 2
    notes = [e["data"]["text"] for e in ledger.load_events(lp) if e["kind"] == "note"]
    assert sum("وُلّد آليًّا بلا نموذج: tests/file_size_baseline.json" in n for n in notes) == 2


def test_size_baseline_keeps_shrinkage_only():
    import json
    old = json.dumps({"a.py": 1500, "b.py": 1200, "c.py": 1100}, indent=2, sort_keys=True) + chr(10)
    # a صغُر، b كبُر داخل الهامش، c نزل تحت الحدّ فحُذف، d جديدٌ فوق الحدّ
    new = json.dumps({"a.py": 1300, "b.py": 1210, "d.py": 1050})
    assert json.loads(runner.clamp_size_baseline(old, new)) == {"a.py": 1300, "b.py": 1200}


def test_size_baseline_untouched_returns_the_original_text():
    old = '{"a.py":1500}'  # تنسيقٌ غيرُ تنسيق المولِّد: يعود كما هو فلا فرقَ في الإيداع
    assert runner.clamp_size_baseline(old, '{\n  "a.py": 1510\n}') is old
    assert runner.clamp_size_baseline(old, "ليس JSON") is old


def _regen_fx(tmp_path, monkeypatch, files, on_docker=None, eol_only=False):
    seen, gits = [], []
    fx = runner.Effects(CFG)
    state = {"files": list(files)}
    monkeypatch.setattr(fx, "changed", lambda tree: list(state["files"]))
    monkeypatch.setattr(runner.Effects, "preflight", lambda self, *a, **k: None)

    def spy(cmd, *a, **k):
        if cmd[0] == "git":  # diff --quiet: 1 = محتوى تغيّر فعلاً، 0 = فرقُ نهايات أسطرٍ فقط
            gits.append(cmd)
            return runner.subprocess.CompletedProcess(cmd, 0 if eol_only else 1, "", "")
        seen.append(cmd)
        if on_docker:
            on_docker(state)
        return runner.subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(runner, "sh", spy)
    fx.gits = gits
    return fx, seen


def test_regenerate_writes_the_identity_reference_only_when_its_sources_changed(tmp_path, monkeypatch):
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "gen_identity_reference.py").write_text("", encoding="utf-8")
    fx, seen = _regen_fx(tmp_path, monkeypatch, ["app/views.py"])
    assert fx.regenerate(str(tmp_path)) == [] and seen == []  # لا مصدرَ هويّة ولا سجلَّ حجم: لا حاوية
    fx, seen = _regen_fx(tmp_path, monkeypatch, ["static/css/custom/40-themes.css"],
                         lambda st: st["files"].append(".claude/rules/identity-colours-core.md"))
    assert fx.regenerate(str(tmp_path)) == [".claude/rules/identity-colours-core.md"]
    assert seen[0][-1] == runner.REGEN_IDENTITY and "--network" in seen[0]


def test_regenerate_ratchets_down_and_never_blesses_growth(tmp_path, monkeypatch):
    import json
    (tmp_path / "tests").mkdir()
    size = tmp_path / runner.SIZE_BASELINE
    size.write_text(json.dumps({"a.py": 1500, "b.py": 1200}), encoding="utf-8")
    fx, seen = _regen_fx(tmp_path, monkeypatch, ["a.py"],
                         lambda st: size.write_text(json.dumps({"a.py": 1300, "b.py": 1220, "new.py": 1001}), encoding="utf-8"))
    fx.regenerate(str(tmp_path))
    assert seen[0][-1] == runner.REGEN_RATCHETS  # بلا مولِّد الهويّة: لم يتغيّر مصدرٌ له
    assert json.loads(size.read_text(encoding="utf-8")) == {"a.py": 1300, "b.py": 1200}


def test_regenerate_writes_the_capabilities_snapshot_only_when_the_request_declares_it(tmp_path, monkeypatch):
    # W-20261123-003/005/006/007: أُغلقت أربعَ مرّاتٍ لأنّ لقطة القدرات لم تُحدَّث؛ والإعلانُ في الطلب هو القرارُ الصريح
    (tmp_path / "tests").mkdir()
    (tmp_path / runner.CAPS_SNAPSHOT).write_text("[]", encoding="utf-8")
    fx, seen = _regen_fx(tmp_path, monkeypatch, ["core/capabilities/wings.py"])
    assert fx.regenerate(str(tmp_path)) == [] and seen == []  # لم يُعلَن: لا توليد ولا بركة صامتة
    fx, seen = _regen_fx(tmp_path, monkeypatch, ["app/views.py"])
    assert fx.regenerate(str(tmp_path), [runner.CAPS_SNAPSHOT]) == [] and seen == []  # أُعلن لكنّ مصدرَ القدرات لم يتغيّر
    fx, seen = _regen_fx(tmp_path, monkeypatch, ["core/capabilities/wings.py"],
                         lambda st: st["files"].append(runner.CAPS_SNAPSHOT))
    assert fx.regenerate(str(tmp_path), [runner.CAPS_SNAPSHOT]) == [runner.CAPS_SNAPSHOT]
    assert runner.REGEN_CAPS in seen[0][-1] and "--network" in seen[0]
    assert "DJANGO_SETTINGS_MODULE=shschool.settings.testing" in runner.REGEN_CAPS and "SECRET_KEY=" in runner.REGEN_CAPS  # بلا إعدادات الاختبار تقع الحاويةُ على الإنتاج


def test_regenerate_writes_the_caps_snapshot_on_a_clean_tree_when_the_branch_changed_the_sources(tmp_path, monkeypatch):
    """إصلاح CI: الشجرةُ نظيفة وتعديلُ القدرات في الفرع المودَع؛ بلا هذا أُغلقت W-20261123-011 بلقطةٍ قديمة."""
    (tmp_path / "tests").mkdir()
    (tmp_path / runner.CAPS_SNAPSHOT).write_text("[]", encoding="utf-8")
    fx, seen = _regen_fx(tmp_path, monkeypatch, [], lambda st: st["files"].append(runner.CAPS_SNAPSHOT))
    monkeypatch.setattr(fx, "branch_files", lambda tree: ["core/capabilities/wings.py"])
    assert fx.regenerate(str(tmp_path), [runner.CAPS_SNAPSHOT]) == [runner.CAPS_SNAPSHOT]
    assert runner.REGEN_CAPS in seen[0][-1] and runner.REGEN_RATCHETS not in seen[0][-1]
    fx, seen = _regen_fx(tmp_path, monkeypatch, [])
    monkeypatch.setattr(fx, "branch_files", lambda tree: ["core/capabilities/wings.py"])
    assert fx.regenerate(str(tmp_path), []) == [] and seen == []  # لم يُعلَن: لا توليد


def test_regenerate_does_nothing_on_a_clean_tree(tmp_path, monkeypatch):
    fx, seen = _regen_fx(tmp_path, monkeypatch, [])
    assert fx.regenerate(str(tmp_path)) == [] and seen == []


def test_secrets_baseline_is_never_out_of_scope():
    """الخطّافُ يحدّث خطَّ أساس الأسرار ويُدرجه الإيداعُ نفسُه، وجولةُ إصلاح CI تفحص الفرعَ كلَّه فتراه (W-20261204-002، #1595)."""
    card = {"runner_checks": ["scope_only"], "scope_files": [".github/workflows/backup.yml", "docs/deployment/railway_backup.md"]}
    assert runner.criteria_failures(card, [".github/workflows/backup.yml", runner.SECRETS_BASELINE]) == []
    # ما عداه من ملفّات الجذر يبقى خارج النطاق
    assert ".pre-commit-config.yaml" in runner.criteria_failures(card, [runner.SECRETS_BASELINE, ".pre-commit-config.yaml"])[0]


def test_retention_policy_is_in_scope_only_when_the_diff_adds_a_migration():
    """اختبار الاحتفاظ يفرض ذكر الجدول الجديد في السياسة، فلا يُسقطه النطاق المعلن (W-20261125-003)؛ وبلا هجرة يبقى خارج النطاق."""
    card = {"runner_checks": ["scope_only"], "scope_files": ["quality/x_models.py", "quality/migrations/0026_x.py"]}
    assert runner.criteria_failures(card, ["quality/x_models.py", "quality/migrations/0026_x.py", runner.RETENTION_POLICY]) == []
    assert runner.RETENTION_POLICY in runner.criteria_failures(card, ["quality/x_models.py", runner.RETENTION_POLICY])[0]
    assert "docs/privacy/other.md" in runner.criteria_failures(card, ["quality/migrations/0026_x.py", "docs/privacy/other.md"])[0]


def test_generated_identity_rules_do_not_break_scope_only():
    card = {"runner_checks": ["scope_only"], "scope_files": ["static/css/custom/40-themes.css"]}
    assert runner.criteria_failures(card, ["static/css/custom/40-themes.css", ".claude/rules/identity-colours-core.md"]) == []
    assert runner.criteria_failures(card, ["static/css/custom/40-themes.css", ".claude/rules/other.md"])


def test_regenerate_drops_files_that_differ_in_line_endings_only(tmp_path, monkeypatch):
    (tmp_path / "tests").mkdir()
    (tmp_path / runner.SIZE_BASELINE).write_text("{}", encoding="utf-8")
    fx, _seen = _regen_fx(tmp_path, monkeypatch, ["a.py"], lambda st: st["files"].append("tests/layering_baseline.json"), eol_only=True)
    assert fx.regenerate(str(tmp_path)) == []  # وإلا عُدّ «تغييراً» لنموذجٍ لم يغيّر شيئاً
    assert ["git", "checkout", "--", "tests/layering_baseline.json"] in fx.gits


# ───────── الاعتماد يتبع إعادة البطاقة، والاعتماد الميّت يُحال إلى المالك ─────────
def _dep_chain(lp):
    """901 أُغلقت، 903 إعادتُها أُغلقت، 904 إعادةُ الإعادة؛ و902 تعتمد على 901."""
    _card(lp, "W-20261104-901", state="closed", request_file="web-a")
    _card(lp, "W-20261104-902", depends_on=["W-20261104-901"])
    _card(lp, "W-20261104-903", state="closed", request_file="web-b", retry_of="web-a")
    _card(lp, "W-20261104-904", state="in_progress", request_file="web-c", retry_of="web-b")


def test_dependency_follows_the_retry_chain_until_published(env):
    lp, _ = env
    _dep_chain(lp)
    items = ledger.reduce_state(ledger.load_events(lp))
    assert runner.resolve_dep("W-20261104-901", items)["id"] == "W-20261104-904"
    assert runner.unmet_deps(items["W-20261104-902"], items) == ["W-20261104-901"]  # الإعادةُ جارية: تنتظر
    assert runner.dead_deps(items["W-20261104-902"], items) == [] and runner.pick_card(items, CFG) is None
    ledger.append_event("state", "W-20261104-904", {"state": "published"}, lp)
    items = ledger.reduce_state(ledger.load_events(lp))
    assert runner.pick_card(items, CFG)["id"] == "W-20261104-902"


def test_dead_dependency_is_referred_to_the_owner_once(env):
    lp, _ = env
    _card(lp, "W-20261104-901", state="closed", request_file="web-a")
    _card(lp, "W-20261104-902", depends_on=["W-20261104-901", "W-20261104-999"])
    items = ledger.reduce_state(ledger.load_events(lp))
    assert runner.dead_deps(items["W-20261104-902"], items) == ["W-20261104-901", "W-20261104-999"]  # مغلقةٌ بلا إعادة، ومعرّفٌ بلا بطاقة
    assert runner.flag_dead_deps(items, lp) == ["W-20261104-902"]
    assert "W-20261104-902: تنتظر W-20261104-901، W-20261104-999 وقد أُغلقت بلا إعادة" in _queue()
    items = ledger.reduce_state(ledger.load_events(lp))
    assert runner.flag_dead_deps(items, lp) == [] and _queue().count("W-20261104-902") == 1
    assert runner.pick_card(items, CFG) is None  # الإحالةُ لا تفكّ الانتظار


def test_a_retry_after_the_referral_revives_the_waiting_card(env):
    lp, lock = env
    _card(lp, "W-20261104-901", state="closed", request_file="web-a")
    _card(lp, "W-20261104-902", depends_on=["W-20261104-901"])
    assert runner.run_cycle(CFG, Fake(), lp, lock) == "idle" and "W-20261104-902" in _queue()
    _card(lp, "W-20261104-903", state="published", request_file="web-b", retry_of="web-a")
    items = ledger.reduce_state(ledger.load_events(lp))
    assert runner.dead_deps(items["W-20261104-902"], items) == [] and runner.pick_card(items, CFG)["id"] == "W-20261104-902"


def test_retry_cycle_does_not_hang_dependency_resolution(env):
    lp, _ = env
    _card(lp, "W-20261104-901", state="closed", request_file="web-a", retry_of="web-b")
    _card(lp, "W-20261104-903", state="closed", request_file="web-b", retry_of="web-a")
    items = ledger.reduce_state(ledger.load_events(lp))
    assert runner.resolve_dep("W-20261104-901", items)["state"] == "closed"


# ───────── نافذة النشر: لا دمج وقت الدوام من أيّ طريق، ولا تُحسب مهلة الطابور عليه ─────────
def test_window_check_asks_as_the_merge_queue_does(tmp_path, monkeypatch):
    seen = {}

    def spy(cmd, cwd=None, timeout=1800, inp=None, env_extra=None):
        seen.update(cmd=cmd, env=env_extra)
        return runner.subprocess.CompletedProcess(cmd, 1, "", "")

    monkeypatch.setattr(runner, "sh", spy)
    assert runner.Effects(CFG).in_deploy_window(str(tmp_path), 1444) is False
    # بلا EVENT=merge_group يسمح السكربتُ دائماً؛ ورقمُ الطلب بصيغة مرجع الطابور ليُقرأ وسمُ «نشر-عاجل»
    assert seen["env"]["EVENT"] == "merge_group" and "/pr-1444-" in seen["env"]["HEAD_REF"] and seen["env"]["REPO"] == runner.GH_REPO


def test_merge_stage_waits_for_the_window_on_every_path(env):
    lp, _ = env
    _card(lp, state="in_progress")
    fx = Fake(window=False)
    assert runner.merge_and_publish(_state(lp), fx, lp, "/t", 7) == "waiting_window" and not fx.merged
    fx.window = True
    fx.merge_state = "OPEN"
    assert runner.merge_and_publish(_state(lp), fx, lp, "/t", 7) == "waiting_merge" and fx.merged


def test_school_hours_starting_mid_queue_do_not_burn_the_merge_timeout(env):
    lp, _ = env
    _card(lp, state="in_progress")
    ledger.append_event("update", "W-20261104-901", {"runner_resume": {"stage": "merged_wait", "merged_wait_since": 0, "pr": 7}}, lp)
    fx = Fake(window=False)
    fx.merge_state = "OPEN"
    late = lambda: runner.MERGE_WAIT_S * 5  # noqa: E731 — مضت خمسُ ساعات: بلا الإصلاح تُغلق البطاقة
    assert runner.merge_and_publish(_state(lp), fx, lp, "/t", 7, now=late) == "waiting_window" and not fx.merged
    r = _state(lp)["runner_resume"]
    assert r["stage"] == "merge" and "merged_wait_since" not in r
    events = len(ledger.load_events(lp))
    assert runner.merge_and_publish(_state(lp), fx, lp, "/t", 7, now=late) == "waiting_window"
    assert len(ledger.load_events(lp)) == events  # لا حدثَ كلَّ دورة
    fx.window = True  # فُتحت النافذة: دمجٌ جديد ومهلةٌ جديدة
    assert runner.merge_and_publish(_state(lp), fx, lp, "/t", 7, now=late) == "waiting_merge" and fx.merged
    assert _state(lp)["runner_resume"]["merged_wait_since"] == late()


def test_page_field_with_a_description_gives_the_path_alone():
    """حقلُ «الصفحة» نصٌّ حرّ: الوصفُ بعد المسار لا يدخل الرابطَ (W-20261117-002 أسقط الدورةَ بـInvalidURL)."""
    card = {"scope_page": "/wings/ ورقة خروج الطالب (الإصدار وإعادة الطباعة)"}
    assert runner.page_path(card) == "/wings/"
    assert runner.preview_info(card, 7)["url"] == runner.PREVIEW_URL + "/wings/"
    assert runner.page_path({}) == "" and runner.preview_info({}, 7)["url"] == runner.PREVIEW_URL + "/"


def test_page_status_survives_a_url_that_cannot_be_sent(monkeypatch):
    def boom(*_a, **_k):
        raise runner.http.client.InvalidURL("URL can't contain control characters")

    monkeypatch.setattr(runner, "open_as", boom)
    assert runner.Effects.page_status(type("F", (), {"target": 0})(), "/a b", "1") == 0


def test_visual_label_alone_when_snapshots_run_on_labeled(monkeypatch):
    """فحصُ اللقطات على labeled في main: الوسمُ وحده بلا إغلاقٍ وفتحٍ يعيدان كلَّ الفحوص (#1466)؛ وإلا فالطريقُ القديم."""
    calls = []
    monkeypatch.setattr(runner, "sh", lambda cmd, cwd=None, **k: calls.append(cmd) or types.SimpleNamespace(returncode=0, stdout="", stderr=""))
    fx = runner.Effects.__new__(runner.Effects)
    for on_label, expected in ((True, [["edit"]]), (False, [["edit"], ["close"], ["reopen"]])):
        calls.clear()
        monkeypatch.setattr(runner.Effects, "visual_on_label", lambda self, v=on_label: v)
        fx.mark_visual("t", 7)
        assert [c[2:3] for c in calls] == expected


def test_visual_on_label_reads_the_types_list():
    assert runner.VISUAL_ON_LABEL.search("  pull_request:\n    types: [opened, synchronize, reopened, labeled]\n")
    assert not runner.VISUAL_ON_LABEL.search("  pull_request:\n    branches: [main]\n")


# ───── المراجعة الجذرية 2026-11-19: دمج الهجرة بعد الاعتماد (D-532م)، منع النوم (D-533م)، الإعادة الآليّة ─────
MIG_OK = ["مدقّق الهجرات — Expand/Contract", "زمن الهجرات"]


def test_an_approved_migration_card_merges_itself_when_its_two_checks_pass(env):
    lp, _ = env
    card = _owner_merge_card(lp)
    fx = _OwnerMerge(gate=False)
    fx.passed = MIG_OK
    fx.pr_body_of = lambda tree, pr: runner.pr_body(card, "h1")
    out = runner.finish(card, CFG, fx, lp, "t", "b", "h1", 7)
    st = ledger.reduce_state(ledger.load_events(lp))["W-20261104-901"]
    assert out == "published" and st["state"] == "published" and not st.get("owner_action")


def test_a_migration_without_its_checks_or_without_approval_still_waits_for_the_owner():
    approved = {"approval": "معاينة", "preview_approved": True}
    assert runner.approved_migration(approved, MIG, MIG_OK) is True
    assert runner.approved_migration(approved, MIG, MIG_OK[:1]) is False
    assert runner.approved_migration({"approval": "مباشر", "preview_approved": True}, MIG, MIG_OK) is False
    assert runner.approved_migration({"approval": "معاينة"}, MIG, MIG_OK) is False
    two = "مساراتٌ محظورةٌ على الدمج الآليّ: a/migrations/1.py (يطابق */migrations/*)، b/migrations/2.py (يطابق */migrations/*)"
    assert runner.approved_migration(approved, two, MIG_OK) is True
    sec = "مساراتٌ محظورةٌ على الدمج الآليّ: a/migrations/1.py (يطابق */migrations/*)، core/permissions.py (يطابق *permissions*)"
    assert runner.approved_migration(approved, sec, MIG_OK) is False
    perm_mig = "مساراتٌ محظورةٌ على الدمج الآليّ: a/migrations/0003_permissions.py (يطابق *permissions*)"
    assert runner.approved_migration(approved, perm_mig, MIG_OK) is False


class _Kernel:
    def __init__(self): self.calls = []
    def SetThreadExecutionState(self, flags): self.calls.append(flags); return 1


def test_keep_awake_only_while_a_card_can_move_without_the_owner(env):
    lp, _ = env
    k = _Kernel()
    assert runner.keep_awake({}, CFG, kernel=k) is False and k.calls == []
    _owner_merge_card(lp)
    ledger.append_event("update", "W-20261104-901", {"waiting": {"stage": "waiting_owner"}}, lp)
    items = ledger.reduce_state(ledger.load_events(lp))
    assert runner.keep_awake(items, CFG, kernel=k) is False
    ledger.append_event("update", "W-20261104-901", {"waiting": {"stage": "waiting_ci"}}, lp)
    items = ledger.reduce_state(ledger.load_events(lp))
    assert runner.keep_awake(items, CFG, kernel=k) is True
    assert k.calls == [runner.ES_CONTINUOUS | runner.ES_SYSTEM_REQUIRED]


def test_keep_awake_for_a_routed_card_waiting_to_be_built(env):
    lp, _ = env
    _card(lp)
    assert runner.busy_cards(ledger.reduce_state(ledger.load_events(lp)), CFG) == ["W-20261104-901"]


def _done_request(folder, stem="web-20261119-020400", extra=""):
    folder.mkdir(parents=True, exist_ok=True)
    lines = ["العنوان: عنوان الطلب هنا", "المطلوب: شيء", "معايير القبول: يمرّ", "الوسم: صغير", *([extra] if extra else []),
             "مقدَّم في: 2026-11-19T02:04:00", "المصدر: mizan-form", "sha256: ab"]
    (folder / f"{stem}.done").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return stem


def test_a_build_failure_is_retried_once_from_its_diff_then_never_again(env):
    lp, _ = env
    src = _done_request(runner.REQUESTS)
    again = runner.auto_retry({"id": "W-1", "request_file": src}, "نموذج")
    body = (runner.REQUESTS / f"{again}.md").read_text(encoding="utf-8")
    assert f"إعادة لـ: {src}" in body and "إعادة آلية: نعم" in body and "sha256" not in body and body.count("العنوان:") == 1
    runner.intake_requests(CFG, lp)
    new = next(i for i in ledger.reduce_state(ledger.load_events(lp)).values() if i.get("request_file") == again)
    assert new["retry_of"] == src and new["auto_retry"] is True
    assert runner.auto_retry(new, "نموذج") == ""  # الإعادةُ الآليّة لا تُعاد


def test_no_auto_retry_for_owner_rejection_environment_or_a_missing_request(env):
    src = _done_request(runner.REQUESTS)
    assert runner.auto_retry({"id": "W-1", "request_file": src}, "أخرى") == ""
    assert runner.auto_retry({"id": "W-1", "request_file": src}, "بيئة") == ""
    assert runner.auto_retry({"id": "W-1", "request_file": src, "owner_cancelled": "x"}, "نموذج") == ""
    assert runner.auto_retry({"id": "W-1"}, "نموذج") == ""
    assert runner.auto_retry({"id": "W-1", "request_file": "web-20000101-000000"}, "نموذج") == ""
    assert list(runner.REQUESTS.glob("*.md")) == []


def test_fail_closes_and_writes_the_one_auto_retry(env):
    lp, _ = env
    src = _done_request(runner.REQUESTS)
    _card(lp, request_file=src)
    card = ledger.reduce_state(ledger.load_events(lp))["W-20261104-901"]
    assert runner.fail(card, runner.RunnerError("فشل النموذج بعد السلّم الكامل: x"), Fake(), lp) == "referred"
    assert len(list(runner.REQUESTS.glob("*.md"))) == 1
    assert "أُعيدت آليًّا" in runner.OWNER_QUEUE.read_text(encoding="utf-8")


def test_an_agent_that_stopped_asking_without_changes_is_closed_and_referred_not_retried(env):
    # أمر المالك 2026-11-20: الإعادةُ بالنصّ نفسِه تعيد السؤالَ نفسَه، فتُغلق وتُرفع إليه
    lp, _ = env
    src = _done_request(runner.REQUESTS)
    _card(lp, request_file=src)
    card = ledger.reduce_state(ledger.load_events(lp))["W-20261104-901"]
    assert runner.fail(card, runner.RunnerError("لم يُحدث النموذجُ أيَّ تغيير"), Fake(), lp) == "referred"
    assert list(runner.REQUESTS.glob("*.md")) == []
    state = ledger.reduce_state(ledger.load_events(lp))["W-20261104-901"]
    assert state["state"] == "closed" and state["fail_kind"] == "بلا_تغيير"
    queue = runner.OWNER_QUEUE.read_text(encoding="utf-8")
    assert "توقّف الوكيلُ بلا تغيير" in queue and "أُعيدت آليًّا" not in queue


def test_ci_repair_outside_the_declared_scope_is_not_pushed(env):
    # جولةُ إصلاح CI تُفحص بمعايير الطلب على الفرع كلّه قبل الدفع (#1473): ملفٌّ خارج النطاق يوقف البطاقة بتقرير
    lp, lock = env
    _card(lp, runner_checks=["scope_only"], scope_files=["a.py"])

    class Repair(NewHeads):
        def changed(self, tree):  # البناءُ في النطاق، والإصلاحُ يمسّ الإعدادات
            return ["config/settings.py"] if self.runs > 1 else ["a.py"]

        def commit_push(self, tree, branch, files, msg):
            self.msgs = [*getattr(self, "msgs", []), msg]
            return super().commit_push(tree, branch, files, msg)

    fx = Repair()
    fx.ci, fx.failed, fx.branch = "red", ["pytest shard 1/8"], ["a.py"]
    assert runner.run_cycle(CFG, fx, lp, lock) == "referred" and fx.runs == 2
    assert not any("إصلاح فحوص CI" in m for m in getattr(fx, "msgs", []))
    assert "خالف معيارًا آليًّا" in runner.OWNER_QUEUE.read_text(encoding="utf-8")


# ── اسمٌ جديد لملفٍّ جديدٍ أعلنته البطاقة داخل نطاقها (W-20261204-005 في #1598 أُغلقت عليه، 2026-12-04) ──
OLD_JS, NEW_JS = "static/js/ministry-followup.js", "static/js/followup-form.js"


def test_ci_repair_that_renames_a_declared_new_file_is_pushed_and_noted(env):
    lp, lock = env
    _card(lp, runner_checks=["scope_only"], scope_files=[OLD_JS, "a.py"])

    class Rename(NewHeads):
        def changed(self, tree):  # البناءُ أنشأ المعلَن، والإصلاحُ سمّاه باسمٍ آخر في مجلّده
            return [OLD_JS, NEW_JS] if self.runs > 1 else [OLD_JS, "a.py"]

        def commit_push(self, tree, branch, files, msg):
            self.msgs = [*getattr(self, "msgs", []), msg]
            return super().commit_push(tree, branch, files, msg)

    fx = Rename()
    fx.ci, fx.failed, fx.branch, fx.renames = "red", ["pytest shard 5/8"], [OLD_JS, "a.py"], [(OLD_JS, NEW_JS)]
    assert runner.run_cycle(CFG, fx, lp, lock) != "referred" and fx.runs == 2
    assert any("إصلاح فحوص CI" in m for m in fx.msgs)
    events = ledger.load_events(lp)
    assert any(f"{OLD_JS} ← {NEW_JS}" in str((e.get("data") or {}).get("text")) for e in events if e["kind"] == "note")
    assert ledger.reduce_state(events)["W-20261104-901"]["scope_renamed"] == [NEW_JS]


def test_the_recorded_new_name_is_inside_the_scope_and_nothing_else_is():
    card = {"runner_checks": ["scope_only"], "scope_files": [OLD_JS], "scope_renamed": [NEW_JS]}
    assert runner.criteria_failures(card, [OLD_JS, NEW_JS]) == []
    assert runner.criteria_failures(card, [NEW_JS, "static/js/other.js"])


def _git_repo(tmp_path):
    import subprocess

    def git(*args):
        subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True)
    git("init", "-q")
    git("config", "user.email", "t@t")
    git("config", "user.name", "t")
    for rel in ("static/js/existing.js", "app/views.py", "static/js/removed.js"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("x\n", encoding="utf-8")
    git("add", ".")
    git("commit", "-qm", "base")
    git("branch", "basebr")
    (tmp_path / OLD_JS).write_text("new\n", encoding="utf-8")
    git("add", ".")
    git("commit", "-qm", "card")
    return git


def test_own_renames_pairs_only_a_declared_new_file_with_its_single_new_twin(tmp_path):
    git = _git_repo(tmp_path)
    fx = runner.Effects({**CFG, "base": "basebr"})
    card = {"scope_files": [OLD_JS, "app/views.py", "static/js/removed.js"]}
    assert fx.own_renames(str(tmp_path), card) == []  # لا إعادةَ تسمية بعد
    (tmp_path / OLD_JS).rename(tmp_path / NEW_JS)
    (tmp_path / "static/js/existing.js").write_text("changed\n", encoding="utf-8")  # ملفٌّ قائمٌ في الأساس لا يُقرن
    git("rm", "-q", "static/js/removed.js")  # معلَنٌ قائمٌ في الأساس حُذف: ليس ملفًّا جديدًا للبطاقة
    (tmp_path / "static/css").mkdir()
    (tmp_path / "static/css/x.css").write_text("x\n", encoding="utf-8")  # مجلّدٌ وامتدادٌ آخران
    assert fx.own_renames(str(tmp_path), card) == [(OLD_JS, NEW_JS)]
    (tmp_path / "static/js/extra.js").write_text("x\n", encoding="utf-8")
    assert fx.own_renames(str(tmp_path), card) == []  # بديلان في المجلّد نفسه: لا يُعرف أيّهما الاسمُ الجديد



# ── دمجُ main في الطلب المتعارض بدل إغلاقه (#1482، 2026-11-20) ──
BASE_REQ = "# تعليق\nplatformdirs==4.14.0\nplaywright==1.64.1\npluggy==1.7.0\n"


def test_pins_keep_main_and_take_the_branch_version_change():
    ours = BASE_REQ.replace("playwright==1.64.1", "playwright==1.65.2")
    theirs = BASE_REQ.replace("platformdirs==4.14.0", "platformdirs==4.15.0").replace("pluggy==1.7.0", "pluggy==1.8.0")
    assert runner.merge_pins(BASE_REQ, ours, theirs) == "# تعليق\nplatformdirs==4.15.0\nplaywright==1.65.2\npluggy==1.8.0\n"


def test_pins_refuse_what_is_not_a_plain_version_change():
    ours = BASE_REQ.replace("playwright==1.64.1", "playwright==1.65.2")
    assert runner.merge_pins(BASE_REQ, ours, BASE_REQ.replace("playwright==1.64.1", "playwright==1.66.0")) is None  # الطرفان بإصدارين
    assert runner.merge_pins(BASE_REQ, ours, BASE_REQ.replace("playwright==1.64.1\n", "")) is None  # main حذف الحزمة
    assert runner.merge_pins(BASE_REQ, ours + "newpkg==1.0\n", BASE_REQ) is None  # الفرع أضاف حزمة
    assert runner.merge_pins(BASE_REQ, ours.replace("# تعليق", "# آخر"), BASE_REQ) is None  # الفرع عدّل غير الإصدار
    assert runner.merge_pins(BASE_REQ, ours, ours) == ours  # الطرفان بالإصدار نفسه


def test_a_conflicted_pr_gets_main_merged_and_goes_back_to_ci(env):
    lp, lock = env
    _card(lp, source="owner", approval="مباشر")
    fx = Fake()
    fx.merge_state, fx.conflicted, fx.main_head = "OPEN", True, "h2"
    closed = []
    fx.close_pr = lambda tree, pr: closed.append(pr)
    runner.run_cycle(CFG, fx, lp, lock)  # يبني ويفتح الطلب ويطلب دمجه فيجده متعارضًا في الدورة نفسها
    st = _state(lp)
    r = st["runner_resume"]
    assert not closed and st["state"] != "closed" and fx.main_merges
    assert r["head"] == "h2" and r["main_syncs"] == 1 and "stage" not in r
    assert "الرأس h2" in fx.pr_bodies[-1]  # سطرُ الاعتماد يُربط بالرأس الجديد فلا يحمرّ فحصُه


def test_a_conflicted_pr_is_closed_after_the_sync_limit_or_when_unresolvable(env):
    lp, lock = env
    _card(lp)
    fx = Fake()
    fx.merge_state, fx.conflicted, fx.main_head = "OPEN", True, "h2"
    closed = []
    fx.close_pr = lambda tree, pr: closed.append(pr)
    for _ in range(1 + runner.MAIN_SYNC_MAX):
        runner.run_cycle(CFG, fx, lp, lock)
    assert closed and _state(lp)["state"] == "closed" and len(fx.main_merges) == runner.MAIN_SYNC_MAX


def test_a_preview_card_is_not_synced_because_the_owner_saw_another_head(env):
    lp, _ = env
    _card(lp, approval="معاينة", preview_approved=True)
    fx = Fake()
    fx.merge_state, fx.conflicted, fx.main_head = "OPEN", True, "h2"
    fx.close_pr = lambda tree, pr: None
    card = {"id": "W-20261104-901", "approval": "معاينة", "runner_resume": {"stage": "merged_wait", "branch": "b"}}
    try:
        runner.merge_and_publish(card, fx, lp, "t", 7)
    except runner.RunnerError as exc:
        assert "لا يُحلّ آليًّا" in str(exc)
    else:
        raise AssertionError("بطاقة المعاينة المتعارضة لا تُدمج فيها main")
    assert not getattr(fx, "main_merges", [])


def _git_repo_with_conflict(tmp_path, ours_extra=""):
    import subprocess

    def g(cwd, *a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.hooksPath=/dev/null", *a], cwd=cwd, check=True, capture_output=True)
    origin, tree = tmp_path / "origin.git", tmp_path / "tree"
    g(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    g(tmp_path, "clone", "-q", str(origin), str(tree))
    (tree / "requirements.txt").write_text(BASE_REQ, encoding="utf-8", newline="\n")
    g(tree, "add", "."), g(tree, "commit", "-qm", "base"), g(tree, "push", "-q", "origin", "HEAD:main")
    g(tree, "checkout", "-qb", "card")
    (tree / "requirements.txt").write_text(BASE_REQ.replace("playwright==1.64.1", "playwright==1.65.2") + ours_extra, encoding="utf-8", newline="\n")
    g(tree, "commit", "-qam", "ours"), g(tree, "push", "-q", "origin", "card")
    g(tree, "checkout", "-q", "main")
    (tree / "requirements.txt").write_text(BASE_REQ.replace("platformdirs==4.14.0", "platformdirs==4.15.0").replace("pluggy==1.7.0", "pluggy==1.8.0"), encoding="utf-8", newline="\n")
    g(tree, "commit", "-qam", "theirs"), g(tree, "push", "-q", "origin", "main")
    g(tree, "checkout", "-q", "card")
    for k, v in (("user.name", "t"), ("user.email", "t@t"), ("core.hooksPath", "/dev/null")):
        g(tree, "config", k, v)
    return origin, tree


def test_merge_main_resolves_a_pin_conflict_and_pushes_the_branch(tmp_path):
    import subprocess
    origin, tree = _git_repo_with_conflict(tmp_path)
    head = runner.Effects(CFG).merge_main(str(tree), "card")
    assert head and (tree / "requirements.txt").read_text(encoding="utf-8") == "# تعليق\nplatformdirs==4.15.0\nplaywright==1.65.2\npluggy==1.8.0\n"
    pushed = subprocess.run(["git", "rev-parse", "card"], cwd=origin, capture_output=True, text=True, check=False).stdout.strip()
    assert pushed == head


def test_merge_main_aborts_an_unresolvable_conflict_and_leaves_the_tree_clean(tmp_path):
    import subprocess
    _, tree = _git_repo_with_conflict(tmp_path, ours_extra="newpkg==1.0\n")
    before = subprocess.run(["git", "rev-parse", "HEAD"], cwd=tree, capture_output=True, text=True, check=False).stdout
    assert runner.Effects(CFG).merge_main(str(tree), "card") == ""
    st = subprocess.run(["git", "status", "--porcelain"], cwd=tree, capture_output=True, text=True, check=False).stdout
    assert st == "" and subprocess.run(["git", "rev-parse", "HEAD"], cwd=tree, capture_output=True, text=True, check=False).stdout == before


# ─── خطُّ أساس الأسرار المتعارض (#1636، 2026-12-08) ───

def _sb(results: dict, at: str = "2026-12-06T01:00:00Z", version: str = "1.5.0") -> str:
    """نصُّ .secrets.baseline كما يكتبه detect-secrets (indent=2 وسطرٌ أخير)."""
    import json
    return json.dumps({"version": version, "results": results, "generated_at": at}, indent=2) + "\n"


SB_A, SB_B = [{"type": "Secret Keyword", "line_number": 1}], [{"type": "Secret Keyword", "line_number": 5}]


def test_merge_secrets_baseline_takes_each_side_files_and_refuses_overlap():
    import json
    base = _sb({"a.py": SB_A, "b.py": SB_B})
    a2, b2 = [dict(SB_A[0], line_number=9)], [dict(SB_B[0], line_number=7)]
    ours = _sb({"a.py": a2, "b.py": SB_B, "c.py": SB_A}, at="2026-12-08T17:49:09Z")
    theirs = _sb({"a.py": SB_A, "b.py": b2}, at="2026-12-08T15:47:54Z")
    merged = runner.merge_secrets_baseline(base, ours, theirs)
    assert merged == _sb({"a.py": a2, "b.py": b2, "c.py": SB_A}, at="2026-12-08T17:49:09Z")  # كلُّ طرفٍ ملفّاتُه، والتاريخُ الأحدث
    assert list(json.loads(merged)["results"]) == ["a.py", "b.py", "c.py"]  # مرتّبٌ كما يكتبه detect-secrets
    assert "b.py" not in json.loads(runner.merge_secrets_baseline(base, _sb({"a.py": SB_A}), base))["results"]  # حذفُ الفرع يبقى
    assert runner.merge_secrets_baseline(base, ours, _sb({"a.py": [dict(SB_A[0], line_number=3)], "b.py": SB_B})) is None  # الملفُّ نفسه بطرفين
    assert runner.merge_secrets_baseline(base, ours, _sb({"a.py": a2, "b.py": SB_B})) is not None  # التغييرُ نفسه بطرفين
    assert runner.merge_secrets_baseline(base, _sb({"a.py": SB_A, "b.py": SB_B}, version="1.6.0"),
                                         _sb({"a.py": SB_A, "b.py": SB_B}, version="1.7.0")) is None  # إصداران مختلفان
    assert runner.merge_secrets_baseline(base, "{مكسور", theirs) is None


def test_merge_main_resolves_a_secrets_baseline_conflict_and_pushes_the_branch(tmp_path):
    import subprocess

    def g(cwd, *a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.hooksPath=/dev/null", *a], cwd=cwd, check=True, capture_output=True)
    origin, tree = tmp_path / "origin.git", tmp_path / "tree"
    g(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    g(tmp_path, "clone", "-q", str(origin), str(tree))
    sb = tree / ".secrets.baseline"
    sb.write_text(_sb({"a.py": SB_A, "b.py": SB_B}), encoding="utf-8", newline="\n")
    g(tree, "add", "."), g(tree, "commit", "-qm", "base"), g(tree, "push", "-q", "origin", "HEAD:main")
    g(tree, "checkout", "-qb", "card")
    sb.write_text(_sb({"a.py": [dict(SB_A[0], line_number=9)], "b.py": SB_B}, at="2026-12-08T17:00:00Z"), encoding="utf-8", newline="\n")
    g(tree, "commit", "-qam", "ours"), g(tree, "push", "-q", "origin", "card")
    g(tree, "checkout", "-q", "main")
    sb.write_text(_sb({"a.py": SB_A, "b.py": [dict(SB_B[0], line_number=7)]}, at="2026-12-08T15:00:00Z"), encoding="utf-8", newline="\n")
    g(tree, "commit", "-qam", "theirs"), g(tree, "push", "-q", "origin", "main")
    g(tree, "checkout", "-q", "card")
    for k, v in (("user.name", "t"), ("user.email", "t@t"), ("core.hooksPath", "/dev/null")):
        g(tree, "config", k, v)
    head = runner.Effects(CFG).merge_main(str(tree), "card")
    want = _sb({"a.py": [dict(SB_A[0], line_number=9)], "b.py": [dict(SB_B[0], line_number=7)]}, at="2026-12-08T17:00:00Z")
    assert head and sb.read_text(encoding="utf-8") == want
    assert subprocess.run(["git", "rev-parse", "card"], cwd=origin, capture_output=True, text=True, check=False).stdout.strip() == head


def test_a_conflicted_pr_waiting_for_the_gate_label_gets_main_merged(env):
    """#1636: وسمُ المالك وُضع والطلبُ متعارض، وGitHub لا يشغّل الحارسَ على طلبٍ متعارض؛ فلا يُنتظر الوسمُ بل يُدمج main."""
    lp, lock = env
    _card(lp)
    fx = Fake()
    fx.ci, fx.failed, fx.conflicted, fx.main_head = "red", [runner.GATE_LABEL_CHECK], True, "h2"
    closed = []
    fx.close_pr = lambda tree, pr: closed.append(pr)
    assert runner.run_cycle(CFG, fx, lp, lock) == "waiting_ci" and fx.main_merges and not closed
    r = _state(lp)["runner_resume"]
    assert r["head"] == "h2" and r["main_syncs"] == 1 and fx.runs == 1  # بلا نموذج
    fx.main_head = ""  # تعارضٌ تجدّد ولا يُحلّ آليًّا: يُغلق كما في الطابور
    runner.run_cycle(CFG, fx, lp, lock)
    assert closed and _state(lp)["state"] == "closed"


# ─── منعُ الدوران وعقدُ الإنجاز (أفكار aitmpl، 2026-11-20) ───

def test_spin_reason_catches_repeat_and_oscillation_only():
    a, b = ("tests/a.py::t",), ("tests/b.py::t",)
    assert runner.spin_reason(a, a, {a}) == "الفشل نفسه مرتين"
    assert runner.spin_reason(a, b, {a, b}).startswith("تذبذب")
    assert runner.spin_reason(b, a, {a}) == ""
    assert runner.spin_reason((), (), {a}) == ""


def test_oscillating_failures_close_on_the_third_round(env):
    lp, lock = env
    _card(lp)
    fx = Logs("FAILED tests/a.py::t", "FAILED tests/b.py::t", "FAILED tests/a.py::t", "ok")
    assert runner.run_cycle(CFG, fx, lp, lock) == "referred" and fx.runs == 3
    assert "تذبذب" in runner.OWNER_QUEUE.read_text(encoding="utf-8")


def test_same_review_gap_twice_closes_without_running_to_the_cap(env):
    lp, lock = env
    _card(lp, size="متوسط")
    fx = Fake()
    fx.review_q = [["حذف الخطّاف"]]
    assert runner.run_cycle(CFG, fx, lp, lock) == "referred" and fx.runs == 2 < runner.MAX_ROUNDS


def test_gaps_fingerprint_ignores_order_and_blanks():
    assert runner.gaps_fingerprint(["ب", "أ", " "]) == runner.gaps_fingerprint(["أ", "ب"]) == ("معيار: أ", "معيار: ب")


def test_contract_is_wanted_only_for_reviewed_sizes():
    assert runner.contract_wanted({"runner_size": "متوسط", "accept": ["أ"]})
    assert not runner.contract_wanted({"runner_size": "صغير", "accept": ["أ"]})
    assert not runner.contract_wanted({"runner_size": "متوسط", "accept": "نصّ"})
    assert "عقد الإنجاز" in runner.brief({"id": "W-1", "runner_size": "متوسط", "accept": ["أ"]}, [])
    assert "عقد الإنجاز" not in runner.brief({"id": "W-1", "runner_size": "صغير", "accept": ["أ"]}, [])


def test_contract_gaps_check_cited_tests_exist(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_x.py").write_text("def test_ok():\n    pass\n", encoding="utf-8")
    card = {"runner_size": "كبير", "accept": ["أ", "ب", "ج"]}
    good = "تم\nعقد الإنجاز:\n- م1: tests/test_x.py::test_ok\n- م2: لا اختبار — تغيير نصّ ظاهر فقط\n- م3: tests/test_x.py::test_ok"
    assert runner.contract_gaps(card, good, str(tmp_path)) == []
    bad = "عقد الإنجاز:\n- م1: tests/test_x.py::test_missing\n- م2: لا اختبار\n"
    gaps = runner.contract_gaps(card, bad, str(tmp_path))
    assert any("test_missing" in g for g in gaps) and any(g.startswith("م2:") for g in gaps) and any(g.startswith("م3 ") for g in gaps)
    assert runner.contract_gaps(card, "تم", str(tmp_path)) == ["لم يُكتب «عقد الإنجاز» في آخر الجواب"]
    assert runner.contract_gaps({"runner_size": "صغير", "accept": ["أ"]}, "تم", str(tmp_path)) == []


def test_contract_accepts_a_cited_test_class_and_class_method(tmp_path):
    # W-20261123-001 (2026-11-23): ذكرت صنفَ اختباراتها فقال الفحصُ «غير موجود» وهو في الشجرة
    (tmp_path / "tests").mkdir()
    body = "class TestThing:\n    def test_a(self):\n        pass\n"
    (tmp_path / "tests" / "test_x.py").write_text(body, encoding="utf-8")
    card = {"runner_size": "كبير", "accept": ["أ", "ب", "ج"]}
    good = "عقد الإنجاز:\n- م1: tests/test_x.py::TestThing\n- م2: tests/test_x.py::TestThing::test_a\n- م3: tests/test_x.py::TestThing"
    assert runner.contract_gaps(card, good, str(tmp_path)) == []
    bad = "عقد الإنجاز:\n- م1: tests/test_x.py::TestOther\n- م2: tests/test_x.py::TestThing::test_b\n- م3: tests/test_x.py::TestThing"
    gaps = runner.contract_gaps(card, bad, str(tmp_path))
    assert [g[:2] for g in gaps] == ["م1", "م2"]


def test_missing_contract_sends_the_model_back_then_passes(env):
    lp, lock = env
    _card(lp, size="متوسط")
    answers = ["تم بلا عقد", "تم\nعقد الإنجاز:\n- م1: لا اختبار — منفّذ وهميّ"]

    class Forgetful(Fake):
        def run_model(self, tree, prompt, model, budget):
            self.answer = answers.pop(0) if len(answers) > 1 else answers[0]
            return super().run_model(tree, prompt, model, budget)

    fx = Forgetful()
    assert runner.run_cycle(CFG, fx, lp, lock) == "published" and fx.runs == 2 and fx.reviews == 1


def test_reviewer_sees_the_contract_as_a_claim():
    card = {"problem": "م", "accept": ["أ"], "completion_contract": "عقد الإنجاز:\n- م1: tests/t.py::test_a"}
    text = runner.review_prompt(card, ["a.py"], "diff")
    assert "tests/t.py::test_a" in text and "ادّعاء" in text
    assert "عقد الإنجاز" not in runner.review_prompt({"problem": "م", "accept": ["أ"]}, ["a.py"], "diff")


def test_agent_env_carries_every_key_the_testing_settings_require():
    """W-20261125-007: توقّف pytest عند المنفّذ لغياب FERNET_KEY فعُدّلت بلا فحص."""
    assert {"DJANGO_SETTINGS_MODULE", "SECRET_KEY", "FERNET_KEY", "EXCEL_PROTECTION_PASSWORD"} <= set(runner.AGENT_ENV)


def test_regenerate_builds_icons_in_the_container_only_when_the_request_declares_them(tmp_path, monkeypatch):
    # W-20261126-004 إلى 007: المنفّذ يعدّل المولّد ولا يستطيع تشغيله على الجهاز
    gen = tmp_path / runner.ICONS_GENERATOR
    gen.parent.mkdir(parents=True)
    gen.write_text("", encoding="utf-8")
    icon = "static/icons/v7/favicon.png"
    fx, seen = _regen_fx(tmp_path, monkeypatch, [runner.ICONS_GENERATOR])
    assert fx.regenerate(str(tmp_path)) == [] and seen == []  # لم تُعلَن الأيقونات
    fx, seen = _regen_fx(tmp_path, monkeypatch, [runner.ICONS_GENERATOR], lambda st: st["files"].append(icon))
    assert fx.regenerate(str(tmp_path), [runner.ICONS_GENERATOR, icon]) == [icon]
    assert seen[0][-1] == runner.REGEN_ICONS and "--network" in seen[0]
    assert runner.REGEN_ICONS.endswith("python manage.py build_app_icons") and "FERNET_KEY=" in runner.REGEN_ICONS


def test_the_agent_gets_no_manage_command():
    assert not [a for a in runner.DEFAULT_CONFIG["allowed_tools"] if "manage.py" in a]


# فحصُ تطبيقٍ معلَّق (CodeQL) لا يُعامَل كتشغيلٍ في Actions، ويُبلَّغ به المالكُ مرّةً لكلّ رأس (#1588 و#1589، 2026-12-02)
_ACTIONS_LINK = "https://github.com/o/r/actions/runs/42/job/7"
_APP_LINK = "https://github.com/o/r/runs/143616963819"


def _gh(rows, run_status="completed", calls=None):
    """sh مزيّفٌ يفرّق بين الأوامر: قائمةُ الفحوص، وحالةُ التشغيل، وإعادتُه (تُسجَّل في calls)."""
    calls = [] if calls is None else calls

    def fake(cmd, *a, **k):
        calls.append(cmd)
        if cmd[:3] == ["gh", "pr", "checks"]:
            out = rows if isinstance(rows, str) else runner.json.dumps(rows)
        elif cmd[:3] == ["gh", "run", "view"]:
            out = run_status
        else:
            out = ""
        return runner.subprocess.CompletedProcess(cmd, 0, out, "")
    return fake, calls


def test_unstick_reruns_a_finished_actions_run(monkeypatch):
    fake, calls = _gh([{"name": "e2e", "bucket": "pending", "link": _ACTIONS_LINK}])
    monkeypatch.setattr(runner, "sh", fake)
    runner.Effects(CFG).unstick_pending(".", 1)
    assert ["gh", "run", "rerun", "42"] in calls


def test_unstick_never_passes_a_check_run_id_to_gh_run(monkeypatch):
    fake, calls = _gh([{"name": "CodeQL", "bucket": "pending", "link": _APP_LINK}])
    monkeypatch.setattr(runner, "sh", fake)
    runner.Effects(CFG).unstick_pending(".", 1)
    assert not [c for c in calls if c[:2] == ["gh", "run"]]


def test_unstick_leaves_a_running_actions_run(monkeypatch):
    fake, calls = _gh([{"name": "e2e", "bucket": "pending", "link": _ACTIONS_LINK}], run_status="in_progress")
    monkeypatch.setattr(runner, "sh", fake)
    runner.Effects(CFG).unstick_pending(".", 1)
    assert ["gh", "run", "rerun", "42"] not in calls


@pytest.mark.parametrize("rows", ["", "not json", "{}", [{"name": "x", "bucket": "pass", "link": _APP_LINK}]])
def test_pending_app_checks_is_empty_on_failed_or_green_reply(monkeypatch, rows):
    fake, calls = _gh(rows)
    monkeypatch.setattr(runner, "sh", fake)
    fx = runner.Effects(CFG)
    assert fx.pending_app_checks(".", 1) == []
    fx.unstick_pending(".", 1)
    assert not [c for c in calls if c[:2] == ["gh", "run"]]


def test_pending_app_checks_names_only_non_actions_checks(monkeypatch):
    fake, _ = _gh([{"name": "CodeQL", "bucket": "pending", "link": _APP_LINK},
                   {"name": "e2e", "bucket": "pending", "link": _ACTIONS_LINK},
                   {"name": "Ruff", "bucket": "pass", "link": _APP_LINK}])
    monkeypatch.setattr(runner, "sh", fake)
    assert runner.Effects(CFG).pending_app_checks(".", 1) == ["CodeQL"]


def _waiting_card(env, since, told=None):
    lp, _ = env
    _card(lp)
    ledger.append_event("update", "W-20261104-901", {"waiting": {"stage": "waiting_ci", "text": "x", "since": since}}, lp)
    if told:
        ledger.append_event("update", "W-20261104-901", {"stuck_check_told": told}, lp)
    return lp, _state(lp)


def _queue_text():
    q = runner.OWNER_QUEUE
    return q.read_text(encoding="utf-8") if q.exists() else ""


def test_a_long_stuck_app_check_is_told_once_per_head(env):
    lp, card = _waiting_card(env, since=1000)
    fx = Fake()
    fx.app_pending = ["CodeQL"]
    def now():
        return 1000 + runner.STUCK_APP_CHECK_S + 60
    runner.tell_stuck_check(card, fx, lp, "/t", 1589, "h1", now=now)
    assert _queue_text().count("CodeQL") == 1 and "1589" in _queue_text()
    card = _state(lp)
    assert card["stuck_check_told"] == "h1"
    runner.tell_stuck_check(card, fx, lp, "/t", 1589, "h1", now=now)
    assert _queue_text().count("CodeQL") == 1
    runner.tell_stuck_check(card, fx, lp, "/t", 1589, "h2", now=now)  # رأسٌ جديد: يُقال مرّةً أخرى
    assert _queue_text().count("CodeQL") == 2


def test_a_short_wait_or_no_app_check_tells_nothing(env):
    lp, card = _waiting_card(env, since=1000)
    fx = Fake()
    fx.app_pending = ["CodeQL"]
    runner.tell_stuck_check(card, fx, lp, "/t", 1, "h1", now=lambda: 1000 + runner.STUCK_APP_CHECK_S - 60)
    fx.app_pending = []
    runner.tell_stuck_check(card, fx, lp, "/t", 1, "h1", now=lambda: 1000 + runner.STUCK_APP_CHECK_S + 60)
    assert _queue_text() == ""
    assert "stuck_check_told" not in _state(lp)


# ───────── REP-08: فرعُ المشغّل المحلّيّ يُحذف بعد دمج طلبه ─────────
def test_publishing_drops_the_runner_branch_after_removing_its_tree(env):
    lp, _ = env
    card = _owner_merge_card(lp)
    card["owner_action"] = {"kind": "merge", "pr": 7, "head": "h1", "since": 1, "told": 1, "reason": MIG}
    fx = _OwnerMerge(gate=False)
    assert runner.resume(card, CFG, fx, lp) == "published"
    assert fx.removed and fx.dropped == ("b", "h1")


def test_a_pr_closed_without_merge_keeps_the_runner_branch(env):
    lp, _ = env
    card = _owner_merge_card(lp)
    card["owner_action"] = {"kind": "merge", "pr": 7, "head": "h1", "since": 1, "told": 1, "reason": MIG}
    fx = _OwnerMerge(gate=False)
    fx.merge_state = "CLOSED"
    assert runner.resume(card, CFG, fx, lp) == "referred"
    assert fx.removed and not hasattr(fx, "dropped")


def _branch_repo(tmp_path):
    import os
    import subprocess

    repo = tmp_path / "repo"
    repo.mkdir()
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@x", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@x"}
    run = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True, text=True, env=env)
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    (repo / "a.txt").write_text("1", encoding="utf-8")
    run("add", "a.txt")
    run("commit", "-q", "-m", "x")
    return repo, run


def test_drop_merged_branch_deletes_only_a_runner_branch_at_the_merged_head(tmp_path):
    repo, run = _branch_repo(tmp_path)
    head = run("rev-parse", "HEAD").stdout.strip()
    for name in ("claude/runner-w-1", "claude/runner-w-2", "feat/x"):
        run("branch", name)
    run("checkout", "-q", "claude/runner-w-2")
    (repo / "a.txt").write_text("2", encoding="utf-8")
    run("commit", "-q", "-am", "local")  # إيداعٌ محلّيٌّ بعد الرأس المدموج
    run("checkout", "-q", "main")
    fx = runner.Effects({**CFG, "repo": str(repo)})
    assert fx.drop_merged_branch("claude/runner-w-1", head) is True
    assert fx.drop_merged_branch("claude/runner-w-2", head) is False  # طرفُه تقدّم: لا يُمسّ
    assert fx.drop_merged_branch("feat/x", head) is False  # ليس من صنع المشغّل
    assert fx.drop_merged_branch("claude/runner-w-9", head) is False  # غيرُ موجود
    left = run("branch", "--format=%(refname:short)").stdout.split()
    assert "claude/runner-w-1" not in left and {"claude/runner-w-2", "feat/x"} <= set(left)
