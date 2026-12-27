"""Reads pressing details (format, colour, weight, edition) out of shop wording."""
import re
import unicodedata

I = re.IGNORECASE
COLOUR = re.compile(r"\b(black|white|red|blue|green|yellow|orange|purple|violet|lilac|lavender|pink|magenta|brown|gr[ea]y|silver|gold|golden|bronze|copper|cream|ivory|bone|turquoise|teal|aqua|cyan|jade|mint|emerald|olive|amber|ruby|crimson|maroon|burgundy|oxblood|coral|peach|apricot|clear|crystal|transparent|translucent|colou?red|splatter|marbled?|smoke|smoky|swirl|galaxy|glitter|neon|rainbow|zoetrope|picture disc|glow in the dark)\b", I)
NOT_THE_DISC = re.compile(r"\b(sleeves?|inners?|covers?|labels?|inserts?|posters?|booklets?|obi|series|stickers?|stickered|jackets?|gatefold|prints?|text|runouts?|slipmat|lettering|box|book|cd|bag)\b", I)
NOISE = re.compile(r"\b(limited|limtied|edition|indie|exclusive|deluxe|standard|audiophile|recycled|random|rsd|essential|anniversary|not signed|signed|double|triple|quad|\d+(?:st|nd|rd|th)|half[- ]speed|master(?:ed)?|remaster(?:ed)?|numbered|\d*[el]ps?|discs?|\d+\s*(?:g|gm|gram)s?|heavyweight|on|colou?red|colou?r|bio|eco|mix|\d+x?)\b", I)
EDITIONS = [(name, re.compile(pattern, I)) for name, pattern in (
    ("deluxe", r"\bdeluxe\b"), ("expanded", r"\bexpanded\b"), ("exclusive", r"\bexclusive\b"),
    ("dinked", r"\bdinked\b"), ("signed", r"(?<!not )\bsigned\b"), ("numbered", r"\bnumbered\b"),
    ("rsd", r"\b(rsd|record store day)\b"), ("half-speed", r"\bhalf[- ]speed\b"),
    ("mono", r"\bmono\b"), ("stereo", r"\bstereo\b"), ("remastered", r"\bremaster(ed)?\b"),
    ("bioplastic", r"\b(bio-?plastic|bio-?vinyl|eco-?vinyl|eco-?mix|recycled)\b"),
    ("box set", r"\bbox ?set\b"),
)]


def normalise(text):
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    text = re.sub(r"['’`]", "", text.replace("&", " and "))
    return re.sub(r"[\W_]+", " ", text).strip()


def parse_colour(features):
    """'Graphite Vinyl' names a colour we have no word for, so anything before 'vinyl' counts."""
    for part in features.split(","):
        if re.search(r"\bseries\b", part, I):
            continue
        before = re.match(r"(.*?)\b(?:vinyl|viny|viyl)\b", part, I)
        phrase = before[1] if before else re.split(r"\b(?:with|plus|includes?|including|featuring|download)\b", part, flags=I)[0]
        if NOT_THE_DISC.search(phrase) or (not before and not COLOUR.search(phrase)):
            continue
        words = NOISE.sub(" ", re.sub("picture disc", "picture", phrase, flags=I))
        colour = " ".join(re.sub(r"[^\w/&+ -]", " ", words).split()).strip(" &+-").lower()
        if colour:
            return colour
        if re.search(r"\bcolou?r(ed)?\b", phrase, I):
            return "unnamed colour"
    return None


def parse_editions(text):
    found = [name for name, pattern in EDITIONS if pattern.search(text)]
    anniversary = re.search(r"\b(\d+)(?:st|nd|rd|th)\s+anniversary\b", text, I)
    if anniversary:
        found.append(anniversary[1] + "th anniversary")
    elif re.search(r"\banniversary\b", text, I):
        found.append("anniversary")
    return sorted(found)


def parse_weight(text):
    match = re.search(r"\b(1[2-9]0|2[0-2]0)\s*(?:g|gm|gram)s?\b", text, I)
    return int(match[1]) if match else None


def pressing_differences(a, b):
    """Details that suggest two listings are not the same pressing."""
    def colour(item):
        key = " ".join(sorted(normalise(item.get("colour")).split()))
        return "" if key == "black" else key

    differences = []
    for name, left, right in (
        ("format", a.get("format"), b.get("format")),
        ("discs", a.get("discCount"), b.get("discCount")),
    ):
        if left != right:
            differences.append("{}: {} / {}".format(name, left, right))
    if colour(a) != colour(b):
        differences.append("colour: {} / {}".format(a.get("colour") or "not stated", b.get("colour") or "not stated"))
    left, right = a.get("editions") or [], b.get("editions") or []
    if left != right:
        differences.append("edition: {} / {}".format(", ".join(left) or "not stated", ", ".join(right) or "not stated"))
    return differences
