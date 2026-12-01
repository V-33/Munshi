"""python -m refcalc month.json [--out DIR]: compute reference returns for a month."""
import argparse
import json
import pathlib

from .calc import compute

ap = argparse.ArgumentParser()
ap.add_argument("month")
ap.add_argument("--out")
a = ap.parse_args()
res = compute(json.loads(pathlib.Path(a.month).read_text()))
if a.out:
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for k, v in res.items():
        (out / f"{k}.json").write_text(json.dumps(v, indent=2))
else:
    print(json.dumps(res, indent=2))
