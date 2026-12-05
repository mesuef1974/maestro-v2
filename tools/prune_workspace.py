#!/usr/bin/env python3
"""تقليمُ مخلّفات العمل (W-20261014-001، أمر المالك 2026-10-14) — عرضٌ افتراضيّاً و`--apply` للحذف.

    python prune_workspace.py                    عرضٌ بالأحجام لكلّ فئة (لا يحذف)
    python prune_workspace.py --apply            يحذف ما يحقّق الشروط (evidence وtmp_reports وsession_dbs وnetworks)
    python prune_workspace.py --json             إخراج آليّ
    python prune_workspace.py --weekly           --apply مرّةً في الأسبوع؛ يستدعيه المشغّل في كلّ دورة (قرار المالك 2026-12-05)

الفئات:
  evidence  لقطات/مرفقات رأسٍ قديمٍ لبطاقةٍ منشورة؛ يُبقى manifest.json وكلُّ ملفٍّ نصّيّ (md/txt/json).
  tmp       مجلّد tmp_reports.
  worktrees (عرضٌ فقط) شجراتُ العمل الخالية من تعديلاتٍ وفرعُها مدموجٌ في main — يُحذف بـ`git worktree remove` يدويّاً.
  containers(عرضٌ فقط) حاوياتُ جلساتٍ متوقّفة (Exited).
  session_dbs قواعدُ Postgres للجلسات والاختبار التي لا شجرةَ عملٍ لها ولا اتصالَ بها — تُحذف بـ`--apply`
             (W-20261014-028). القواعدُ نفسُها التي شغّلها المالك في سكربت REP-09 (2026-12-05):
             - القاعدةُ لشجرةٍ مسجّلةٍ إن طابق لبُّها (الاسمُ بلا test_ss_/test_/ss_ ولا _preview/_pv) اسمَ الشجرة،
               أو كان أحدُهما بادئةَ الآخر وطولُ اللبّ ستّةُ محارف فأكثر. فقاعدةُ التثبيت ss_<شجرة>_preview
               وخانةُ المشغّل وقاعدةُ اختبارٍ اشتُقّت من اسم جلسةٍ أقصر تبقى ما دامت شجرتُها.
             - لا تُمسّ: postgres وtemplate0/1 وshschool_db وss_preview_base وss_integration_preview وss_main_preview
               وss_base_*، وكلُّ اسمٍ في preview-state/pin_db، وقيمةُ DB_NAME في .env الجذر وشجرة المعاينة،
               وكلُّ اسمٍ فيه prod، والمعلَّقُ بقرار المالك في projects/schoolos/prune_hold.json.
             - أجيالُ المعاينة ss_main_preview_g<N>: يُحذف الأقدمُ من الجاري (preview-state/db_gen) وحده؛
               والجاري مجهولاً لا يُحذف منها شيء.
  networks  شبكاتُ docker لأشجارٍ زالت (runner-runner-w-…-net وschoolos-<شجرة>_default) بلا حاويةٍ عليها،
             وعمرُها ساعةٌ فأكثر — تُحذف بـ`--apply` (`docker network rm` يرفض شبكةً عليها حاوية).

الأمان: داخل الجذر فقط؛ لا روابطَ رمزيّة؛ لا يمسّ رأساً معتمداً لم يُنشر؛ ترفض ما حالتُه مجهولةٌ في الدفتر؛
سماحُ الرأس الأخير ثلاثةُ أيّام؛ سجلٌّ بالأحجام في prune_log.jsonl.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = ROOT / "evidence"
TMP = ROOT / "tmp_reports"
LOG = ROOT / "prune_log.jsonl"
GRACE_DAYS = 3
#: يجوز تقليمُ مرفقات البطاقة بعد تأكّد النشر فقط (published: دُمجت ونُشرت وتُحقّق من الإنتاج) — أمر المالك 2026-10-14.
PRUNABLE_STATES = {"published"}
#: ملفّاتٌ تبقى دائماً.
KEEP_NAMES = {"manifest.json"}
KEEP_SUFFIX = {".md", ".txt", ".json"}


def _size(path: Path) -> int:
    try:
        return path.lstat().st_size
    except OSError:
        return 0


def _inside(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return not path.is_symlink()
    except (ValueError, OSError):
        return False


def card_states() -> dict[str, str]:
    """حالةُ كلّ بطاقةٍ من الدفتر؛ فشلُ القراءة = قاموسٌ فارغٌ فتُرفض كلُّ البطاقات (مجهولة)."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import ledger

        return {k: v.get("state", "") for k, v in ledger.reduce_state(ledger.load_events()).items()}
    except Exception:  # noqa: BLE001 — الدفترُ غائب ⇒ لا حذف
        return {}


