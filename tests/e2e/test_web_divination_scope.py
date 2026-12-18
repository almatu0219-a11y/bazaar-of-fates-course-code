"""網頁端對端：梅花、小六壬、大六壬只在「問事」分頁用問事當下的時間起卦（使用者 2026-12-18）。
排盤、解讀分頁沒有這三個按鈕；一頁式報告只有八字、紫微；問事分頁照樣起得出卦。離線模式，不花錢。"""

import pytest

from tests.e2e.conftest import cast

pytestmark = pytest.mark.usefixtures("server")
WAIT = 30000
GONE = ("meihua", "xiaoliuren", "liuren")


def test_cast_and_reading_tabs_have_no_divination_buttons(page):
    cast(page)
    for seg in ("#chart-system-seg", "#reading-system-seg"):
        for sys in GONE:
            assert page.locator(f"{seg} [data-system={sys}]").count() == 0, (seg, sys)


def test_report_only_bazi_and_ziwei(page, server):
    page.goto(server + "/report.html?name=小美&birth_date=1990-06-15&birth_time=14:30&gender=female&place=台北")
    page.wait_for_function("document.body.innerText.includes('本報告')", timeout=60000)
    txt = page.inner_text("body")
    for t in ("八字", "紫微"):
        assert t in txt, t
    for t in ("梅花易數", "小六壬", "大六壬"):
        assert t not in txt, t
    assert page.locator(".mh-gua").count() == 0
    page.goto(server + "/")


def test_ask_tab_still_casts_all_three(page):
    page.click("[data-tab=ask]")
    form = page.locator("#ask-form")
    form.locator("input[name=question]").fill("下個月跟客戶簽約順不順？")
    form.locator("input[name=date]").fill("2026-12-17")
    form.locator("input[name=time]").fill("10:30")
    form.locator("input[value=liuren]").check()
    page.click("#ask-btn")
    page.wait_for_selector("#ask-area .mh-gua", timeout=WAIT)
    page.wait_for_selector("#ask-area .xl-palace", timeout=WAIT)
    txt = page.locator("#ask-area").inner_text()
    for t in ("梅花易數", "小六壬", "大六壬"):
        assert t in txt, t


def test_no_console_errors_divination_scope(page):
    assert page.errors == [], page.errors  # type: ignore[attr-defined]
