"""What Records has no data feed, so the facts are read from its artist and item pages."""
import html
import re
from datetime import datetime

from ..money import to_pence
from ..variants import normalise, parse_colour, parse_editions, parse_weight

I = re.IGNORECASE
ENCODING = "cp1252"
COUNTS = {"double": 2, "triple": 3, "quadruple": 4}
# A name is the album followed by the pressing: "Animals 50 Limited Orange Vinyl LP".
PRESSING = re.compile(
    r"[\s,(\[]+(?:\d+(?:st|nd|rd|th)\s+anniversary|\d+\s+year\s+anniversary|\d{4}\s+remaster(?:ed)?|limited|limtied|numbered|"
    r"gatefold|deluxe|colou?red|\d{3}\s?g(?:ram)?|vinyl|\d*lp|picture disc|rsd|audiophile|remastered|\d+\s?(?:\"|inch))(?!\w)", I)
NOT_A_COLOUR = re.compile(r"\b(gatefold|reissue|eco|blue note|tone poet)\b|\([^)]*\)|\"", I)


def text_of(value):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", value or "")).split())


def artists(page):
    """The artists on one page of the A to Z list, as [name, path]."""
    found = re.findall(r'href="(/artists/[^"/]+/\d+\.htm)"[^>]*>(.*?)</a>', page, re.S)
    return [[normalise(text_of(name)), path] for path, name in found]


def page_count(page):
    found = re.search(r"Page \d+ of (\d+)", page)
    return int(found[1]) if found else 1


def items(page):
    """The products on an artist's page."""
    return [item for item in map(read, page.split('product-listing">')[1:]) if item]


def item(page):
    """The main product on an item's own page. Later ones are suggestions."""
    return read(page.partition('class="product-main"')[2].partition("You May Also Like")[0], single=True)


def read(block, single=False):
    name = re.search(r"<h1>(.*?)</h1>" if single else r'<h3><a href="[^"]*">(.*?)</a>', block, re.S)
    product_id = re.search(r'name="item" value="(\d+)"', block)
    price = re.search(r'class="price">(.*?)</p>', block, re.S)
    amounts = [to_pence(p) for p in re.findall(r">&pound;([\d,.]+)<", price[1].replace(",", ""))] if price else []
    if not name or not product_id or not amounts or not amounts[-1]:
        return None
    facts = {
        key: text_of(value) for key, value in
        re.findall(r"(Release Date|Format|Label):(?:</strong>)?\s*(.*?)(?:<br|</p>)", block, re.S)
    }
    path = re.search(r'href="(/items/[\w./-]+/\d+\.htm)"', block)
    image = re.search(r'src="(/media/[\w./-]+)"', block)
    artist = re.search(r'by <a href="/artists/[^"]*">(.*?)</a>', block, re.S)
    button = re.search(r'type="submit"[^>]*value="(Buy|Pre Order)"', block)
    return {
        "id": product_id[1], "path": path and path[1], "image": image and image[1],
        "name": text_of(name[1]), "artist": text_of(artist[1]) if artist else None,
        "facts": facts, "pricePence": amounts[-1], "wasPence": amounts[0] if amounts[0] > amounts[-1] else None,
        "inStock": bool(button), "preOrder": bool(button) and button[1] == "Pre Order",
    }


def release_date(text):
    try:
        return datetime.strptime(text, "%d %B %Y").strftime("%Y-%m-%d")
    except ValueError:
        return None


def parse(product):
    """Returns the facts for one product, or None when it is not a new record."""
    kind, name = product["facts"].get("Format", ""), product["name"]
    if not re.search(r"\bvinyl\b", kind, I) or re.search(r"\b(used|second[- ]hand)\b", name, I):
        return None
    cut = PRESSING.search(name, 1)
    title = name[:cut.start()].strip(" ,-") if cut else name
    details = name[cut.start():] if cut else ""
    size = re.search(r"\b(7|10|12)\s?(?:\"|inch)", kind + " " + details, I)
    count = re.search(r"\b(\d+)LP\b", details, I)
    # "Limited Spark In The Dark LP" leaves out the word that marks a colour.
    disc = details if re.search(r"\bvinyl\b", details, I) else re.sub(r"\b\d*LP\b", "Vinyl LP", details, count=1, flags=I)
    released = release_date(product["facts"].get("Release Date", ""))
    return {
        "medium": "vinyl", "rawTitle": name, "artist": product["artist"], "title": title,
        "label": product["facts"].get("Label") or None, "catalogueNumber": None,
        "format": size[1] + '"' if size else "LP",
        "discCount": int(count[1]) if count else next((n for word, n in COUNTS.items() if word in kind.lower()), 1),
        "colour": parse_colour(NOT_A_COLOUR.sub(" ", disc)), "weightGrams": parse_weight(name), "editions": parse_editions(name),
        "country": None, "year": released and released[:4], "reissue": False,
        "releaseDate": released, "versionText": name,
    }
