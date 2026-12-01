"""The synthetic world: businesses, parties, items and prices. No real people or businesses.

GSTINs are generated with a valid check digit on made-up PANs (the 4th PAN letter is the entity type).
"""
import csv
import random
import string
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from faker import Faker

from refcalc.gstin import check_char

DATA = Path(__file__).resolve().parents[1] / "data"
RATES = {r["hsn"]: r for r in csv.DictReader(open(DATA / "hsn_rates.csv"))}
STATES = {r["code"]: r["name"] for r in csv.DictReader(open(DATA / "state_codes.csv"))}
CITIES = {"29": "Bengaluru", "27": "Pune", "33": "Chennai", "07": "New Delhi", "24": "Ahmedabad", "36": "Hyderabad",
          "09": "Lucknow", "19": "Kolkata", "32": "Kochi", "08": "Jaipur"}

# Unit price range (rupees, before GST) per HSN.
PRICES = {
    "0401": (54, 68), "0701": (25, 40), "0713": (90, 140), "1006": (55, 95), "1101": (38, 52), "1701": (40, 48),
    "0405": (520, 640), "0902": (380, 520), "1905": (8, 35), "2106": (18, 60), "3401": (28, 65), "3305": (95, 260),
    "3306": (45, 110), "2202": (35, 90), "6109": (299, 999), "6203": (699, 1899), "8471": (32000, 68000),
    "8473": (450, 3500), "8517": (9000, 28000), "8528": (18000, 42000), "8415": (26000, 38000), "8443": (7000, 16000),
    "3923": (3, 9), "9987": (800, 6000), "998314": (25000, 150000), "997212": (18000, 45000), "9984": (999, 2499),
    "996331": (250, 1800), "2710": (88, 95),
}

ARCHETYPES = {
    "kirana": {
        "label": "General store", "sell": ["0401", "0701", "0713", "1006", "1101", "1701", "0405", "0902", "1905",
                                           "2106", "3401", "3305", "3306", "2202"],
        "b2c_bills": (45, 90), "b2b_sales": (0, 2), "b2c_interstate": 0.0, "purchases": (8, 14),
        "qty": {"default": (1, 6)}, "wholesale_qty": (20, 120), "margin": (0.78, 0.9),
    },
    "d2c_apparel": {
        "label": "Online clothing seller", "sell": ["6109", "6203", "3401", "3305"],
        "b2c_bills": (35, 70), "b2b_sales": (1, 3), "b2c_interstate": 0.7, "purchases": (5, 9),
        "qty": {"default": (1, 3)}, "wholesale_qty": (40, 200), "margin": (0.45, 0.65),
    },
    "electronics": {
        "label": "Electronics and repair shop", "sell": ["8471", "8473", "8517", "8528", "8415", "8443", "9987"],
        "b2c_bills": (18, 35), "b2b_sales": (2, 4), "b2c_interstate": 0.25, "purchases": (6, 10),
        "qty": {"default": (1, 2), "8473": (1, 5)}, "wholesale_qty": (2, 10), "margin": (0.82, 0.92),
    },
    "it_services": {
        "label": "Small IT services firm", "sell": ["998314", "9987"],
        "b2c_bills": (0, 2), "b2b_sales": (4, 8), "b2c_interstate": 0.0, "purchases": (3, 5),
        "qty": {"default": (1, 1)}, "wholesale_qty": (1, 2), "margin": (0.0, 0.0),
    },
}
EXPENSES = ["997212", "9984", "3923", "996331", "2710"]
SERVICE_HSN = {"9987", "998314", "997212", "9984", "996331"}


@dataclass
class Party:
    name: str
    gstin: str | None
    state_code: str
    city: str
    address: str
    bank_alias: str = ""  # how the name appears in bank narrations


@dataclass
class World:
    rng: random.Random
    fake: Faker
    business: Party
    archetype: str
    suppliers: list = field(default_factory=list)
    customers: list = field(default_factory=list)


def make_gstin(rng: random.Random, state: str, entity: str = "C") -> str:
    letters = string.ascii_uppercase
    pan = "".join(rng.choice(letters) for _ in range(3)) + entity + rng.choice(letters) + \
        "".join(rng.choice(string.digits) for _ in range(4)) + rng.choice(letters)
    body = state + pan + rng.choice("123") + "Z"
    return body + check_char(body)


def corrupt_gstin(rng: random.Random, gstin: str) -> str:
    """Change the check digit so the GSTIN fails validation (a typo on a supplier's invoice)."""
    alphabet = string.digits + string.ascii_uppercase
    bad = rng.choice([c for c in alphabet if c != gstin[14]])
    return gstin[:14] + bad


def _firm_name(fake: Faker, rng: random.Random) -> str:
    stem = rng.choice([fake.last_name(), fake.first_name(), rng.choice(
        ["Shree", "Sai", "Ganesh", "Lakshmi", "Om", "Balaji", "Annapurna", "Kaveri", "Ganga", "Sagar", "Navkar"])])
    kind = rng.choice(["Traders", "Enterprises", "Wholesale", "Distributors", "Agencies", "& Sons", "Suppliers",
                       "Industries", "Marketing", "Pvt Ltd"])
    return f"{stem} {kind}"


def _alias(rng: random.Random, name: str) -> str:
    """A bank-narration version of a name: upper case, truncated, sometimes a typo."""
    s = name.upper().replace("PVT LTD", "PVT").replace("&", "AND")
    if rng.random() < 0.35 and len(s) > 6:
        i = rng.randrange(1, len(s) - 1)
        if s[i].isalpha():
            s = s[:i] + s[i + 1:]  # dropped letter
    return s[: rng.randint(12, 20)].strip()


def make_party(world_rng, fake, state, registered=True, entity="C", name=None):
    name = name or _firm_name(fake, world_rng)
    city = CITIES.get(state, STATES[state])
    p = Party(name=name, gstin=make_gstin(world_rng, state, entity) if registered else None, state_code=state,
              city=city, address=f"{fake.building_number()}, {fake.street_name()}, {city}")
    p.bank_alias = _alias(world_rng, name)
    return p


def make_world(seed: int, archetype: str) -> World:
    rng = random.Random(seed)
    fake = Faker("en_IN")
    fake.seed_instance(seed)
    state = rng.choice(["29", "27", "33", "07", "24", "36"])
    owner = fake.last_name()
    label = {"kirana": f"{owner} General Store", "d2c_apparel": f"{rng.choice(['Kurta', 'Thread', 'Loom', 'Cotton'])}"
             f"{rng.choice(['Craft', 'Story', 'Box', 'Lane'])} Apparel", "electronics": f"{owner} Electronics",
             "it_services": f"{owner} Tech Solutions"}[archetype]
    biz = make_party(rng, fake, state, entity="P" if archetype == "kirana" else "F", name=label)
    w = World(rng=rng, fake=fake, business=biz, archetype=archetype)
    others = [s for s in CITIES if s != state]
    for i in range(6):
        st = state if i < 4 else rng.choice(others)
        w.suppliers.append(make_party(rng, fake, st))
    for i in range(5):
        st = state if i < 3 else rng.choice(others)
        w.customers.append(make_party(rng, fake, st))
    return w


def unit_price(rng: random.Random, hsn: str) -> Decimal:
    lo, hi = PRICES[hsn]
    v = rng.uniform(lo, hi)
    if v > 1000:
        return Decimal(int(v // 10 * 10))
    return Decimal(f"{v:.2f}")
