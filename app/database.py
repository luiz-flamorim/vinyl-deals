"""The JSON database: followed records, their prices, and notifications."""
import shutil
import threading
import uuid
from pathlib import Path

from .config import read_json, write_json

SCHEMA = 1
RECORD_FIELDS = (
    "artist", "title", "label", "catalogueNumber", "format", "discCount", "colour",
    "weightGrams", "editions", "country", "year", "reissue", "releaseDate",
)
LISTING_FIELDS = (
    "source", "productId", "ref", "url", "rawTitle", "wasPence", "inStock", "preOrder",
    "format", "discCount", "colour", "editions",
)


class Database:
    def __init__(self, data_dir):
        self.path = Path(data_dir) / "database.json"
        self.lock = threading.RLock()
        self.data = read_json(self.path, {"schema": SCHEMA, "records": [], "notifications": []})
        if self.data["schema"] > SCHEMA:
            raise SystemExit("Seus discos foram salvos por uma versão mais nova do app. Baixe a versão mais recente e tente de novo.")

    def save(self):
        if self.path.exists():
            shutil.copyfile(self.path, self.path.with_suffix(".backup.json"))
        write_json(self.path, self.data)

    def record(self, record_id):
        for record in self.data["records"]:
            if record["id"] == record_id:
                return record
        raise ValueError("That record is not on your shelf.")

    def find_listing(self, source, product_id):
        for record in self.data["records"]:
            for listing in record["listings"]:
                if (listing["source"], listing["productId"]) == (source, product_id):
                    return record, listing
        return None, None

    def follow(self, found, cover, record_id=None):
        """Adds a new record, or another shop's listing to an existing one."""
        if self.find_listing(found["source"], found["productId"])[0]:
            raise ValueError("You already follow this one.")
        if record_id:
            record = self.record(record_id)
            for field in RECORD_FIELDS:  # fill gaps only
                if record.get(field) in (None, []):
                    record[field] = found.get(field)
        else:
            record = {"id": "r" + uuid.uuid4().hex[:10], **{f: found.get(f) for f in RECORD_FIELDS}}
            record.update(cover=cover, followedAt=found["checkedAt"], thresholdPence=None, alertedPence=None, listings=[])
            self.data["records"].append(record)
        listing = {**{f: found.get(f) for f in LISTING_FIELDS}, "gone": False, "prices": []}
        record["listings"].append(listing)
        self.add_price(listing, found)
        return record

    @staticmethod
    def add_price(listing, found):
        for field in ("url", "wasPence", "inStock", "preOrder"):
            listing[field] = found.get(field, listing.get(field))
        listing.update(gone=False, checkedAt=found["checkedAt"])
        listing["prices"].append({"date": found["checkedAt"], "pence": found["pricePence"], "inStock": found["inStock"]})

    def unfollow(self, record_id):
        record = self.record(record_id)
        self.data["records"].remove(record)
        self.data["notifications"] = [n for n in self.data["notifications"] if n["recordId"] != record_id]
        return record
