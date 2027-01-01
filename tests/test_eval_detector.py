"""Monthly detector accuracy run (scripts/eval_detector.py): metrics, calibration bins, arXiv parsing, test-set manifest."""
import json
import eval_detector as ed
from conftest import ROOT


def test_auroc_and_ci():
    assert ed.auroc([0.9, 0.8], [0.1, 0.2]) == 1.0
    assert ed.auroc([0.5], [0.5]) == 0.5
    assert ed.auroc([], [0.1]) is None
    lo, hi = ed.auroc_ci([0.9, 0.7, 0.4], [0.1, 0.6, 0.3])
    assert 0 <= lo <= hi <= 1


def test_summary_shape_matches_detector_eval():
    rows = [{"modality": "text", "label": "ai", "score": 0.9}, {"modality": "text", "label": "ai", "score": 0.4},
            {"modality": "text", "label": "human", "score": 0.2}, {"modality": "text", "label": "human", "score": 0.7},
            {"modality": "text", "label": "human", "error": "model unavailable"}]
    s = ed.summarize(rows, "2027-01-01", "test")
    m = s["text"]["metrics"]
    assert m["accuracy"] == 0.5 and m["false_positive_rate"] == 0.5 and m["n_ai"] == 2 and m["n_human"] == 2 and m["n_failed"] == 1
    for k in ("accuracy", "false_positive_rate", "auroc", "test_date", "n_ai", "n_human"):
        assert k in m
    b = s["text"]["calibration"]["bins"]
    assert len(b) == 10 and sum(x["n"] for x in b) == 4 and all({"lo", "hi", "n", "n_ai"} <= set(x) for x in b)
    assert s["image"]["status"] == "no_test_set"
    assert ed.summarize([{"modality": "text", "label": "ai", "error": "x"}], "d", "t")["text"]["status"] == "failed"


def test_arxiv_parse_keeps_only_long_abstracts():
    long = " ".join(["word"] * 80)
    xml = ('<feed xmlns="http://www.w3.org/2005/Atom">'
           f'<entry><id>http://arxiv.org/abs/1601.00001v1</id><summary>{long}</summary></entry>'
           '<entry><id>http://arxiv.org/abs/1601.00002v1</id><summary>too short</summary></entry></feed>')
    src = {"id": "x", "query": "cat:cs.LG", "date_from": "201501010000", "date_to": "201812312359", "seed": 1, "n": 5}
    got = ed.arxiv_human(src, fetch=lambda params: xml)
    assert [g["id"] for g in got] == ["human-1601.00001v1"] and got[0]["label"] == "human"


def test_manifest_items_state_their_origin():
    man = json.loads((ROOT / "data/detector_testset/manifest.json").read_text())
    for it in man["items"]:
        assert it["label"] in ("ai", "human") and it["modality"] in ("text", "image", "video")
        if it["label"] == "ai":
            assert it["generator"] and it["prompt"] and it["generated"]
        if it["modality"] == "text":
            assert it["genre"] and 60 <= len(it["text"].split()) <= 150
        else:
            assert it["url"].startswith("https://") and it.get("license")
    assert len({it["id"] for it in man["items"]}) == len(man["items"])
    for src in man["fetch_sources"]:
        assert src["license"] and src["link"].startswith("https://") and src["label"] in ("ai", "human")


def test_every_text_genre_has_both_sides_and_the_rule_is_written():
    man = json.loads((ROOT / "data/detector_testset/manifest.json").read_text())
    side = {lab: {g for s in man["items"] + man["fetch_sources"] if s["label"] == lab and s["modality"] == "text" for g in (s.get("genres") or [s["genre"]])}
            for lab in ("ai", "human")}
    assert side["ai"] == side["human"] and len(side["ai"]) >= 4
    assert {"written", "primary_statistic", "usable_signal", "promotion"} <= set(man["evaluation_rule"])


