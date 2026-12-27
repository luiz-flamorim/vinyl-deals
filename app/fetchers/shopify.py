"""Shopify shops, through the public search-suggestion feed."""
from urllib.parse import quote

from ..http_client import NotFound, SourceError
from ..money import to_pence
from .base import Fetcher as Base, has_words

BATCH = 10  # the most the feed returns


def https(url):
    return "https:" + url if url and url.startswith("//") else url


class Fetcher(Base):
    def suggest(self, query, patient=False):
        data = self.http.get_json(
            "{}/search/suggest.json?q={}&resources%5Btype%5D=product&resources%5Blimit%5D={}".format(
                self.source["url"], quote(query), BATCH), patient,
        )
        return data["resources"]["results"]["products"]

    def search(self, query):
        found = []
        for item in self.suggest((query + " " + self.source.get("searchSuffix", "")).strip()):
            listing = self.read({
                "id": item["id"], "handle": item["handle"], "title": item["title"], "html": item["body"],
                "type": item["type"], "tags": item["tags"], "available": item["available"],
                "pricePence": to_pence(item["price"]), "wasPence": to_pence(item["compare_at_price_max"]),
                "image": item["image"],
            })
            # The shop fills spare places with unrelated records.
            if listing and has_words(query, listing["rawTitle"]):
                found.append(listing)
        return found

    def refresh(self, listings):
        """One request checks up to ten records. A record missing from the answer is checked alone."""
        for start in range(0, len(listings), BATCH):
            batch = [item for item in listings[start:start + BATCH] if item["productId"].isdigit()]
            query = " OR ".join("id:" + item["productId"] for item in batch)
            live = {str(item["id"]): item for item in self.suggest(query, patient=True)}
            for listing in batch:
                item = live.get(listing["productId"])
                if item:
                    price, was = to_pence(item["price"]), to_pence(item["compare_at_price_max"])
                    title = item["title"]
                else:
                    try:
                        item = self.http.get_json("{}/products/{}.js".format(self.source["url"], quote(listing["ref"])), patient=True)
                    except NotFound:
                        yield listing, None
                        continue
                    price, was, title = item["price"], item["compare_at_price"], item["title"]
                if not price:
                    raise SourceError("The shop's reply was not in the expected format.")
                yield listing, self.finish(dict(
                    listing, pricePence=price, wasPence=was if (was or 0) > price else None,
                    inStock=bool(item["available"]), preOrder="PRE-ORDER" in title,
                ))

    def read(self, product):
        listing = self.parser.parse(product)
        if not listing or not self.wanted(listing):
            return None
        listing.update(
            productId=str(product["id"]), ref=product["handle"],
            url="{}/products/{}".format(self.source["url"], product["handle"]),
            pricePence=product["pricePence"],
            wasPence=product["wasPence"] if (product["wasPence"] or 0) > product["pricePence"] else None,
            inStock=bool(product["available"]), imageUrl=https(product["image"]),
        )
        return self.finish(listing)