def scan_evidence(states: dict[str, str], now: float | None = None, root: Path = EVIDENCE) -> dict:
    now = now or time.time()
    cut = now - GRACE_DAYS * 86400
    out = {"files": [], "bytes": 0, "skipped_unknown": [], "skipped_state": []}
    if not root.exists():
        return out
    for card in sorted(p for p in root.iterdir() if p.is_dir() and not p.is_symlink()):
        state = states.get(card.name)
        if state is None:
            out["skipped_unknown"].append(card.name)
            continue
        if state not in PRUNABLE_STATES:
            out["skipped_state"].append(f"{card.name}:{state}")
            continue
        heads = sorted((h for h in card.iterdir() if h.is_dir() and not h.is_symlink()), key=lambda h: h.stat().st_mtime)
        for i, head in enumerate(heads):
            newest = i == len(heads) - 1
            if newest and head.stat().st_mtime > cut:
                continue  # سماحُ الرأس الأخير
            for f in head.rglob("*"):
                if not f.is_file() or f.is_symlink() or not _inside(f, root):
                    continue
                if f.name in KEEP_NAMES or f.suffix.lower() in KEEP_SUFFIX:
                    continue
                out["files"].append(str(f))
                out["bytes"] += _size(f)
    return out


def scan_tmp(root: Path = TMP) -> dict:
    files, total = [], 0
    if root.exists() and not root.is_symlink():
        for f in root.rglob("*"):
            if f.is_file() and not f.is_symlink() and _inside(f, root):
                files.append(str(f))
                total += _size(f)
    return {"files": files, "bytes": total}


def _git(*args: str, cwd: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", timeout=60).stdout


def scan_worktrees(repo: str = "D:/shschool_mvp") -> dict:
    """عرضٌ فقط: شجراتٌ نظيفةٌ فرعُها مدموجٌ في origin/main."""
    out = {"candidates": [], "bytes": 0}
    try:
        merged = {b.strip().lstrip("*+ ") for b in _git("branch", "--merged", "origin/main", cwd=repo).splitlines()}
        cur, branch = None, None
        for line in _git("worktree", "list", "--porcelain", cwd=repo).splitlines() + [""]:
            if line.startswith("worktree "):
                cur = line[9:]
            elif line.startswith("branch "):
                branch = line[7:].removeprefix("refs/heads/")
            elif not line and cur:
                if branch and branch in merged and ".claude/worktrees" in cur.replace("\\", "/"):
                    if not _git("status", "--porcelain", cwd=cur).strip():
                        size = sum(_size(Path(r) / f) for r, _d, fs in os.walk(cur) for f in fs)
                        out["candidates"].append({"path": cur, "branch": branch, "bytes": size})
                        out["bytes"] += size
                cur, branch = None, None
    except Exception:  # noqa: BLE001 — فئةُ عرضٍ فقط
        pass
    return out


def scan_containers() -> dict:
    try:
        r = subprocess.run(["docker", "ps", "-a", "--filter", "status=exited", "--format", "{{.Names}}"],
                           capture_output=True, text=True, timeout=30)
        names = [n for n in r.stdout.split() if n.startswith("schoolos-")]
    except Exception:  # noqa: BLE001
        names = []
    return {"names": names}


DB_CONTAINER = "shschool-dev-db"
REPO = "D:/shschool_mvp"
MAIN_PREVIEW = REPO + "/.claude/worktrees/main-preview"
#: لا تُحذف قطّ: المعاينةُ المركزيّة وبذرتُها والقواعدُ الأساس والنظام (كقائمة سكربت REP-09 الذي شغّله المالك 2026-12-05).
PROTECTED_DB = re.compile(r"^(ss_main_preview|ss_integration_preview|ss_preview_base|ss_base_.*|postgres|shschool_db|template[01])$")
PREVIEW_GEN_DB = re.compile(r"^ss_main_preview_g(\d+)$")
SESSION_DB = re.compile(r"^(test_)?ss_[a-z0-9_]+$")
#: قواعدُ اختبارٍ بلا بادئة ss_ (test_db وأمثالها): Django يعيد إنشاءها، فتُحذف إن لم تكن لها شجرةٌ ولا اتصال.
TEST_DB = re.compile(r"^(test_[a-z0-9_]+|[a-z0-9_]+_test)$")
SAFE_NAME = re.compile(r"^[a-z0-9_]+$")
#: أسماءٌ علّقها المالك حتى يقرّر فيها (بياناتُ أعمالٍ زائدةٌ على المصدر)؛ حذفُ سطرٍ منها قرارُه وحده.
HOLD_FILE = ROOT / "projects" / "schoolos" / "prune_hold.json"
#: أقصرُ لبٍّ يُطابَق ببادئة؛ ما دونه (test_db لبُّه db) يُطابَق بالاسم كاملاً فقط.
MIN_CORE = 6


def tree_slug(path: str) -> str:
    """اسمُ القاعدة من اسم الشجرة كما يشتقّه scripts/session-db.sh (حروفٌ وأرقام، 40 محرفاً، دون شرطةٍ سفليّةٍ أخيرة)."""
    slug = (re.sub(r"[^a-z0-9]", "_", Path(path).name.lower()) + "_")[:40]
    return slug[:-1] if slug.endswith("_") else slug


def _psql(sql: str, container: str = DB_CONTAINER) -> list[str]:
    r = subprocess.run(
        ["docker", "exec", container, "sh", "-c", 'psql -U "$POSTGRES_USER" -d postgres -v ON_ERROR_STOP=1 -tAF "|" -c "$0"', sql],
        capture_output=True, text=True, encoding="utf-8", timeout=60,
    )
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or "psql failed")
    return [ln for ln in r.stdout.splitlines() if ln.strip()]


