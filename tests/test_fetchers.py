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
    assert lb.main() == 0
    st = json.loads((tmp_path / "data/raw/_status.json").read_text())
    assert st["leaderboards/lmarena"]["ok"] is False and "no URL" in st["leaderboards/lmarena"]["detail"]
    assert "missing secret AA_API_KEY" in st["leaderboards/artificial_analysis"]["detail"]
