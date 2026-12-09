import json, shutil
import jsonschema
import build_rankings as br
from conftest import ROOT


def raw(tmp, day, source, rows, kind="leaderboards", url="https://example.org/lb"):
    p = tmp / "data/raw" / kind / day / f"{source}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"source": source, "url": url, "fetched": f"{day}T06:00:00Z", "rows": rows}))


def setup(tmp):
    shutil.copy(ROOT / "ai_method.json", tmp / "ai_method.json")
    (tmp / "data/rankings").mkdir(parents=True)
    (tmp / "data/rankings/index.json").write_text('{"snapshots": []}')
    (tmp / "data/model_aliases.json").write_text(json.dumps({"Model A (2026)": "Model A"}))


def test_two_days_movement_cost_and_schema(tmp_path):
    setup(tmp_path)
    raw(tmp_path, "2026-12-08", "artificial_analysis", [{"model": "Model A", "lab": "LabA", "aa_intelligence_index": 70},
                                                        {"model": "Model B", "lab": "LabB", "aa_intelligence_index": 60}])
    br.build(tmp_path, "2026-12-08")
    raw(tmp_path, "2026-12-09", "artificial_analysis", [{"model": "Model A (2026)", "lab": "LabA", "aa_intelligence_index": 65},
                                                        {"model": "Model B", "lab": "LabB", "aa_intelligence_index": 75},
                                                        {"model": "Model C", "lab": "LabB", "aa_intelligence_index": 50}])
    raw(tmp_path, "2026-12-09", "openrouter", [{"model_id": "laba/model-a", "model": "Model A", "lab": "laba",
                                                "price_in_usd_per_1m": 1.0, "price_out_usd_per_1m": 4.0}], kind="api_prices",
        url="https://openrouter.ai/api/v1/models")
    s = br.build(tmp_path, "2026-12-09")
    by = {m["model"]: m for m in s["models"]}
    assert by["Model B"]["rank"] == 1 and by["Model B"]["movement"] == "▲1"
    assert by["Model A"]["movement"] == "▼1" and by["Model C"]["movement"] == "NEW"
    assert by["Model A"]["cost"]["out"] == 4.0 and by["Model B"]["cost"] == "not published"
    assert by["Model A"]["training_compute"] == "not disclosed"
    assert by["Model A"]["low_coverage"] is True
    assert [l["lab"] for l in s["labs"]] == ["LabB", "LabA"] and s["labs"][0]["flagship_model"] == "Model B"
    assert s["labs"][0]["reported_users"] == "not published"
    jsonschema.validate(s, json.loads((ROOT / "data/schemas/rankings.schema.json").read_text()))
    assert json.loads((tmp_path / "data/rankings/index.json").read_text())["snapshots"] == ["2026-12-08", "2026-12-09"]


def test_unscored_without_inputs(tmp_path):
    setup(tmp_path)
    s = br.build(tmp_path, "2026-12-09")
    assert s["n_scored"] == 0 and s["models"] == []


def test_percentile_ties():
    r = br.percentile_ranks({"a": 1, "b": 1, "c": 3}, None)
    assert r["a"] == r["b"] == 0.25 and r["c"] == 1.0


def test_lab_names_are_merged_case_insensitively(tmp_path):
    import json
    from conftest import ROOT
    import build_rankings as br
    import shutil
    shutil.copy(ROOT / "ai_method.json", tmp_path / "ai_method.json")
    for src, rows in (("artificial_analysis", [{"model": "M1", "lab": "anthropic", "aa_intelligence_index": 50.0}]),
                      ("lmarena", [{"model": "M2", "lab": "Anthropic", "arena_elo": 1400.0}])):
        p = tmp_path / "data/raw/leaderboards/2026-12-09" / f"{src}.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"source": src, "url": "https://x", "fetched": "2026-12-09T00:00:00Z", "rows": rows}))
    out = br.build(root=tmp_path, day="2026-12-09") if "day" in br.build.__code__.co_varnames else br.build(tmp_path)
    assert [x["lab"] for x in out["labs"]] == ["Anthropic"]
