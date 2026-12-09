import datetime as dt, json, math, shutil
import numpy as np
import estimate_bpb as eb
from conftest import ROOT

TRUE = (0.55, 0.9, 0.12)  # E, A, alpha with x = C / 1e21


def setup(tmp, n=10, published="2026-11-01", with_bench=True):
    shutil.copy(ROOT / "ai_method.json", tmp / "ai_method.json")
    (tmp / "data/bpb").mkdir(parents=True)
    rng = np.random.default_rng(1)
    pts = []
    for i, c in enumerate(np.logspace(20, 26, n)):
        bpb = TRUE[0] + TRUE[1] * (c / 1e21) ** -TRUE[2] + rng.normal(0, 0.004)
        pts.append({"model": f"m{i}", "lab": "L", "version": "1", "bpb": float(bpb), "corpus": "pile_test", "compute_flop": float(c),
                    "aa_intelligence_index": float(80 - 40 * bpb + rng.normal(0, 1)) if with_bench else None, "published": published,
                    "source": "https://example.org/paper"})
    (tmp / "data/bpb/verified.json").write_text(json.dumps({"points": pts}))
    (tmp / "data/bpb/targets.json").write_text(json.dumps({"models": [{"model": "new-big", "lab": "X", "compute_flop": 3e25},
                                                                       {"model": "secret", "lab": "Y", "compute_flop": None, "aa_intelligence_index": 50.0},
                                                                       {"model": "nothing", "lab": "Z"}]}))


def test_weekly_fit_recovers_truth_and_ci_covers(tmp_path):
    setup(tmp_path)
    out = eb.run(tmp_path, "WEEKLY", dt.date(2026, 12, 9))
    assert not out["insufficient_data"] and out["n_verified"] == 10
    row = next(r for r in out["rows"] if r["model"] == "new-big")
    truth = TRUE[0] + TRUE[1] * (3e25 / 1e21) ** -TRUE[2]
    assert row["status"] == "ESTIMATED" and row["method"] == "scaling_fit"
    assert row["ci95"][0] - 1e-3 <= truth <= row["ci95"][1] + 1e-3  # CI is rounded to 4 dp
    assert abs(row["point"] - truth) < 0.02
    sec = next(r for r in out["rows"] if r["model"] == "secret")
    assert sec["method"] == "benchmark_map" and sec["ci95"][0] < sec["point"] < sec["ci95"][1]
    assert next(r for r in out["rows"] if r["model"] == "nothing")["status"] == "INSUFFICIENT"
    fit = json.loads((tmp_path / "data/bpb/fit.json").read_text())
    assert fit["samples"] == 1000 and fit["seed"] == 20261209


def test_bootstrap_is_seeded(tmp_path):
    setup(tmp_path)
    a = eb.run(tmp_path, "WEEKLY", dt.date(2026, 12, 9))
    b = eb.run(tmp_path, "WEEKLY", dt.date(2026, 12, 9))
    assert a["rows"] == b["rows"]


def test_daily_never_refits(tmp_path):
    setup(tmp_path)
    eb.run(tmp_path, "WEEKLY", dt.date(2026, 12, 9))
    before = (tmp_path / "data/bpb/fit.json").read_text()
    pts = json.loads((tmp_path / "data/bpb/verified.json").read_text())
    pts["points"][0]["bpb"] = 9.9
    (tmp_path / "data/bpb/verified.json").write_text(json.dumps(pts))
    eb.run(tmp_path, "DAILY", dt.date(2026, 12, 10))
    assert (tmp_path / "data/bpb/fit.json").read_text() == before


def test_fewer_than_8_is_insufficient(tmp_path):
    setup(tmp_path, n=7)
    out = eb.run(tmp_path, "WEEKLY", dt.date(2026, 12, 9))
    assert out["insufficient_data"]
    assert all(r["status"] in ("VERIFIED", "INSUFFICIENT") for r in out["rows"])
    assert next(r for r in out["rows"] if r["model"] == "new-big")["point"] is None


def test_stale_after_six_months_or_update():
    p = {"published": "2026-05-01"}
    assert eb.classify(p, dt.date(2026, 12, 9), 182) == "STALE"
    assert eb.classify({"published": "2026-11-01"}, dt.date(2026, 12, 9), 182) == "VERIFIED"
    assert eb.classify({"published": "2026-11-01", "model_updated": "2026-11-20"}, dt.date(2026, 12, 9), 182) == "STALE"


def test_stale_points_show_old_value_and_estimate(tmp_path):
    setup(tmp_path, n=12)
    pts = json.loads((tmp_path / "data/bpb/verified.json").read_text())
    pts["points"][0]["published"] = "2025-01-01"
    (tmp_path / "data/bpb/verified.json").write_text(json.dumps(pts))
    out = eb.run(tmp_path, "MONTHLY", dt.date(2026, 12, 9))
    r = next(r for r in out["rows"] if r["model"] == "m0")
    assert r["status"] == "STALE" and r["old_date"] == "2025-01-01" and r["ci95"] is not None


def test_conversions():
    assert math.isclose(eb.nats_per_token_to_bpb(math.log(2), 1, 1), 1.0)
    assert math.isclose(eb.bits_per_token_to_bpb(4.0, 100, 400), 1.0)


def test_other_corpus_ignored(tmp_path):
    setup(tmp_path)
    pts = json.loads((tmp_path / "data/bpb/verified.json").read_text())
    for p in pts["points"]:
        p["corpus"] = "wikitext103"
    (tmp_path / "data/bpb/verified.json").write_text(json.dumps(pts))
    assert eb.run(tmp_path, "WEEKLY", dt.date(2026, 12, 9))["n_verified"] == 0
