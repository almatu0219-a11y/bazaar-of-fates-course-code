"""段落標題寫得不完全照格式時（粗體、編號、副標、### ），段落不能被當成缺漏。"""

import pytest

from fortune.reading.report import parse_sections
from fortune.reading.sections import Direction

DIRS = [Direction(key=k, direction="平", reason="r", evidence=[]) for k in ("overview", "personality", "career", "love", "wealth", "year")]


@pytest.mark.parametrize("head", ["## 財運", "## **財運**", "## 五、財運", "### 財運", "## 財運：錢好不好存", "## 財運（2026）", "## （五）財運"])
def test_wealth_heading_variants(head):
    text = f"## 總論\n方向：平\n總論文\n依據：a\n知識卡：無\n{head}\n方向：吉\n財運文\n依據：b\n知識卡：無"
    secs = {s.key: s for s in parse_sections(text, DIRS, "ziwei")}
    assert secs["wealth"].text == "財運文" and secs["wealth"].evidence == ["b"] and secs["wealth"].direction == "吉"


def test_subheading_stays_in_section_and_number_like_title_kept():
    text = "## 財運\n方向：平\n開頭\n### 盤面分析\n分析文\n依據：a\n## 流年\n方向：平\n流年文"
    secs = {s.key: s for s in parse_sections(text, DIRS, "ziwei")}
    assert secs["wealth"].text == "開頭\n盤面分析\n分析文" and secs["year"].text == "流年文"
    xl = {s.key: s for s in parse_sections("## 三宮走勢\n方向：平\n走勢文", DIRS, "xiaoliuren")}
    assert xl["personality"].text == "走勢文"          # 「三宮走勢」的三不是編號
