"""What every fetcher provides. A source config picks one by file name."""
import threading
import time
from datetime import datetime, timedelta, timezone

from ..config import read_json, write_json
from ..http_client import SourceError
from ..variants import normalise


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class CatalogueLoading(Exception):
    """The source is still downloading a list. Ask again shortly."""


class Fetcher:
    automatic = True

    def __init__(self, source, http, parser, cache_dir, formats):
        self.source, self.http, self.parser = source, http, parser
        self.cache_dir, self.formats = cache_dir, formats

    def search(self, query):
        """Returns a list of listings."""
        raise NotImplementedError

    def refresh(self, listings):
        """Yields (listing, fresh listing or None when gone). May raise SourceError."""
        raise NotImplementedError

    def words_for(self, product_id):
        """Words from the shop's own text, used to suggest an artist when it names none."""
        return ""

    def finish(self, listing):
        listing.update(source=self.source["id"], checkedAt=now_iso())
        return listing

    def wanted(self, listing):
        return listing["medium"] in self.formats


class CatalogueFetcher(Fetcher):
    """For shops that can't be searched directly. Keeps a list on disk and renews it in the background."""

    def __init__(self, *args):
        super().__init__(*args)
        self.path = self.cache_dir / (self.source["id"] + "-catalogue.json")
        self.lock = threading.Lock()
        self.loading = False
        self.error = None
        self.retry_at = 0

    def download(self):
        """Returns the whole list."""
        raise NotImplementedError

    def catalogue(self):
        """Returns the saved list, and starts a background download when it is old."""
        saved = read_json(self.path, {})
        oldest = datetime.now(timezone.utc) - timedelta(hours=self.source["catalogueHours"])
        if not saved or datetime.fromisoformat(saved["fetchedAt"]) < oldest:
            with self.lock:
                if not self.loading and time.monotonic() >= self.retry_at:
                    self.error = None
                    self.loading = True
                    threading.Thread(target=self.renew, args=(saved,), daemon=True).start()
        if saved:
            return saved["products"]
        if self.error:
            raise SourceError(self.error)
        raise CatalogueLoading()

    def renew(self, saved):
        try:
            products = self.download()
            if not products or len(products) < len(saved.get("products", [])) / 2:
                raise SourceError("The shop's list came back too short, so the old one was kept.")
            write_json(self.path, {"fetchedAt": now_iso(), "products": products})
        except Exception as error:
            self.error = str(error) if isinstance(error, SourceError) else "The shop's list could not be read."
            self.retry_at = time.monotonic() + 300
        finally:
            self.loading = False


def has_words(query, text):
    words = set(normalise(text).split())
    return all(word in words for word in normalise(query).split())
