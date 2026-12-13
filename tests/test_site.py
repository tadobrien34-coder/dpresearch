"""Every tab and page renders without script errors; the over-time slider and compare mode work."""
import json, jsonschema
from conftest import ROOT

TABS = ["overview", "models", "labs", "lab", "charts", "over-time", "leaders", "safety", "detection", "detector", "reports", "predictions", "method"]


def test_fixture_matches_schema():
    jsonschema.validate(json.loads((ROOT / "tests/fixtures/over_time_fixture.json").read_text()),
                        json.loads((ROOT / "data/schemas/over_time.schema.json").read_text()))


def test_all_tabs_render(site_url, browser):
    page = browser.new_page(); errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(site_url)
    assert page.locator("nav.tabs a").count() == 13
    for t in TABS:
        page.goto(f"{site_url}#{t}")
        page.wait_for_function("!document.querySelector('#main').textContent.startsWith('Loading')")
        assert page.locator("#main .q").count() == 1 or t == "lab", t
        assert "Last updated" in page.inner_text("#main"), t
    for p in ["pages/over-time/writing/", "pages/over-time/images/", "pages/over-time/video/", "pages/detection/", "pages/detector/"]:
        page.goto(site_url + p); page.wait_for_timeout(300)
    assert errs == []


def test_slider_and_compare(site_url, browser):
    page = browser.new_page()
    page.goto(site_url + "pages/over-time/writing/?src=tests/fixtures/over_time_fixture.json")
    page.wait_for_selector("#sl")
    assert "Fixture Two" in page.inner_text("#one")
    page.fill("#sl", "0"); page.dispatch_event("#sl", "input")
    assert "Fixture One" in page.inner_text("#one") and "Write one line." in page.inner_text("#one")
    page.click("#mode")
    txt = page.inner_text("#two")
    assert "Fixture One" in txt and "Fixture Two" in txt
    page.goto(site_url + "pages/over-time/writing/?src=../../etc/passwd.json")
    page.wait_for_selector(".empty")


def test_chart_dot_tooltip_and_model_page(site_url, browser):
    page = browser.new_page(); errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(f"{site_url}#charts")
    dots = page.locator("svg[aria-label='Output price versus Arena rating'] a.dot")
    if dots.count() == 0:
        return  # no priced, Arena-rated models in this snapshot: nothing to hover
    d = dots.first; name = d.get_attribute("data-tip").split("\n")[0].split(" · ")[0]
    d.hover()
    tip = page.locator(".chartbox .ctip").last
    assert tip.is_visible() and name in tip.inner_text()
    d.click()
    page.wait_for_function("document.querySelector('#main h1')?.textContent && !document.querySelector('#main').textContent.startsWith('Loading')")
    assert page.inner_text("#main h1") == name and "#model/" in page.url
    assert page.locator("#mp tbody tr").count() >= 5 and page.locator("#mp thead button.info").count() == 3
    assert errs == []