def live_tree_paths(repo: str = REPO) -> list[str]:
    """مساراتُ كلّ الأشجار المسجَّلة (الرئيسةُ وشجراتُ العمل)؛ فشلُ القراءة يرفع خطأً فلا حذفَ على أساس قائمةٍ فارغة."""
    out = subprocess.run(["git", "worktree", "list", "--porcelain"], cwd=repo, capture_output=True, text=True, encoding="utf-8", timeout=60)
    if out.returncode != 0:
        raise RuntimeError("git worktree list failed")
    paths = [ln[9:] for ln in out.stdout.splitlines() if ln.startswith("worktree ")]
    if not paths:
        raise RuntimeError("no worktrees listed")
    return paths


def live_tree_slugs(repo: str = REPO) -> set[str]:
    return {tree_slug(p) for p in live_tree_paths(repo)}


def db_core(name: str) -> str:
    """لبُّ اسم القاعدة: بلا البادئة (test_ss_ أو test_ أو ss_) ولا اللاحقة (_preview للتثبيت وخانة المشغّل، أو _pv)."""
    return re.sub(r"(_preview|_pv)$", "", re.sub(r"^(test_ss_|test_|ss_)", "", name))


def tree_for_db(name: str, slugs: set[str]) -> str | None:
    """الشجرةُ المسجَّلة التي تخصّ القاعدة. متحفّظة: الاسمُ نفسُه، أو بادئةٌ في أيّ الاتّجاهين ولبٌّ من ستّة محارف فأكثر
    (test_ss_determined_golick لشجرة determined-golick-5f772e اشتُقّت من اسم جلسةٍ أقصر من اسم الشجرة)."""
    core = db_core(name)
    for s in sorted(slugs):
        if s == core or (len(core) >= MIN_CORE and (s.startswith(core) or core.startswith(s + "_"))):
            return s
    return None


def preview_state(main_preview: str = MAIN_PREVIEW) -> Path | None:
    """مجلّدُ preview-state لشجرة المعاينة المركزيّة (فيه db_gen وpin_db)، أو None إن تعذّر."""
    if not Path(main_preview).is_dir():
        return None
    gd = _git("rev-parse", "--absolute-git-dir", cwd=main_preview).strip()
    return Path(gd) / "preview-state" if gd else None


