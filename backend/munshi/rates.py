"""Rate lookup from data/hsn_rates.csv. The model may suggest an HSN code; only this table supplies rates."""
import csv
from dataclasses import dataclass
from functools import lru_cache

from .paths import DATA


@dataclass(frozen=True)
class Rate:
    hsn: str
    description: str
    rate: str  # "0", "5", "18", "40" or "NONGST"
    uqc: str
    account: str
    blocked_itc: bool


@lru_cache
def table() -> dict[str, Rate]:
    out = {}
    with open(DATA / "hsn_rates.csv") as f:
        for r in csv.DictReader(f):
            out[r["hsn"]] = Rate(r["hsn"], r["description"], r["rate"], r["uqc"], r["account"], r["blocked_itc"] == "Y")
    return out


def lookup(hsn: str) -> Rate | None:
    hsn = str(hsn).strip()
    t = table()
    # exact match, then the longest known prefix (an 8-digit HSN maps to its 4/6-digit heading)
    for n in range(len(hsn), 3, -1):
        if hsn[:n] in t:
            return t[hsn[:n]]
    return None
