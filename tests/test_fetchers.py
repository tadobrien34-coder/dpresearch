import fetch_api_prices as ap
import fetch_leaderboards as lb


def test_openrouter_prices_per_million():
    rows = ap.parse({"data": [{"id": "acme/m1", "name": "Acme M1", "pricing": {"prompt": "0.000003", "completion": "0.000015"}, "context_length": 200000},
                              {"id": "acme/m2", "name": "Acme M2", "pricing": {}}]})
    assert rows[0]["price_in_usd_per_1m"] == 3.0 and rows[0]["price_out_usd_per_1m"] == 15.0 and rows[0]["lab"] == "acme"
    assert rows[1]["price_in_usd_per_1m"] is None


def test_aa_parser_tolerant():
    rows = lb.parse_artificial_analysis({"data": [{"name": "X", "model_creator": {"name": "Lab"}, "evaluations": {"artificial_analysis_intelligence_index": 61.2}},
                                                  {"name": "Y"}]})
    assert rows == [{"model": "X", "lab": "Lab", "aa_intelligence_index": 61.2, "release_date": None}]


def test_null_source_is_skipped_and_recorded(tmp_path, monkeypatch):
    import fetchlib, json, shutil
    from conftest import ROOT
    shutil.copy(ROOT / "ai_method.json", tmp_path / "ai_method.json")
    monkeypatch.setattr(lb, "ROOT", tmp_path)
    monkeypatch.setattr(fetchlib, "ROOT", tmp_path)
    monkeypatch.setattr(lb, "record_status", lambda n, ok, d: fetchlib.record_status(n, ok, d, root=tmp_path))
    monkeypatch.delenv("AA_API_KEY", raising=False)
    monkeypatch.setattr(lb, "get_bytes", lambda url, **k: (_ for _ in ()).throw(RuntimeError("offline test")))
    assert lb.main() == 0
    st = json.loads((tmp_path / "data/raw/_status.json").read_text())
    assert st["leaderboards/openrouter_rankings"]["ok"] is False and "no URL" in st["leaderboards/openrouter_rankings"]["detail"]
    assert "missing secret AA_API_KEY" in st["leaderboards/artificial_analysis"]["detail"]


def test_lmarena_parquet_keeps_overall_at_newest_date():
    import io
    import pandas as pd
    df = pd.DataFrame({"model_name": ["A", "B", "C", "D"], "organization": ["x", "y", "z", "w"],
                       "rating": [1500.0, 1400.0, 1300.0, 1200.0], "category": ["overall", "overall", "overall", "coding"],
                       "leaderboard_publish_date": ["2026-12-01", "2026-12-08", "2026-12-08", "2026-12-08"]})
    buf = io.BytesIO(); df.to_parquet(buf)
    rows = lb.parse_lmarena_parquet(buf.getvalue())
    assert [r["model"] for r in rows] == ["B", "C"] and rows[0]["arena_elo"] == 1400.0


def test_paged_fetch_follows_has_more(monkeypatch):
    pages = {1: {"data": [{"name": "a"}], "pagination": {"has_more": True}}, 2: {"data": [{"name": "b"}], "pagination": {"has_more": False}}}
    monkeypatch.setattr(lb, "get_json", lambda url, h=None, **k: pages[int(url.rsplit("=", 1)[1])])
    assert lb.get_paged("https://x/y", {})["data"] == [{"name": "a"}, {"name": "b"}]


def test_row_drop_over_a_fifth_is_flagged(tmp_path):
    import json
    p = tmp_path / "data/raw/leaderboards/2026-12-17/artificial_analysis.json"
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps({"rows": [{}] * 100}))
    assert lb.row_drop("artificial_analysis", 80, "2026-12-18", tmp_path) is None
    assert lb.row_drop("artificial_analysis", 79, "2026-12-18", tmp_path) == "rows 100 (2026-12-17) -> 79"
    assert lb.row_drop("lmarena", 1, "2026-12-18", tmp_path) is None


def test_paged_fetch_keeps_the_index_version(monkeypatch):
    monkeypatch.setattr(lb, "get_json", lambda url, h=None, **k: {"tier": "free", "intelligence_index_version": 5.1, "data": [{"name": "a"}]})
    assert lb.get_paged("https://x/y", {})["intelligence_index_version"] == 5.1