def test_stratified_auroc_ignores_genre_differences():
    rows = [{"modality": "text", "label": lab, "genre": g, "score": s} for g, lab, s in
            [("a", "ai", 0.9), ("a", "human", 0.9), ("b", "ai", 0.1), ("b", "human", 0.1)]] + [
            {"modality": "text", "label": "ai", "genre": "a", "score": 0.9} for _ in range(9)] + [
            {"modality": "text", "label": "human", "genre": "b", "score": 0.1} for _ in range(9)]
    s = ed.summarize(rows, "d", "t")["text"]
    assert s["metrics"]["auroc"] > 0.9 and s["metrics"]["primary_auroc"] == 0.5
    assert s["usable_signal"] is False


def test_usable_signal_needs_thirty_a_side_and_an_interval_above_chance():
    m = {"n_ai": 30, "n_human": 30, "primary_auroc_ci95": [0.51, 0.7]}
    assert ed.usable_signal(m)
    assert not ed.usable_signal({**m, "n_ai": 29})
    assert not ed.usable_signal({**m, "primary_auroc_ci95": [0.5, 0.7]})


def test_trim_keeps_whole_sentences():
    t = " ".join(["One two three four five."] * 40)
    assert len(ed.trim(t).split()) == 150 and ed.trim(t).endswith(".")
    assert ed.trim("Too short.") is None


def test_dataset_rows_with_the_wrong_label_stop_the_source():
    import pytest

    class R:
        def __init__(self, rows): self.content = "\n".join(json.dumps(r) for r in rows).encode()
        def raise_for_status(self): pass
    text = " ".join(["One two three four five."] * 20)
    src = {"id": "s", "kind": "jsonl", "label": "human", "genre": "g", "urls": ["u"], "link": "l", "seed": 1, "n": 5}
    got, _ = ed.dataset_items(src, get=lambda *a, **k: R([{"id": "x", "label": "human", "text": text}]))
    assert got[0]["id"] == "s-x" and got[0]["genre"] == "g"
    with pytest.raises(ValueError):
        ed.dataset_items(src, get=lambda *a, **k: R([{"id": "x", "label": "ai", "text": text}]))


def test_commons_gates():
    def page(**meta):
        return {"pageid": 1, "title": "File:Lake.jpg", "categories": [{"title": "Category:Lakes"}],
                "imageinfo": [{"thumburl": "https://x/t.jpg", "descriptionurl": "https://x", "extmetadata": {k: {"value": v} for k, v in meta.items()}}]}
    src = {"id": "h", "label": "human", "license_allow": ["CC BY-SA", "CC0"], "taken_before": 2020}
    ok = {"LicenseShortName": "CC BY-SA 4.0", "DateTimeOriginal": "2016-05-01"}
    assert ed.commons_check(page(**ok), src)[0]["license"] == "CC BY-SA 4.0"
    for bad in ({"LicenseShortName": "CC BY-NC-SA 4.0"}, {"DateTimeOriginal": "2021-01-01"}, {"DateTimeOriginal": ""},
                {"ImageDescription": "Two women by the lake"}, {"Categories": "Images generated by Midjourney"}):
        item, why = ed.commons_check(page(**{**ok, **bad}), src)
        assert item is None and why, bad


STUB = """
globalThis.__lm = { loads: 0, disposed: 0 };
export const env = {};
export async function pipeline() { return async () => [{ label: 'Fake', score: 0.25 }, { label: 'Real', score: 0.75 }]; }
export const AutoTokenizer = { from_pretrained: async () => s => ({ input_ids: { data: s.split(' ').map((_, i) => i % 4) } }) };
export const AutoModelForCausalLM = { from_pretrained: async () => { __lm.loads++; return async e => {
  const T = e.input_ids.data.length; return { logits: { dims: [1, T, 4], data: new Float32Array(T * 4), dispose() { __lm.disposed++; } } }; }; } };
"""


