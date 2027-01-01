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


def two_source(tmp, day, aa, arena):
    raw(tmp, day, "artificial_analysis", [{"model": m, "lab": lab, "aa_intelligence_index": v} for m, lab, v in aa])
    raw(tmp, day, "lmarena", [{"model": m, "lab": lab, "arena_elo": v} for m, lab, v in arena])


def test_missing_input_counts_as_the_middle(tmp_path):
    setup(tmp_path)
    two_source(tmp_path, "2026-12-09", [("A", "x", 60), ("B", "y", 50), ("C", "z", 40)], [("A", "x", 1500), ("D", "w", 1510), ("E", "v", 1400)])
    by = {m["model"]: m for m in br.build(tmp_path, "2026-12-09")["models"]}
    assert by["A"]["composite_score"] == 0.75 and by["D"]["composite_score"] == 0.75  # (1+.5)/2 and (1+.5 imputed)/2
    assert by["C"]["composite_score"] == 0.25 and by["D"]["low_coverage"] and not by["A"]["low_coverage"]


def test_carry_forward_is_flagged_and_expires(tmp_path):
    setup(tmp_path)
    arena = [("A", "x", 1500), ("B", "y", 1400)]
    two_source(tmp_path, "2026-12-01", [("A", "x", 60), ("B", "y", 50)], arena)
    two_source(tmp_path, "2026-12-15", [("B", "y", 50), ("C", "z", 40)], arena)
    two_source(tmp_path, "2026-12-16", [("B", "y", 50), ("C", "z", 40)], arena)
    a = {m["model"]: m for m in br.build(tmp_path, "2026-12-15")["models"]}["A"]
    assert a["inputs"]["aa_intelligence_index"] == {"value": 60, "source": "https://example.org/lb", "date": "2026-12-01", "carried": True}
    assert a["low_coverage"] is True
    assert {m["model"]: m for m in br.build(tmp_path, "2026-12-16")["models"]}["A"]["inputs"]["aa_intelligence_index"] is None


def test_movement_splits_into_scores_and_entries(tmp_path):
    setup(tmp_path)
    two_source(tmp_path, "2026-12-09", [("A", "x", 60), ("B", "y", 50), ("C", "z", 40)], [("A", "x", 1500), ("B", "y", 1450), ("C", "z", 1400)])
    br.build(tmp_path, "2026-12-09")
    two_source(tmp_path, "2026-12-10", [("N", "n", 70), ("A", "x", 60), ("B", "y", 50), ("C", "z", 55)],
               [("N", "n", 1600), ("A", "x", 1500), ("B", "y", 1450), ("C", "z", 1480)])
    s = br.build(tmp_path, "2026-12-10")
    by = {m["model"]: m for m in s["models"]}
    assert s["movement_basis"] == "published file" and by["N"]["movement"] == "NEW" and by["N"]["movement_parts"] is None
    assert by["C"]["movement_parts"] == {"scores": 1, "entries": -1} and by["C"]["movement"] == "–" and by["C"]["input_changed"]
    assert by["A"]["movement_parts"] == {"scores": 0, "entries": -1} and by["A"]["input_changed"] is False
    for m in s["models"]:
        if m["movement_parts"]:
            assert sum(m["movement_parts"].values()) == m["prev_rank"] - m["rank"]


def test_method_change_recomputes_previous_ranks_without_rewriting(tmp_path):
    setup(tmp_path)
    spec = json.loads((tmp_path / "ai_method.json").read_text())
    old = json.loads(json.dumps(spec))
    old["version"] = "1.0.0"
    del old["ranking"]["missing_input_percentile"], old["ranking"]["carry_forward_days"]
    (tmp_path / "ai_method.json").write_text(json.dumps(old))
    rows = ([("A", "x", 60), ("B", "y", 50), ("C", "z", 40)], [("A", "x", 1480), ("D", "w", 1510), ("B", "y", 1400)])
    two_source(tmp_path, "2026-12-09", *rows)
    br.build(tmp_path, "2026-12-09")
    before = (tmp_path / "data/rankings/2026-12-09.json").read_text()
    (tmp_path / "ai_method.json").write_text(json.dumps(spec))
    two_source(tmp_path, "2026-12-10", *rows)
    s = br.build(tmp_path, "2026-12-10")
    assert s["movement_basis"].startswith("recomputed: method 1.0.0")
    assert {m["movement"] for m in s["models"]} == {"–"}  # same inputs: a new method alone moves nobody
    assert (tmp_path / "data/rankings/2026-12-09.json").read_text() == before


def test_lab_aliases_join_two_spellings(tmp_path):
    setup(tmp_path)
    (tmp_path / "data/lab_aliases.json").write_text(json.dumps({"zai": "Z.ai"}))
    two_source(tmp_path, "2026-12-09", [("M1", "Z.ai", 50)], [("M2", "zai", 1400)])
    assert [x["lab"] for x in br.build(tmp_path, "2026-12-09")["labs"]] == ["Z.ai"]
