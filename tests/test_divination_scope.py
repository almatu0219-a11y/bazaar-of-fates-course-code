"""梅花、小六壬、大六壬是占事用的（使用者 2026-12-18）：網頁只在「問事」分頁起卦，
排盤、解讀分頁與一頁式報告不再用出生時間起這三種盤。"""

import re
from pathlib import Path

WEB = Path(__file__).resolve().parent.parent / "web"
GONE = ("meihua", "xiaoliuren", "liuren")


def _seg(html: str, seg_id: str) -> str:
    m = re.search(rf'<div class="seg" id="{seg_id}">(.*?)</div>', html, re.S)
    assert m, seg_id
    return m.group(1)


def test_cast_and_reading_tabs_only_bazi_ziwei():
    html = (WEB / "index.html").read_text(encoding="utf-8")
    for seg in ("chart-system-seg", "reading-system-seg"):
        found = re.findall(r'data-system="(\w+)"', _seg(html, seg))
        assert found == ["bazi", "ziwei"], (seg, found)


def test_ask_tab_keeps_all_methods():
    html = (WEB / "index.html").read_text(encoding="utf-8")
    for sys in (*GONE, "zizhan"):
        assert f'name="method" value="{sys}"' in html, sys


def test_report_has_no_divination_sections_or_readings():
    js = (WEB / "report.html").read_text(encoding="utf-8")
    for sys in GONE:
        assert f"readingBlock('{sys}'" not in js, sys
    for fn in ("renderMeihuaSection", "renderXiaoliurenSection", "renderLiurenSection"):
        assert fn not in js, fn


def test_report_handoff_has_no_xiaoliuren_flag():
    js = (WEB / "app.js").read_text(encoding="utf-8")
    fn = js[js.index("function openReport("):js.index("function openReport(") + 800]
    assert "xiaoliuren" not in fn
