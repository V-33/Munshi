"""GSTIN validation for the pipeline (separate from refcalc's implementation on purpose)."""
import csv
import string

from .paths import DATA

_CHARS = string.digits + string.ascii_uppercase
STATES = {r["code"]: r["name"] for r in csv.DictReader(open(DATA / "state_codes.csv"))}


def _expected_check(body: str) -> str:
    acc = 0
    for i, ch in enumerate(reversed(body)):
        v = _CHARS.index(ch) * (2 if i % 2 == 0 else 1)
        acc += sum(divmod(v, 36))
    return _CHARS[-acc % 36]


def validate(gstin) -> tuple[bool, str]:
    """Return (ok, reason)."""
    if not gstin:
        return False, "missing"
    g = str(gstin).strip().upper()
    if len(g) != 15:
        return False, f"length {len(g)}, expected 15"
    if any(c not in _CHARS for c in g):
        return False, "invalid characters"
    if g[:2] not in STATES:
        return False, f"unknown state code {g[:2]}"
    if not (g[2:7].isalpha() and g[7:11].isdigit() and g[11].isalpha() and g[13] == "Z"):
        return False, "does not match the PAN-based GSTIN pattern"
    if _expected_check(g[:14]) != g[14]:
        return False, f"check digit should be {_expected_check(g[:14])}"
    return True, "ok"


def is_valid(gstin) -> bool:
    return validate(gstin)[0]
