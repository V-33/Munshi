"""GSTIN check digit, implemented from the published algorithm (Luhn mod 36)."""
import re

_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_SHAPE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")


def check_char(first14: str) -> str:
    total = 0
    for pos, ch in enumerate(first14):
        weight = 1 if pos % 2 == 0 else 2  # weights 1,2,1,2,... from the left for a 14-char body
        product = _ALPHABET.index(ch) * weight
        total += product // 36 + product % 36
    return _ALPHABET[(36 - total % 36) % 36]


def gstin_is_valid(gstin) -> bool:
    if not isinstance(gstin, str) or not _SHAPE.match(gstin):
        return False
    return check_char(gstin[:14]) == gstin[14]
