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


def test_effort_aliases_keep_versions_apart():
    import build_aliases as ba
    assert ba.base_name("Claude Opus 5.5 (High, Default Fallback)") == "Claude Opus 5.5"
    assert ba.base_name("GPT-6 Luna (xHigh)") == "GPT-6 Luna"
    assert ba.base_name("Claude Opus 4 (Thinking 16K, 20250514)") == "Claude Opus 4 (20250514)"
    assert ba.base_name("GPT-6.3 Astra (Persistent)") == "GPT-6.3 Astra (Persistent)"  # unknown qualifier: kept
    assert ba.base_name("Model (20250514)") == "Model (20250514)"


def test_variants_fold_to_best_and_arena_rank_uses_ci(tmp_path):
    setup(tmp_path)
    (tmp_path / "data/model_aliases.json").write_text(json.dumps({"A (Low)": "A", "A (Max)": "A", "A (High)": "A"}))
    raw(tmp_path, "2026-12-09", "lmarena", [
        {"model": "A (Low)", "lab": "L", "arena_elo": 1400.0, "rating_lower": 1390.0, "rating_upper": 1410.0},
        {"model": "A (High)", "lab": "L", "arena_elo": 1450.0, "rating_lower": 1440.0, "rating_upper": 1460.0, "vote_count": 900},
        {"model": "B", "lab": "M", "arena_elo": 1445.0, "rating_lower": 1430.0, "rating_upper": 1458.0},
        {"model": "C", "lab": "M", "arena_elo": 1300.0, "rating_lower": 1290.0, "rating_upper": 1310.0}])
    raw(tmp_path, "2026-12-09", "artificial_analysis", [{"model": "A (Max)", "lab": "L", "aa_intelligence_index": 60},
                                                        {"model": "A (Low)", "lab": "L", "aa_intelligence_index": 40}])
    s = br.build(tmp_path, "2026-12-09")
    by = {m["model"]: m for m in s["models"]}
    assert set(by) == {"A", "B", "C"} and by["A"]["variants"] == 3
    a = by["A"]["inputs"]
    assert a["arena_elo"]["value"] == 1450.0 and a["arena_elo"]["variant"] == "A (High)" and a["arena_elo"]["vote_count"] == 900
    assert a["aa_intelligence_index"]["value"] == 60 and a["aa_intelligence_index"]["variant"] == "A (Max)"
    assert s["arena_rank_basis"] == "ci"
    assert by["A"]["arena_rank"] == 1 and by["B"]["arena_rank"] == 1 and by["C"]["arena_rank"] == 3  # overlap = tie
    assert by["A"]["arena_movement"] is None  # no previous Arena ranks: no fake movement
    jsonschema.validate(s, json.loads((ROOT / "data/schemas/rankings.schema.json").read_text()))
