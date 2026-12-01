import random
import string

from hypothesis import given
from hypothesis import strategies as st

from munshi.gstin import is_valid, validate
from refcalc.gstin import check_char, gstin_is_valid

KNOWN_VALID = "27AAPFU0939F1ZV"  # a widely published example GSTIN


def test_known_example():
    assert gstin_is_valid(KNOWN_VALID) and is_valid(KNOWN_VALID)
    assert not gstin_is_valid(KNOWN_VALID[:-1] + "W") and not is_valid(KNOWN_VALID[:-1] + "W")


def test_reasons():
    assert validate("27AAPFU0939F1Z")[1].startswith("length")
    assert "state code" in validate("99AAPFU0939F1ZV")[1]
    assert "check digit" in validate("27AAPFU0939F1ZW")[1]


bodies = st.builds(
    lambda s, a, d, e, n: s + a + d + e + n + "Z",
    st.sampled_from(["07", "24", "27", "29", "33", "36"]),
    st.text(string.ascii_uppercase, min_size=5, max_size=5),
    st.text(string.digits, min_size=4, max_size=4),
    st.sampled_from(string.ascii_uppercase),
    st.sampled_from("123456789"),
)


@given(bodies)
def test_two_implementations_agree(body):
    g = body + check_char(body)
    assert gstin_is_valid(g) and is_valid(g)
    wrong = random.Random(body).choice([c for c in string.digits + string.ascii_uppercase if c != g[-1]])
    assert not gstin_is_valid(g[:-1] + wrong) and not is_valid(g[:-1] + wrong)


def test_repair_read_fixes_look_alike_characters_only_into_a_valid_gstin():
    from munshi.gstin import repair_read
    assert repair_read("27AAPFU0939F1ZV") is None            # already valid: nothing to repair
    assert repair_read("27AAPFUO939F1ZV") == "27AAPFU0939F1ZV"  # O read for 0 in a digit position
    assert repair_read("BENUVCUB09SP2ZH") is None             # garbage stays garbage
