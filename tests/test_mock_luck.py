"""離線示範（web/mock-data.js）的犯太歲與紫微大限→流年是引擎實際產生的（2026-12-19 重產）；
引擎改了忘記重產就會在這裡被抓到。用 node 載入假資料；沒有 node 就跳過。"""

import json
import shutil
import subprocess
from datetime import date
from pathlib import Path

import pytest

from fortune.birth import BirthInput
from fortune.chart import cast

WEB = Path(__file__).resolve().parent.parent / "web"
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="沒有 node")
TODAY = date(2026, 10, 8)
MEI = BirthInput(birth_date="1990-06-15", birth_time="14:30", gender="female", place="台北", longitude=121.5, use_true_solar_time=True)


def _mock():
    js = ("global.window = {}; require(process.argv[1]); const M = window.MOCK_DATA;"
          "console.log(JSON.stringify({ luck: M.ziwei.payload.luck, dayun: M.bazi.payload.dayun,"
          " notes: Object.fromEntries(M.bazi.facts.filter((f) => /^bazi\\.liunian\\.\\d{4}$/.test(f.id)).map((f) => [f.id, f.note])) }))")
    out = subprocess.run([NODE, "-e", js, str(WEB / "mock-data.js")], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_mock_ziwei_luck_matches_engine():
    m = _mock()
    assert m["luck"] == cast("ziwei", MEI, today=TODAY).payload["luck"]
    assert all(dx.get("flow") for dx in m["luck"]["daxian"])
    assert all(ln.get("xiaoxian") for dx in m["luck"]["daxian"] for ln in dx["liunian"])


def test_mock_bazi_taisui_matches_engine():
    m = _mock()
    c = cast("bazi", MEI, today=TODAY)
    want = {ln["year"]: ln["taisui"] for d in c.payload["dayun"] for ln in d["liunian"]}
    got = {ln["year"]: ln["taisui"] for d in m["dayun"] for ln in d.get("liunian", [])}
    assert got and all(got[y] == want[y] for y in got if y in want)
    assert got[2026] == ["值", "刑"]
    notes = {f.id: f.note for f in c.facts if f.id in m["notes"]}
    assert m["notes"] == notes and "犯太歲" in m["notes"]["bazi.liunian.2026"]
