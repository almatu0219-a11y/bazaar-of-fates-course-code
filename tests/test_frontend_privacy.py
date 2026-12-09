"""個資：網站前端送出的出生資料要先經過 serverBirth()（拿掉姓名），只有姓名學例外。

前端沒有 JS 測試框架，這裡用靜態檢查守住：每個送出 birth 的地方都要寫成 serverBirth(...)；
問事（askQuestion）的 birth 是問事當下的時間、本來就沒有姓名，列為例外。實際送出內容另以瀏覽器攔截驗過。
"""
from __future__ import annotations

import re
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "web"
# 送出時 body 裡帶 birth 的寫法：birth,  birth }  birth: x  a, b（合盤）
_SEND = re.compile(r"(?:request\(API\.\w+|body\.birth\s*=|body:\s*\{)[^\n]*")


def _offenders(path: Path, allow: tuple[str, ...] = ()) -> list[str]:
    bad = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not _SEND.search(line) or any(a in line for a in allow):
            continue
        for m in re.finditer(r"\b(birth|a|b)\s*(?::\s*([^,}]+))?\s*[,}]", line.split("request(", 1)[-1]):
            key, val = m.group(1), (m.group(2) or "").strip()
            if key in ("a", "b") and "synastry" not in line:
                continue
            if key == "birth" or key in ("a", "b"):
                if "serverBirth(" not in val and not line.strip().startswith("//"):
                    bad.append(f"{path.name}:{n}: {line.strip()[:120]}")
    return bad


def test_app_js_strips_names():
    assert _offenders(WEB / "app.js", allow=("{ system, birth, focus: question", "{ system, birth, ...schoolPayload() } });")) == []


def test_report_strips_names():
    assert _offenders(WEB / "report.html") == []


def test_ask_birth_has_no_name():
    src = (WEB / "app.js").read_text(encoding="utf-8")
    ask = src[src.index("async function askQuestion"):src.index("function renderAskHistory")]
    m = re.search(r"const birth = \{([^}]*)\}", ask)
    assert m and "name" not in m.group(1)                       # 問事的 birth 只有日期時間


def test_no_names_in_report_url():
    src = (WEB / "app.js").read_text(encoding="utf-8")
    fn = src[src.index("function openReport"):src.index("function describeBirth")]
    assert "localStorage.setItem('bof.report'" in fn and "q.set('name'" not in fn and "full_name" not in fn
