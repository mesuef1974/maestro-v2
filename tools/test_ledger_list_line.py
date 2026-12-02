"""سطرُ «ledger list» لا يسقط على بطاقة المشغّل الناقصة (بلا type ولا start)؛ بلا اعتماد على بيانات الدفتر الحيّ."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger  # noqa: E402


def test_list_line_runner_card_without_type():
    it = {"id": "W-20261202-001", "state": "in_progress", "problem": "مطابقة بنود", "priority": "P2"}
    line = ledger.list_line(it)
    assert line.startswith("W-20261202-001  P2  بدء=—")
    assert " — " in line and "مطابقة بنود" in line


def test_list_line_full_card_unchanged_fields():
    it = {"id": "W-1", "state": "closed", "type": "backend", "problem": "مشكلة", "priority": "P0",
          "start": "2026-09-28T15:25:00", "held_by": "0301"}
    line = ledger.list_line(it)
    assert "بدء=2026-09-28T15:25" in line and "backend" in line and "[حاجزها 0301]" in line
