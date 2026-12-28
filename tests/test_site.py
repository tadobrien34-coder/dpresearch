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


def test_price_capability_chart_matches_raw_feeds(site_url, browser):
    """The Pareto line and its headline are recomputed here from the raw AA and OpenRouter files the page reads."""
    import re
    day = json.loads((ROOT / "data/raw/_status.json").read_text())["leaderboards/artificial_analysis"]["at"][:10]
    raw = lambda kind, src: json.loads((ROOT / f"data/raw/{kind}/{day}/{src}.json").read_text())["rows"]
    key = lambda s: re.sub(r"[^a-z0-9.+]+", "", re.sub(r"\([^)]*\)", "", re.sub(r"^[^:]+: ", "", s)).lower())
    price, best = {}, {}
    for r in raw("api_prices", "openrouter"):
        if ":" not in r["model_id"] and (r["price_out_usd_per_1m"] or 0) > 0:
            price.setdefault(key(r["model"]), r["price_out_usd_per_1m"])
    for r in raw("leaderboards", "artificial_analysis"):
        if r["aa_intelligence_index"] is not None:
            best[key(r["model"])] = max(best.get(key(r["model"]), 0), r["aa_intelligence_index"])
    pts = {k: (price[k], v) for k, v in best.items() if k in price}
    front = {k for k, (p, v) in pts.items() if not any(q <= p and w > v or q < p and w >= v for q, w in pts.values())}
    page = browser.new_page()
    page.goto(f"{site_url}#charts")
    page.wait_for_selector("#pareto svg.pareto")
    rows = page.eval_on_selector_all("#pareto tbody tr", "rs => rs.map(r => [...r.cells].map(c => c.textContent))")
    assert len(rows) == len(pts) and {key(r[0]) for r in rows} == set(pts)
    assert {key(r[0]) for r in rows if r[5] == "yes"} == front
    top = max(pts.values(), key=lambda t: (t[1], -t[0]))
    assert f"scores {top[1]:g} at $" in page.inner_text("#pareto h2")