def current_gen(state: Path | None) -> int | None:
    """جيلُ قاعدة المعاينة الجاري كما يكتبه scripts/preview.sh؛ None إن لم يُقرأ فلا يُحذف جيلٌ قطّ."""
    if state is None:
        return None
    try:
        v = (state / "db_gen").read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return int(v) if v.isdigit() else None


def dynamic_protected(repo: str = REPO, state: Path | None = None) -> set[str]:
    """محميّاتُ لحظة الفحص: كلُّ ss_* في preview-state/pin_db، وقيمةُ DB_NAME في .env الجذر وشجرة المعاينة (تُقرأ ولا تُطبع)."""
    out: set[str] = set()
    if state is not None:
        try:
            out |= set(re.findall(r"\bss_[a-z0-9_]+\b", (state / "pin_db").read_text(encoding="utf-8")))
        except OSError:
            pass
    for env in (Path(repo) / ".env", Path(repo) / ".claude" / "worktrees" / "main-preview" / ".env"):
        try:
            lines = env.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for ln in lines:
            m = re.match(r"""\s*DB_NAME\s*=\s*["']?([^"'\s#]+)""", ln)
            if m:
                out.add(m.group(1))
                break
    return out


def held_names(path: Path = HOLD_FILE) -> set[str]:
    """أسماءُ القواعد المعلَّقة بقرار المالك. الملفُّ متتبَّع، فغيابُه أو تلفُه يرفع خطأً فلا حذفَ على قائمةٍ ناقصة."""
    return {d["name"] for d in json.loads(path.read_text(encoding="utf-8"))["held"]}


def classify_session_dbs(rows: list[tuple[str, int, int]], slugs: set[str], protected: set[str] = frozenset(),
                         gen: int | None = None, held: set[str] = frozenset()) -> dict:
    """rows = (اسم، حجم بالبايت، عددُ الاتصالات). نقيّ بلا دخولٍ ولا خروج فيُختبر.

    المرشَّح: قاعدةُ جلسةٍ أو اختبارٍ بلا شجرةٍ مسجَّلةٍ ولا اتصال، أو جيلُ معاينةٍ أقدمُ من الجاري بلا اتصال.
    ويُبقى: المحميّ، وما في اسمه prod والمعلَّقُ بقرار المالك (kept_held)، وما له شجرة (kept_live)، والمتّصل (kept_connected)."""
    out = {"orphans": [], "kept_live": 0, "kept_connected": [], "kept_held": [], "preview_gens": {"count": 0, "bytes": 0},
           "bytes": 0, "gen": gen}
    for name, size, conns in rows:
        gm = PREVIEW_GEN_DB.match(name)
        if gm:
            out["preview_gens"]["count"] += 1
            out["preview_gens"]["bytes"] += size
        if PROTECTED_DB.match(name) or name in protected or not SAFE_NAME.match(name):
            continue
        if gm:
            if gen is None or int(gm.group(1)) >= gen:
                continue
        elif not (SESSION_DB.match(name) or TEST_DB.match(name)):
            continue
        elif "prod" in name or name in held:
            out["kept_held"].append(name)
            continue
        elif tree_for_db(name, slugs):
            out["kept_live"] += 1
            continue
        if conns > 0:
            out["kept_connected"].append(name)
        else:
            out["orphans"].append({"name": name, "bytes": size})
            out["bytes"] += size
    return out


def scan_session_dbs(repo: str = REPO, container: str = DB_CONTAINER) -> dict:
    """عرضٌ: قواعدُ جلساتٍ بلا شجرةٍ ولا اتصال. فشلُ docker أو git أو ملفّ التعليق ⇒ خطأٌ مسجَّلٌ بلا حذف."""
    try:
        rows = [
            (n, int(sz), int(c))
            for n, sz, c in (
                ln.split("|")
                for ln in _psql(
                    "select d.datname, pg_database_size(d.datname), "
                    "(select count(*) from pg_stat_activity a where a.datname=d.datname) from pg_database d",
                    container,
                )
            )
        ]
        state = preview_state()
        res = classify_session_dbs(rows, live_tree_slugs(repo), dynamic_protected(repo, state), current_gen(state), held_names())
        res["error"] = None
        return res
    except Exception as e:  # noqa: BLE001 — الحاويةُ غائبةٌ أو git فاشل ⇒ لا حذف
        return classify_session_dbs([], set()) | {"error": str(e)}


