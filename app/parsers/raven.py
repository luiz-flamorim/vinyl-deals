"""Raven Records names the album and each version, but has no artist, label or catalogue field."""
import html
import re

from ..variants import normalise, parse_colour, parse_editions, parse_weight

I = re.IGNORECASE
VINYL = re.compile(r'\b(vinyl|viny|viyl|\d*x?lps?\d?|picture disc)\b|\b(7|10|12)("|”|″|\s?inch)', I)
COUNTS = {"double": 2, "triple": 3, "quad": 4}


def text_of(value):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", value or "")).split())


def summarise(item):
    """The part of a product kept for searching: words only, never the shop's description."""
    name = text_of(item["name"])
    versions = [
        {"id": v["id"], "text": text_of(" ".join(a["value"] or "" for a in v["attributes"]))}
        for v in item["variations"]
    ]
    return {
        "id": item["id"], "name": name, "url": item["permalink"],
        "image": item["images"][0]["src"] if item["images"] else None,
        "words": sorted(set(normalise(text_of(item["description"] + " " + item["short_description"])).split())),
        "preOrder": any(re.search(r"pre-?order", c["name"], I) for c in item["categories"]),
        "versions": versions,
    }


def disc_count(text):
    for word, count in COUNTS.items():
        if re.search(r"\b" + word + r"\b", text, I):
            return count
    number = re.search(r"\b(\d)\s?x?\s?LP\b|\bLP\s?x?(\d)\b", text, I)
    return int(number[1] or number[2]) if number else 1


def parse(product, version):
    """Returns the facts for one version, or None when it is not a record."""
    if not VINYL.search(version):
        return None
    size = re.search(r'\b(7|10|12)(?:"|”|″|\s?inch)', version, I)
    name = product["name"]
    title = re.sub(r"\s*\([^)]*\b(vinyl|lp|signed)\b[^)]*\)", "", name, flags=I).strip() or name
    # The version says whether it is signed. The name only matters when the version is silent.
    wording = version if re.search(r"\bsigned\b", version, I) else name + ", " + version
    wording = re.sub(r"\bnot signed\b", "", wording, flags=I)
    colour_text = re.sub(r"\([^)]*\)", " ", version)
    return {
        "medium": "vinyl", "rawTitle": name + " – " + version, "artist": None, "title": title,
        "label": None, "catalogueNumber": None,
        "format": size[1] + '"' if size else "EP" if re.search(r"\bEP\b", version, I) else "LP",
        "discCount": disc_count(version), "colour": parse_colour(colour_text),
        "weightGrams": parse_weight(version), "editions": parse_editions(wording),
        "country": None, "year": None, "reissue": bool(re.search(r"\breissue\b", name, I)),
        "preOrder": product["preOrder"], "releaseDate": None, "versionText": version,
    }
