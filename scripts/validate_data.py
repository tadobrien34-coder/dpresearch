#!/usr/bin/env python3
"""Validate every data file against data/schemas/. Exit 1 on any error."""
import json, pathlib, sys
import jsonschema

ROOT = pathlib.Path(__file__).resolve().parents[1]
MAP = {"data/statements.json": "statements", "data/safety.json": "safety", "data/predictions.json": "predictions",
       "data/detection/techniques.json": "detection_techniques", "data/detector_eval.json": "detector_eval",
       "data/bpb/verified.json": "bpb_verified", "data/over_time/*.json": "over_time", "data/rankings/20*.json": "rankings",
       "data/raw/*/*/*.json": "raw_snapshot"}


def main(root=ROOT):
    errs, n = [], 0
    for pat, schema in MAP.items():
        sch = json.loads((root / f"data/schemas/{schema}.schema.json").read_text())
        for p in sorted(root.glob(pat)):
            n += 1
            try:
                jsonschema.validate(json.loads(p.read_text()), sch)
            except jsonschema.ValidationError as e:
                errs.append(f"{p.relative_to(root)}: {e.message} at {'/'.join(map(str, e.absolute_path))}")
    print("\n".join(errs) or f"data OK ({n} files)")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
