"""Command line: run one case.

    python -m munshi run CASE_DIR/inputs --out runs/CASE [--oracle CASE_DIR/answer_key] [--accept-suggested]
"""
import argparse
import json
import sys
from pathlib import Path

from .pipeline import Case


def main(argv=None):
    ap = argparse.ArgumentParser(prog="munshi")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("inputs")
    r.add_argument("--out", required=True)
    r.add_argument("--oracle", help="answer_key dir: answer review items from it (evaluation only)")
    r.add_argument("--accept-suggested", action="store_true", help="answer every review item with its suggestion")
    a = ap.parse_args(argv)
    reviewer = None
    if a.oracle:
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from evals.oracle import Oracle

        reviewer = Oracle(Path(a.oracle))
    elif a.accept_suggested:
        reviewer = lambda case, items: [{"id": i.id, "answer": i.suggested, "by": "auto-accept"} for i in items]  # noqa: E731
    case = Case(Path(a.inputs), Path(a.out))
    status = case.run(reviewer)
    print(json.dumps({"status": status, "open_review_items": [i.id for i in case.open_items(False)],
                      "summary": case.returns["summary"] if case.returns else None,
                      "qa_failures": case.qa["failures"] if case.qa else None}, indent=2))


if __name__ == "__main__":
    main()