def droppable(name: str, gen: int | None) -> bool:
    """حارسُ ما قبل DROP مستقلٌّ عن التصنيف: اسمٌ بالنمط الآمن، غيرُ محميٍّ ولا prod، وجيلُ معاينةٍ أقدمُ من جارٍ معروف."""
    if not SAFE_NAME.match(name) or PROTECTED_DB.match(name) or "prod" in name:
        return False
    gm = PREVIEW_GEN_DB.match(name)
    if gm:
        return gen is not None and int(gm.group(1)) < gen
    return bool(SESSION_DB.match(name) or TEST_DB.match(name))


def drop_session_dbs(orphans: list[dict], container: str = DB_CONTAINER, gen: int | None = None,
                     dropped: list[str] | None = None) -> int:
    """يعيد البايتات المحرَّرة، ويُلحق بـ dropped اسمَ كلِّ قاعدةٍ حُذفت فعلاً (للسجلّ)."""
    freed = 0
    for o in orphans:
        name = o["name"]
        if not droppable(name, gen):
            continue
        try:
            _psql(f'DROP DATABASE "{name}"', container)  # بلا FORCE: ترفضه بوستغريس إن اتّصل أحدٌ بعد الفحص
            freed += o["bytes"]
            if dropped is not None:
                dropped.append(name)
        except RuntimeError:
            pass
    return freed


#: شبكاتٌ لا تُمسّ: المعاينةُ المركزيّة والحزمةُ الأصليّة وشبكاتُ docker الأساس (كقائمة سكربت REP-09).
KEEP_NETS = {"schoolos-main-preview-net", "shschool_mvp_default", "bridge", "host", "none"}
#: شبكةُ حاوية المشغّل (container_rm في runner.py) وشبكةُ compose لشجرة جلسة؛ وما سواهما ليس لنا فلا يُمسّ.
NET_TREE = (re.compile(r"^runner-(runner-w-.+)-net$", re.IGNORECASE), re.compile(r"^schoolos-(.+)_default$"))
#: شبكةٌ أحدثُ من ساعةٍ قد تكون في طور الإقلاع قبل أن تلتحق بها حاويتُها.
NET_GRACE_S = 3600


def net_tree(net: str) -> str | None:
    """اسمُ الشجرة (بحروفٍ صغيرة) الذي تحمله الشبكة، أو None لشبكةٍ ليست من النمطين."""
    for rx in NET_TREE:
        m = rx.match(net)
        if m:
            return m.group(1).lower()
    return None


def classify_networks(nets: list[tuple[str, int, float]], trees: set[str], now: float) -> dict:
    """nets = (الاسم، عددُ الحاويات عاملةً ومتوقّفة، وقتُ الإنشاء بالثواني). trees أسماءُ الأشجار بحروفٍ صغيرة. نقيّ فيُختبر."""
    out = {"orphans": [], "kept_live": 0, "kept_used": [], "kept_young": []}
    for name, users, created in nets:
        t = net_tree(name)
        if name in KEEP_NETS or t is None:
            continue
        if t in trees:
            out["kept_live"] += 1
        elif users:
            out["kept_used"].append(name)
        elif now - created < NET_GRACE_S:
            out["kept_young"].append(name)
        else:
            out["orphans"].append(name)
    return out


def _docker(*args: str) -> str:
    r = subprocess.run(["docker", *args], capture_output=True, text=True, encoding="utf-8", timeout=60, check=False)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or "docker failed")
    return r.stdout


def scan_networks(repo: str = REPO) -> dict:
    """عرضٌ: شبكاتُ أشجارٍ زالت بلا حاوية. فشلُ docker أو git ⇒ خطأٌ مسجَّلٌ بلا حذف."""
    try:
        trees = {Path(p).name.lower() for p in live_tree_paths(repo)}
        nets = []
        for name in _docker("network", "ls", "--format", "{{.Name}}").split():
            if name in KEEP_NETS or net_tree(name) is None:
                continue
            users = len(_docker("ps", "-a", "-q", "--filter", f"network={name}").split())
            created = _docker("network", "inspect", "-f", "{{.Created.Unix}}", name).strip()
            nets.append((name, users, float(created) if created.isdigit() else time.time()))
        return classify_networks(nets, trees, time.time()) | {"error": None}
    except Exception as e:  # noqa: BLE001 — docker غائبٌ أو git فاشل ⇒ لا حذف
        return classify_networks([], set(), 0.0) | {"error": str(e)}


