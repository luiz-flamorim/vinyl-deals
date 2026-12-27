"""Larger covers and artist suggestions, from MusicBrainz and the Cover Art Archive.

Both are free for non-commercial use. MusicBrainz is often busy, so callers must
treat a SourceError as "try again later".
"""
import re
import struct
from urllib.parse import urlencode

from .http_client import NotFound
from .fetchers.base import has_words
from .variants import normalise

SEARCH = "https://musicbrainz.org/ws/2/release-group/?"
FRONT = "https://coverartarchive.org/release-group/{}/front-1200"
KINDS = ("Album", "EP", "Single")


def plain(name):
    """For comparing names: 'The Beatles' and 'BEATLES' are the same."""
    return re.sub(r"^the ", "", normalise(name))


def album_name(title):
    return re.sub(r"\s*[(\[].*$", "", title).strip() or title


def phrase(text):
    return '"' + re.sub(r'["\\]', " ", text) + '"'


def credit(group):
    return "".join(part["name"] + part.get("joinphrase", "") for part in group["artist-credit"])


class CoverFinder:
    def __init__(self, http):
        self.http = http

    def albums(self, title, artist=None):
        """Albums with exactly this title, and this artist when given."""
        title = album_name(title)
        query = "releasegroup:" + phrase(title) + (" AND artist:" + phrase(artist) if artist else "")
        found = self.http.get_json(SEARCH + urlencode({"query": query, "fmt": "json", "limit": 50}), patient=True)
        same = [
            group for group in found["release-groups"]
            if plain(group["title"]) == plain(title) and group.get("primary-type") in KINDS
            and (not artist or plain(credit(group)) == plain(artist))
        ]
        return sorted(same, key=lambda group: (KINDS.index(group["primary-type"]), len(group.get("secondary-types", []))))

    def cover(self, title, artist):
        """Returns (image, headers), or None when there is no certain match."""
        for group in self.albums(title, artist)[:1]:
            try:
                return self.http.get(FRONT.format(group["id"]), patient=True)
            except NotFound:
                pass
        return None

    def suggest_artist(self, title, words):
        """The one artist with an album of this name that the shop's own text also mentions."""
        names = {plain(credit(g)): credit(g) for g in self.albums(title) if has_words(credit(g), words)}
        return next(iter(names.values())) if len(names) == 1 else None


def image_width(body):
    """Width in pixels of a JPEG or PNG, or 0 when it can't be read."""
    if body[:8] == b"\x89PNG\r\n\x1a\n" and len(body) >= 24:
        return struct.unpack(">I", body[16:20])[0]
    if body[:2] != b"\xff\xd8":
        return 0
    at = 2
    while at + 9 <= len(body) and body[at] == 0xFF:
        marker, size = body[at + 1], struct.unpack(">H", body[at + 2:at + 4])[0]
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            return struct.unpack(">H", body[at + 7:at + 9])[0]
        at += 2 + size
    return 0
