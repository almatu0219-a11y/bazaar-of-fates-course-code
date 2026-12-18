"""排盤疊層（使用者 2026-12-18）：網頁新增的八字大運柱／流年柱、紫微疊盤宮名，換算要和後端一致。
用 node 跑 web/render.js 裡的純函式；沒有 node 就跳過。"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from fortune.bazi import engine as E
from fortune.birth import BirthInput
from fortune.chart import cast

WEB = Path(__file__).resolve().parent.parent / "web"
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="沒有 node")


def _run(js: str):
    src = (WEB / "render.js").read_text(encoding="utf-8")
    prog = "const document = { createElement: () => ({}) };\n" + src + "\n" + js
    out = subprocess.run([NODE, "-e", prog], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_ten_god_and_hidden_stems_match_backend():
    got = _run("console.log(JSON.stringify({ tg: [...BZ_STEMS].map((d) => [...BZ_STEMS].map((o) => tenGod(d, o))), hidden: BZ_HIDDEN }))")
    assert got["tg"] == [[E.ten_god(d, o) for o in E.STEMS] for d in E.STEMS]
    assert got["hidden"] == E.HIDDEN_STEMS


def test_year_gz_matches_backend_liunian():
    c = cast("bazi", BirthInput(birth_date="1990-06-15", birth_time="10:00", gender="female", longitude=121.5))
    want = {ln["year"]: ln["gz"] for d in c.payload["dayun"] for ln in d.get("liunian", [])}
    got = _run(f"console.log(JSON.stringify(Object.fromEntries({json.dumps(sorted(want))}.map((y) => [y, yearGz(y)]))))")
    assert {int(k): v for k, v in got.items()} == want


def test_luck_pillar_gods_match_backend_dayun():
    c = cast("bazi", BirthInput(birth_date="1990-06-15", birth_time="10:00", gender="female", longitude=121.5))
    dm = c.payload["day_master"]
    dys = c.payload["dayun"]
    got = _run(f"console.log(JSON.stringify({json.dumps([d['gz'] for d in dys], ensure_ascii=False)}.map((gz) => luckPillar('大運', gz, {json.dumps(dm, ensure_ascii=False)}))))")
    for d, p in zip(dys, got):
        assert p["stem_god"] == d["stem_god"] and p["hidden_gods"][0] == d["branch_god"], d["gz"]


def test_layer_palace_names_reproduce_natal_and_daxian():
    c = cast("ziwei", BirthInput(birth_date="1990-06-15", birth_time="10:00", gender="female", longitude=121.5))
    p = c.payload
    pairs = [(x["branch"], x["name"]) for x in p["palaces"]]
    got = _run(f"console.log(JSON.stringify({json.dumps(pairs, ensure_ascii=False)}.map(([b]) => layerPalaceName({json.dumps(p['life_branch'], ensure_ascii=False)}, b))))")
    assert got == [n for _, n in pairs]                       # 用本命命宮推得回本命宮名
    # 大限命宮所在那一格就是「大命」；四化落宮（宮名照本命）能在盤上找到
    for dx in p["luck"]["daxian"]:
        assert _run(f"console.log(JSON.stringify(layerPalaceName('{dx['branch']}', '{dx['branch']}')))") == "命宮"