def remove_networks(names: list[str]) -> list[str]:
    """يعيد أسماءَ الشبكات التي حُذفت فعلاً."""
    removed = []
    for name in names:
        if name in KEEP_NETS or net_tree(name) is None:
            continue
        try:
            _docker("network", "rm", name)  # يرفضه docker إن التحقت بها حاويةٌ بعد الفحص
            removed.append(name)
        except (RuntimeError, OSError, subprocess.TimeoutExpired):
            pass
    return removed


def apply_files(files: list[str], roots: list[Path]) -> int:
    freed = 0
    for f in files:
        p = Path(f)
        if p.is_symlink() or not any(_inside(p, r) for r in roots):
            continue
        try:
            n = _size(p)
            p.unlink()
            freed += n
        except OSError:
            pass
    return freed


def run(apply: bool = False, evidence: Path = EVIDENCE, tmp: Path = TMP, states: dict | None = None,
        worktrees: bool = True, containers: bool = True, session_dbs: bool = True, networks: bool = True) -> dict:
    states = card_states() if states is None else states
    ev, tm = scan_evidence(states, root=evidence), scan_tmp(tmp)
    res = {
        "mode": "apply" if apply else "dry-run",
        "evidence": {"files": len(ev["files"]), "bytes": ev["bytes"], "skipped_unknown": ev["skipped_unknown"],
                     "skipped_state": len(ev["skipped_state"])},
        "tmp": {"files": len(tm["files"]), "bytes": tm["bytes"]},
        "worktrees": scan_worktrees() if worktrees else {"candidates": [], "bytes": 0},
        "containers": scan_containers() if containers else {"names": []},
        "session_dbs": scan_session_dbs() if session_dbs else classify_session_dbs([], set()) | {"error": None},
        "networks": scan_networks() if networks else classify_networks([], set(), 0.0) | {"error": None},
    }
    if apply:
        res["freed_bytes"] = apply_files(ev["files"], [evidence]) + apply_files(tm["files"], [tmp])
        res["dbs_dropped"] = []
        res["freed_db_bytes"] = drop_session_dbs(res["session_dbs"]["orphans"], gen=res["session_dbs"]["gen"], dropped=res["dbs_dropped"])
        res["networks_removed"] = remove_networks(res["networks"]["orphans"])
        entry = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), **{k: res[k] for k in ("evidence", "tmp", "freed_bytes", "freed_db_bytes")},
                 "session_dbs_dropped": len(res["dbs_dropped"]), "dbs_dropped": res["dbs_dropped"],
                 "networks_removed": res["networks_removed"], "kept_held": len(res["session_dbs"]["kept_held"]),
                 "errors": {k: res[k]["error"] for k in ("session_dbs", "networks") if res[k]["error"]}}
        with LOG.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + chr(10))
    return res


#: حالةُ التشغيل الأسبوعيّ خارج المستودع (كحالة ledger_offsite) فلا تتّسخ شجرةُ المشغّل.
STATE = Path(os.environ.get("PRUNE_HOME") or Path.home() / ".maestro") / "prune_state.json"
WEEK_S = 7 * 86400
RETRY_S = 3600  # فحصٌ فشل (docker متوقّف) يُعاد بعد ساعة لا في كلّ دورة
LOCK_STALE_S = 3600


