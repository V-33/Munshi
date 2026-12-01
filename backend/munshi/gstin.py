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


_TO_DIGIT = {"O": "0", "D": "0", "Q": "0", "I": "1", "L": "1", "Z": "2", "S": "5", "B": "8", "G": "6", "T": "7"}
_TO_LETTER = {v: k for k, v in {"O": "0", "I": "1", "Z": "2", "S": "5", "B": "8", "G": "6", "T": "7"}.items()}


def repair_read(gstin) -> str | None:
    """A GSTIN read off a photo can confuse look-alike characters (O and 0, I and 1, B and 8). The format fixes
    which positions are digits and which are letters, so swap look-alikes into the class each position needs.
    Returns the repaired GSTIN only if it then passes every check, else None."""
    g = (gstin or "").strip().upper().replace(" ", "")
    if len(g) != 15 or validate(g)[0]:
        return None
    out = []
    for i, ch in enumerate(g):
        if i in (0, 1, 7, 8, 9, 10):
            ch = _TO_DIGIT.get(ch, ch)
        elif i in (2, 3, 4, 5, 6, 11):
            ch = _TO_LETTER.get(ch, ch)
        elif i == 13 and ch == "2":
            ch = "Z"
        out.append(ch)
    fixed = "".join(out)
    return fixed if fixed != g and validate(fixed)[0] else None
