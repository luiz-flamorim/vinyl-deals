"""Shops with no data feed and no search open to apps, read one artist at a time.

The A to Z list of artists is saved once a week. A search picks the matching artist and
reads that artist's pages in the background, so the whole shop is never downloaded.
"""
import string
import threading
import time

from ..http_client import NotFound, SourceError
from ..variants import normalise
from .base import CatalogueFetcher, CatalogueLoading, has_words

KEEP_SECONDS = 3600  # prices older than this are read again
MAX_PAGES = 15       # per artist, newest releases first
MAX_RESULTS = 40


def pick_artists(query, artists):
    """The artists a search most likely means, two at most: 'bowie', 'david bowie', 'david bowie low'."""
    query = normalise(query)
    words = set(query.split())
    joined = query.replace(" ", "")
    exact, inside, around = [], [], []
    for name, path in artists:
        theirs = set(name.split())
        if name.replace(" ", "") == joined:  # AC/DC and ACDC are the same
            exact.append((name, path))
        elif theirs and theirs < words and theirs != {"the"}:
            inside.append((name, path))
        elif words < theirs:
            around.append((name, path))
    around.sort(key=lambda a: len(a[0]))
    if exact:
        return exact[:1] + around[:1]
    if inside:
        longest = max(len(name.split()) for name, _ in inside)
        return [a for a in inside if len(a[0].split()) == longest][:2]
    return around[:2]


class Fetcher(CatalogueFetcher):
    def __init__(self, *args):
        super().__init__(*args)
        self.artists = {}  # artist path -> {"at", "listings", "loading", "error"}

    def page(self, path, patient=True):
        body, _ = self.http.get(self.source["url"] + path, patient)
        return body.decode(self.parser.ENCODING, "replace")

    def download(self):
        found = {}
        for letter in string.ascii_uppercase + "9":  # 9 is for names that start with a number
            found.update((path, name) for name, path in self.parser.artists(self.page(self.source["artistIndex"].format(letter=letter))))
        return [[name, path] for path, name in found.items()]

    def search(self, query):
        picks = pick_artists(query, self.catalogue())
        with self.lock:
            due = []
            for _, path in picks:
                known = self.artists.get(path)
                if not known or (not known["loading"] and time.monotonic() - known["at"] > KEEP_SECONDS):
                    self.artists[path] = {"at": time.monotonic(), "listings": [], "loading": True, "error": None}
                    due.append(path)
            if due:
                threading.Thread(target=lambda: [self.read_artist(path) for path in due], daemon=True).start()
        known = [self.artists[path] for _, path in picks]
        if any(artist["loading"] for artist in known):
            raise CatalogueLoading()
        found = {
            listing["productId"]: listing for artist in known for listing in artist["listings"]
            if has_words(query, (listing["artist"] or "") + " " + listing["rawTitle"])
            or has_words(query, (listing["artist"] or "").replace("/", "") + " " + listing["rawTitle"])
        }
        failed = next((artist for artist in known if artist["error"]), None)
        if failed and not found:
            for _, path in picks:
                self.artists.pop(path, None)  # so the next search tries again
            raise SourceError(failed["error"])
        return sorted(found.values(), key=lambda listing: not listing["inStock"])[:MAX_RESULTS]

    def read_artist(self, path):
        entry = self.artists[path]
        try:
            number, last = 1, 1
            while number <= min(last, MAX_PAGES):
                page = self.page(path if number == 1 else "{}?page={}&filter=".format(path, number))
                last = self.parser.page_count(page)
                entry["listings"] += [x for x in map(self.read, self.parser.items(page)) if x]
                number += 1
        except Exception as error:
            entry["error"] = str(error) if isinstance(error, SourceError) else "The shop's page was not in the expected format."
        finally:
            entry.update(loading=False, at=time.monotonic())

    def refresh(self, listings):
        for listing in listings:
            try:
                item = self.parser.item(self.page(listing["ref"]))
            except NotFound:
                yield listing, None
                continue
            if not item or item["id"] != listing["productId"]:
                raise SourceError("The shop's page was not in the expected format.")
            yield listing, self.finish(dict(listing, **{k: item[k] for k in ("pricePence", "wasPence", "inStock", "preOrder")}))

    def read(self, product):
        listing = self.parser.parse(product)
        if not listing or not product["path"] or not self.wanted(listing):
            return None
        listing.update(
            productId=product["id"], ref=product["path"], url=self.source["url"] + product["path"],
            imageUrl=product["image"] and self.source["url"] + product["image"],
            **{k: product[k] for k in ("pricePence", "wasPence", "inStock", "preOrder")}
        )
        return self.finish(listing)