def _read_state(state: Path) -> dict:
    try:
        return json.loads(state.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def due(st: dict, now: float) -> bool:
    """مستحقٌّ إن مضى أسبوعٌ على آخر تشغيلٍ تمّ فحصُه كاملاً، وساعةٌ على آخر محاولة."""
    return now - float(st.get("last_ok") or 0) >= WEEK_S and now - float(st.get("last_try") or 0) >= RETRY_S


def weekly(state: Path | None = None, now: float | None = None) -> dict | None:
    """التقليمُ الأسبوعيّ بيد المشغّل (قرار المالك 2026-12-05، بدل مهمّةٍ مجدولةٍ لم تُسجَّل قطّ): --apply بشروطه كلّها.

    قفلٌ بإنشاءٍ حصريّ فلا يتزامن تشغيلان؛ والمحاولةُ تُسجَّل قبل العمل، والنجاحُ بعده إن فُحصت القواعدُ والشبكاتُ بلا خطأ.
    يعيد None إن لم يستحقّ أو كان غيرُه جارياً."""
    state = state or STATE
    now = time.time() if now is None else now
    state.parent.mkdir(parents=True, exist_ok=True)
    lock = state.with_name(state.name + ".lock")
    try:
        if lock.exists() and time.time() - lock.stat().st_mtime > LOCK_STALE_S:
            lock.unlink()  # قفلُ تشغيلٍ سقط قبل أن يحرّره
        os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except OSError:
        return None
    try:
        st = _read_state(state)
        if not due(st, now):
            return None
        st["last_try"] = now
        state.write_text(json.dumps(st), encoding="utf-8")
        res = run(apply=True)
        if res["session_dbs"]["error"] is None and res["networks"]["error"] is None:
            st["last_ok"] = now
            state.write_text(json.dumps(st), encoding="utf-8")
        return res
    finally:
        lock.unlink(missing_ok=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--weekly", action="store_true")
    a = ap.parse_args()
    if a.weekly:
        res = weekly()
        if res is None:
            print("التقليمُ الأسبوعيّ: غيرُ مستحقٍّ الآن أو جارٍ في عمليّةٍ أخرى")
            return 0
    else:
        res = run(a.apply)
    if a.json:
        print(json.dumps(res, ensure_ascii=False))
        return 0
    mb = lambda b: f"{b / 1e6:.0f} م"  # noqa: E731
    print(f"الوضع: {res['mode']}")
    print(f"evidence: {res['evidence']['files']} ملفاً قابلاً للتقليم ({mb(res['evidence']['bytes'])})؛ تخطّي مجهول الحالة: {len(res['evidence']['skipped_unknown'])}")
    print(f"tmp_reports: {res['tmp']['files']} ملفاً ({mb(res['tmp']['bytes'])})")
    print(f"شجراتُ عملٍ مدموجةٌ نظيفة (عرضٌ فقط): {len(res['worktrees']['candidates'])} ({res['worktrees']['bytes'] / 1e9:.2f} غ)")
    print(f"حاوياتٌ متوقّفة (عرضٌ فقط): {len(res['containers']['names'])}")
    sd = res["session_dbs"]
    if sd["error"]:
        print(f"قواعدُ الجلسات: لم تُفحص ({sd['error']}) — لا حذف")
    else:
        print(f"قواعدُ بلا شجرةٍ ولا اتصال (تُحذف بـ--apply): {len(sd['orphans'])} ({sd['bytes'] / 1e9:.2f} غ)؛ لها شجرة: {sd['kept_live']}؛ متّصلةٌ بلا شجرة: {len(sd['kept_connected'])}")
        print(f"معلّقةٌ بقرار المالك أو فيها prod (لا تُحذف): {len(sd['kept_held'])}")
        print(f"أجيالُ المعاينة ss_main_preview_g<N>: {sd['preview_gens']['count']} ({sd['preview_gens']['bytes'] / 1e9:.2f} غ)؛ الجاري: {sd['gen'] if sd['gen'] is not None else 'مجهول (لا يُحذف جيل)'}")
        for o in sd["orphans"]:
            print(f"  - {o['name']} ({o['bytes'] / 1e6:.0f} م)")
    nw = res["networks"]
    if nw["error"]:
        print(f"الشبكات: لم تُفحص ({nw['error']}) — لا حذف")
    else:
        print(f"شبكاتُ أشجارٍ زالت بلا حاوية (تُحذف بـ--apply): {len(nw['orphans'])}؛ عليها حاوية: {len(nw['kept_used'])}؛ أحدثُ من ساعة: {len(nw['kept_young'])}")
        for n in nw["orphans"]:
            print(f"  - {n}")
    if res["mode"] == "apply":
        print(f"المحرَّر فعلاً من القواعد: {res['freed_db_bytes'] / 1e6:.0f} م؛ القواعدُ المحذوفة: {len(res['dbs_dropped'])}؛ الشبكاتُ المحذوفة: {len(res['networks_removed'])}")
        print(f"المحرَّر فعلاً: {mb(res['freed_bytes'])}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
