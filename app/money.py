"""All money is integer pence."""
import re


def to_pence(value):
    match = re.fullmatch(r"£?\s*(\d{1,6})(?:\.(\d{1,2}))?", str(value).strip())
    if not match:
        return None
    return int(match[1]) * 100 + int((match[2] or "").ljust(2, "0"))


def pounds(pence):
    return "£{:.2f}".format(pence / 100)
