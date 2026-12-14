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
        if it["modality"] != "text":
            assert it["url"].startswith("https://") and it.get("license")
