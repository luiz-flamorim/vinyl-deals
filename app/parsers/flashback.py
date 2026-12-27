"""Flashback lists its facts as '<small>LABEL; CAT NO - </small>4AD; CAD3014<br>'."""
import html
import re

from ..variants import parse_colour, parse_editions, parse_weight


def clean(text):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text)).split())


def split_name(product_title, heading):
    """'TYLER, THE CREATOR, Igor (...)' with heading 'TYLER, THE CREATOR - IGOR'.

    The heading settles which comma ends the artist."""
    for comma in re.finditer(", ", product_title):
        artist = product_title[:comma.start()]
        if not heading.upper().startswith(artist.upper() + " - "):
            continue
        rest = heading[len(artist) + 3:]
        title = product_title[comma.end():comma.end() + len(rest)]
        if title.upper() == rest.upper():
            return artist, title.strip()
    artist, dash, title = heading.partition(" - ")
    return (artist.strip(), title.strip()) if dash else None


def parse(product):
    """Returns a listing, or None when it is used or not a record."""
    facts = {
        clean(name).upper(): clean(value)
        for name, value in re.findall(r"<small>([^<]*?)\s*-\s*</small>(.*?)(?=<br|$)", product["html"] or "", re.S | re.I)
    }
    kind = product["type"]
    if not re.search(r"\bnew\b", kind, re.I) or re.search(r"\bused\b", kind, re.I) or facts.get("CONDITION", "").upper() != "NEW":
        return None
    disc = re.fullmatch(r'(?:(\d+)\s*x\s*)?(LP|12"|10"|7")(.*)', facts.get("FORMAT", ""), re.I)
    heading = re.search(r"<b>(.*?)</b>", product["html"], re.S | re.I)
    raw_title = clean(product["title"])
    name = split_name(raw_title, clean(heading[1])) if heading else None
    if not disc or not name or not product["pricePence"]:
        return None

    label, _, catalogue = facts.get("LABEL; CAT NO", "").partition(";")
    country, _, year = facts.get("COUNTRY / YEAR OF RELEASE", "").partition("/")
    features = facts.get("FEATURES", "")
    wording = name[1] + ", " + features
    release = re.search(r"RELEASE DATE - (\d{2})/(\d{2})/(\d{4})", product["title"], re.I)
    return {
        "medium": "vinyl", "rawTitle": raw_title, "artist": name[0], "title": name[1],
        "label": label.strip() or None, "catalogueNumber": catalogue.strip() or None,
        "format": (disc[2].upper() + " " + disc[3].strip()).strip(), "discCount": int(disc[1] or 1),
        "colour": parse_colour(features), "weightGrams": parse_weight(wording), "editions": parse_editions(wording),
        "country": country.strip() or None, "year": re.sub(r"\s*reissue$", "", year.strip(), flags=re.I) or None,
        "reissue": "reissue" in year.lower(),
        "preOrder": "PRE-ORDER" in product["title"],
        "releaseDate": "{}-{}-{}".format(release[3], release[2], release[1]) if release else None,
    }
