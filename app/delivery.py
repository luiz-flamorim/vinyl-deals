"""Delivery cost for one record. A missing rate is unknown, never £0."""
import re

POSTCODE = re.compile(r"([A-Z]{1,2})(\d[A-Z\d]?)\s*(\d[A-Z]{2})")


def clean_postcode(text):
    """Finds the postcode in a postcode or a full address. Returns 'SW1A 1AA' or None."""
    found = re.findall(r"\b([A-Z]{1,2}\d[A-Z\d]?)\s*(\d[A-Z]{2})\b", str(text).upper())
    return " ".join(found[-1]) if found else None


def zone_for(postcode, zones):
    match = POSTCODE.fullmatch((postcode or "").upper())
    if not match:
        return None
    area, district = match[1], int(re.match(r"\d+", match[2])[0])
    for zone, prefixes in zones.items():
        for prefix in prefixes:
            part = re.fullmatch(r"([A-Z]+)(?:(\d+)-(\d+))?", prefix)
            if part[1] == area and (not part[2] or int(part[2]) <= district <= int(part[3])):
                return zone
    return "mainland"


def delivery_pence(item_pence, rule, zone):
    """Returns pence, or None when the rate is unknown."""
    if zone is None or zone not in rule.get("zones", []):
        return None
    free = rule.get("freeFrom")
    if free:
        over = item_pence >= free["pence"] if free["inclusive"] else item_pence > free["pence"]
        if over:
            return 0
    flat, each = rule.get("flatPence"), rule.get("perItemPence")
    if flat is None and each is None:
        return None
    cost = (flat or 0) + (each or 0)
    cap = rule.get("capPence")
    return cost if cap is None else min(cost, cap)
