"""WooCommerce shops, through the public Store API.

The shop's own search ignores artist names, so the product list is downloaded once a
day and searched here. Prices always come live. Each version of a product (black LP,
red LP, CD) has its own price, so each version is its own listing.
"""
from ..http_client import SourceError
from .base import CatalogueFetcher, CatalogueLoading, has_words

FIELDS = "id,name,permalink,description,short_description,images,variations,categories"
MAX_VERSIONS = 40


class Fetcher(CatalogueFetcher):
    def __init__(self, *args):
        super().__init__(*args)
        self.api = self.source["url"] + "/wp-json/wc/store/v1/products"

    def download(self):
        products, page = {}, 1
        while True:
            items = self.http.get_json(
                "{}?category={}&per_page=100&page={}&_fields={}".format(self.api, self.source["categoryId"], page, FIELDS),
                patient=True,
            )
            products.update((item["id"], self.parser.summarise(item)) for item in items)
            if len(items) < 100:
                return list(products.values())
            page += 1

    def words_for(self, product_id):
        try:
            for product in self.catalogue():
                if any(str(version["id"]) == product_id for version in product["versions"]):
                    return " ".join(product["words"])
        except (CatalogueLoading, SourceError):
            pass
        return ""

    def search(self, query):
        scored = []
        for product in self.catalogue():
            if has_words(query, product["name"]):
                scored.append((0, product))
            elif has_words(query, product["name"] + " " + " ".join(product["words"])):
                scored.append((1, product))
        scored.sort(key=lambda pair: pair[0])

        versions = []
        for score, product in scored:
            for version in product["versions"]:
                parsed = self.parser.parse(product, version["text"])
                if parsed and self.wanted(parsed):
                    versions.append((str(version["id"]), product, dict(parsed, mentionedOnly=bool(score))))
        versions = versions[:MAX_VERSIONS]
        live = self.prices([v[0] for v in versions])
        return [self.build(i, product, parsed, live[i]) for i, product, parsed in versions if i in live]

    def refresh(self, listings):
        for start in range(0, len(listings), 50):
            batch = listings[start:start + 50]
            live = self.prices([item["productId"] for item in batch], patient=True)
            for item in batch:
                fresh = live.get(item["productId"])
                yield item, fresh and self.finish(dict(item, **self.price_fields(fresh)))

    def prices(self, ids, patient=False):
        if not ids:
            return {}
        items = self.http.get_json(
            "{}?type=variation&include={}&per_page=100&_fields=id,prices,is_in_stock,permalink,images".format(self.api, ",".join(ids)),
            patient,
        )
        return {str(item["id"]): item for item in items}

    def price_fields(self, item):
        price, regular = int(item["prices"]["price"]), int(item["prices"]["regular_price"])
        return {"pricePence": price, "wasPence": regular if regular > price else None, "inStock": bool(item["is_in_stock"])}

    def build(self, product_id, product, parsed, live):
        image = live["images"][0]["src"] if live.get("images") else product["image"]
        parsed.update(
            productId=product_id, ref=product_id, url=live.get("permalink") or product["url"],
            imageUrl=image, **self.price_fields(live)
        )
        return self.finish(parsed)