def test_language_model_loads_once_and_frees_its_tensors(site_url, browser):
    page = browser.new_page()
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(site_url) else
               r.fulfill(body=STUB, content_type="text/javascript", headers={"access-control-allow-origin": "*"}))
    page.goto(site_url + "pages/detector/")
    for _ in range(3):
        page.fill("#text", "This is the first full sentence here. This is the second full sentence here.")
        page.evaluate("document.querySelector('#status').textContent = ''")
        page.click("button[type=submit]")
        page.wait_for_selector("#status:has-text('Done')", timeout=30000)
        card = page.query_selector("#out .det-out")
        assert card.get_attribute("data-score") == "0.25"
        assert abs(float(card.get_attribute("data-ppl")) - 4) < 1e-6  # four equally likely tokens
    assert page.evaluate("[__lm.loads, __lm.disposed]") == [1, 6]
    page.close()


def _run(n_ai, n_human, shift):
    rows = [{"id": f"a{i}", "modality": "text", "label": "ai", "genre": "g", "score": (i + shift) / 100} for i in range(n_ai)]
    return {"manifest_version": 2, "url": "https://x", "models": {}, "rows": rows + [{"id": f"h{i}", "modality": "text", "label": "human", "genre": "g", "score": i / 100} for i in range(n_human)]}


def _blank():
    return {"version": "1.0.0", "updated": "", "modalities": {m: {"status": "not_evaluated", "metrics": None, "calibration": None} for m in ("text", "image", "video")},
            "history": [], "change_log": []}


def test_promotion_applies_the_rule_keeps_history_and_logs():
    import jsonschema
    import promote_detector_eval as pr
    old, new = ("r/2026-12-14/run.json", _run(16, 24, 0)), ("r/2027-01-01/run.json", _run(40, 40, 30))
    ev = pr.promote(_blank(), [old], "2027-01-01", {}, {"video": "none found"})
    assert ev["modalities"]["text"]["usable_signal"] is False and ev["modalities"]["video"]["why"] == "none found"
    ev = pr.promote(ev, [old, new], "2027-01-01", {"a0": "wrong licence"}, {})
    t = ev["modalities"]["text"]
    assert t["usable_signal"] is True and t["run"] == new[0] and t["metrics"]["n_ai"] == 39
    assert [h["date"] for h in ev["history"]] == ["2026-12-14", "2027-01-01"] and len(ev["change_log"]) == 2
    assert "wrong licence" in ev["change_log"][1]["change"]
    jsonschema.validate(ev, json.loads((ROOT / "data/schemas/detector_eval.schema.json").read_text()))


def test_displayed_metrics_are_recomputed_from_the_run_file():
    ev = json.loads((ROOT / "data/detector_eval.json").read_text())
    for mod, v in ev["modalities"].items():
        if v["status"] == "evaluated":
            run = json.loads((ROOT / v["run"]).read_text())
            ids = {r["id"] for r in run["rows"]}
            log = " ".join(c["change"] for c in ev["change_log"])
            rows = [r for r in run["rows"] if not (r["id"] in ids and f"'{r['id']}'" in log)]
            m = ed.summarize(rows, v["metrics"]["test_date"], "x")[mod]["metrics"]
            assert m == v["metrics"]


def test_detector_page_says_when_the_score_has_no_signal(site_url, browser):
    """With a loaded (stubbed) classifier, a modality without a usable signal shows Uncertain, says so, and shows no probability."""
    ev = json.loads((ROOT / "data/detector_eval.json").read_text())
    text = {**ev["modalities"]["text"], "usable_signal": False}
    page = browser.new_page()
    page.route("**/*", lambda r: r.fulfill(json={**ev, "modalities": {**ev["modalities"], "text": text}}) if r.request.url.endswith("detector_eval.json") else
               r.continue_() if r.request.url.startswith(site_url) else
               r.fulfill(body=STUB, content_type="text/javascript", headers={"access-control-allow-origin": "*"}))
    page.goto(site_url + "pages/detector/")
    page.fill("#text", "This is the first full sentence here. This is the second full sentence here.")
    page.click("button[type=submit]")
    page.wait_for_selector("#status:has-text('Done')", timeout=30000)
    out = page.inner_text("#out")
    assert page.inner_text(".verdict") == "Uncertain" and "carries no usable signal" in out and "P(AI)" not in out
    assert f"AUROC {text['metrics']['primary_auroc']:.2f}" in out and "results always read" in page.inner_text("#signal") and "text" in page.inner_text("#signal")
    page.close()
