"""Runs everything: search across sources, follow, update now, and price alerts."""
import importlib
import re
import threading
import time
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

from . import config as settings
from .covers import CoverFinder, image_width
from .database import Database
from .delivery import clean_postcode, delivery_pence, zone_for
from .fetchers.base import CatalogueLoading, now_iso
from .http_client import HttpClient, SourceError
from .money import to_pence
from .updater import UpdateError, Updater
from .variants import normalise, pressing_differences

IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}


def load_part(kind, name):
    if not re.fullmatch(r"[a-z_]+", name):
        raise SystemExit("Nome inválido de {} na configuração de uma loja: {}".format(kind, name))
    return importlib.import_module("app.{}.{}".format(kind, name))


class Orchestrator:
    def __init__(self, data_dir=settings.DATA_DIR, http=None):
        self.data_dir = Path(data_dir)
        self.config = settings.load_config(self.data_dir)
        self.version = (settings.ROOT / "VERSION").read_text().strip()
        self.db = Database(self.data_dir)
        self.http = http or HttpClient(self.config["requests"])
        self.fetchers = {}
        for name, source in self.config["sources"].items():
            parser = load_part("parsers", source["parser"]) if source.get("parser") else None
            self.fetchers[name] = load_part("fetchers", source["fetcher"]).Fetcher(
                source, self.http, parser, self.data_dir / "cache", self.config["formats"]
            )
        self.updater = Updater(settings.ROOT, self.data_dir, self.config["repository"], self.version, self.http)
        self.covers = CoverFinder(self.http)
        self.cover_lock = threading.Lock()
        self.restart = lambda: None  # set by the server
        self.searches = {}  # (source, query) -> (time, listings)
        self.seen = {}      # (source, productId) -> listing, so Follow only accepts real results
        self.update = {"running": False, "done": 0, "total": 0, "skipped": 0, "errors": [], "finishedAt": None}

    # Search

    def search(self, query):
        query = " ".join(query.split())[:100]
        if len(normalise(query)) < 2:
            raise ValueError("Type at least two letters.")
        automatic = [name for name, fetcher in self.fetchers.items() if fetcher.automatic]
        with ThreadPoolExecutor(len(automatic) or 1) as pool:
            answers = list(pool.map(lambda name: self.search_source(name, query), automatic))
        results = [listing for answer in answers for listing in answer.pop("listings")]
        results.sort(key=lambda r: (r.get("mentionedOnly", False), not r["inStock"], r["pricePence"]))
        with self.db.lock:
            return {"sources": answers, "results": [self.describe_result(r) for r in results]}

    def search_source(self, name, query):
        answer = {"id": name, "status": "ok", "message": None, "listings": []}
        key = (name, normalise(query))
        saved = self.searches.get(key)
        if saved and time.monotonic() - saved[0] < self.config["searchCacheMinutes"] * 60:
            answer["listings"] = saved[1]
            return answer
        try:
            listings = self.fetchers[name].search(query)
            self.searches[key] = (time.monotonic(), listings)
            self.seen.update({(name, item["productId"]): item for item in listings})
            answer["listings"] = listings
            if not listings:
                answer["message"] = self.config["sources"][name].get("emptyNote")
        except CatalogueLoading:
            answer["status"] = "loading"
        except SourceError as error:
            answer.update(status="error", message=str(error))
        except Exception:  # one broken source must not stop the others
            traceback.print_exc()
            answer.update(status="error", message="The shop's reply was not in the expected format.")
        return answer

    def describe_result(self, listing):
        record, _ = self.db.find_listing(listing["source"], listing["productId"])
        return {**listing, **self.cost(listing["source"], listing["pricePence"]), "recordId": record and record["id"]}

    # Costs

    @property
    def zone(self):
        return zone_for(self.config["postcode"], self.config["zones"])

    def cost(self, source, pence):
        delivery = delivery_pence(pence, self.config["sources"][source]["delivery"], self.zone)
        return {"deliveryPence": delivery, "deliveredPence": None if delivery is None else pence + delivery}

    def ranked(self, record):
        """Buyable listings, cheapest first. Unknown delivery ranks below known totals."""
        offers = []
        for listing in record["listings"]:
            if listing["inStock"] and not listing["gone"] and listing["source"] in self.config["sources"]:
                pence = listing["prices"][-1]["pence"]
                offers.append({"source": listing["source"], "pricePence": pence, **self.cost(listing["source"], pence)})
        return sorted(offers, key=lambda o: (o["deliveredPence"] is None, o["deliveredPence"] or o["pricePence"]))

    # Following

    def follow(self, source, productId, recordId=None):
        found = self.seen.get((source, str(productId)))
        if not found:
            raise ValueError("Search for this record again, then follow it.")
        with self.db.lock:
            if self.db.find_listing(source, str(productId))[0]:
                raise ValueError("You already follow this one.")
            if recordId:
                self.db.record(recordId)
        cover = None if recordId else self.save_cover(found)
        with self.db.lock:
            record = self.db.follow(found, cover, recordId)
            self.check_alert(record)
            self.db.save()
        self.improve_covers_soon()
        return {"recordId": record["id"]}

    def save_cover(self, listing):
        """Keeps a local copy, so the shelf still works when a shop removes the record."""
        url = listing.get("imageUrl") or ""
        parts = urlsplit(url)
        if parts.scheme != "https" or parts.hostname not in self.config["sources"][listing["source"]].get("imageHosts", []):
            return None
        try:
            body, headers = self.http.get(url)
        except SourceError:
            return None
        return self.store_cover(body, headers)

    def store_cover(self, body, headers):
        ending = IMAGE_TYPES.get(headers.get("Content-Type", "").split(";")[0].strip())
        if not ending:
            return None
        name = uuid.uuid4().hex + ending
        folder = self.data_dir / "covers"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(body)
        return name

    def unfollow(self, recordId):
        with self.db.lock:
            record = self.db.unfollow(recordId)
            self.db.save()
        if record["cover"]:
            (self.data_dir / "covers" / record["cover"]).unlink(missing_ok=True)

    def remove_listing(self, recordId, source, productId):
        with self.db.lock:
            record = self.db.record(recordId)
            left = [x for x in record["listings"] if (x["source"], x["productId"]) != (source, productId)]
            if not left:
                raise ValueError("This is the only shop. Use Stop following instead.")
            record["listings"] = left
            self.check_alert(record)
            self.db.save()

    def set_artist(self, recordId, artist):
        with self.db.lock:
            record = self.db.record(recordId)
            record["artist"] = " ".join(str(artist).split())[:120] or None
            record.update(artistSuggestion=None, coverChecked=False)
            self.db.save()
        self.improve_covers_soon()

    def set_threshold(self, recordId, price):
        pence = None if str(price or "").strip() == "" else to_pence(price)
        if pence is None and str(price or "").strip():
            raise ValueError("Enter a price such as 24.99.")
        with self.db.lock:
            record = self.db.record(recordId)
            record["thresholdPence"] = pence or None
            self.check_alert(record)
            self.db.save()

    def set_manual_price(self, recordId, source, price, url=""):
        fetcher = self.fetchers.get(source)
        if not fetcher or fetcher.automatic:
            raise ValueError("Prices for that shop are updated automatically.")
        pence = to_pence(price)
        if not pence:
            raise ValueError("Enter a price such as 24.99.")
        if url and not url.startswith("https://"):
            raise ValueError("The link must start with https://")
        found = {
            "source": source, "productId": "manual-" + recordId, "url": url or None, "pricePence": pence,
            "inStock": True, "preOrder": False, "checkedAt": now_iso(),
        }
        with self.db.lock:
            record = self.db.record(recordId)
            owner, listing = self.db.find_listing(source, found["productId"])
            if owner:
                found["url"] = found["url"] or listing["url"]
                self.db.add_price(listing, found)
            else:
                self.db.follow({**{k: record.get(k) for k in ("format", "discCount", "colour", "editions")}, **found}, None, recordId)
            self.check_alert(record)
            self.db.save()

    # Larger covers and artist suggestions

    def improve_covers_soon(self):
        if self.config["covers"]["enabled"]:
            threading.Thread(target=self.improve_covers, daemon=True).start()

    def improve_covers(self):
        """Each record is looked up until there is an answer. A busy service is tried again next time."""
        with self.cover_lock:
            with self.db.lock:
                waiting = [dict(r) for r in self.db.data["records"]
                           if not r.get("coverChecked" if r["artist"] else "artistChecked")]
            for record in waiting:
                try:
                    if record["artist"]:
                        self.improve_cover(record)
                    else:
                        self.suggest_artist(record)
                except SourceError:
                    return
                except Exception:  # extras must never get in the way
                    traceback.print_exc()
                    return

    def suggest_artist(self, record):
        words = " ".join(self.fetchers[x["source"]].words_for(x["productId"]) for x in record["listings"] if x["source"] in self.fetchers)
        name = self.covers.suggest_artist(record["title"], words) if words else None
        self.save_extras(record, artistChecked=True, artistSuggestion=name)

    def improve_cover(self, record):
        old = self.data_dir / "covers" / record["cover"] if record["cover"] else None
        width = image_width(old.read_bytes()) if old and old.is_file() else 0
        found = None
        if width < self.config["covers"]["goodWidth"]:
            found = self.covers.cover(record["title"], record["artist"])
        name = self.store_cover(*found) if found and image_width(found[0]) > width else None
        saved = self.save_extras(record, coverChecked=True, **({"cover": name} if name else {}))
        unused = old if saved else name and self.data_dir / "covers" / name
        if name and unused:
            unused.unlink(missing_ok=True)

    def save_extras(self, record, **changes):
        """False when the record was unfollowed, or its artist changed, during the lookup."""
        with self.db.lock:
            for current in self.db.data["records"]:
                if current["id"] == record["id"] and current["artist"] == record["artist"]:
                    current.update(changes)
                    self.db.save()
                    return True
        return False

    # Alerts

    def check_alert(self, record):
        """One alert when a price first drops below the limit, and one for each lower price after."""
        limit = record["thresholdPence"]
        below = [o for o in self.ranked(record) if limit and (o["deliveredPence"] or o["pricePence"]) < limit]
        if not below:
            record["alertedPence"] = None
            return
        best = below[0]
        pence = best["deliveredPence"] or best["pricePence"]
        if record["alertedPence"] is not None and pence >= record["alertedPence"]:
            return
        record["alertedPence"] = pence
        self.db.data["notifications"].insert(0, {
            "id": "n" + uuid.uuid4().hex[:10], "recordId": record["id"], "source": best["source"],
            "pence": pence, "deliveryKnown": best["deliveredPence"] is not None,
            "thresholdPence": limit, "date": now_iso(), "read": False,
        })

    def mark_read(self, id):
        with self.db.lock:
            for note in self.db.data["notifications"]:
                if id in ("all", note["id"]):
                    note["read"] = True
            self.db.save()

    # Update now

    def update_now(self):
        recent = (datetime.now(timezone.utc) - timedelta(minutes=self.config["minutesBetweenUpdates"])).isoformat()
        jobs, skipped = {}, 0
        with self.db.lock:
            if self.update["running"]:
                raise ValueError("An update is already running.")
            for record in self.db.data["records"]:
                for listing in record["listings"]:
                    fetcher = self.fetchers.get(listing["source"])
                    if not fetcher or not fetcher.automatic:
                        continue
                    if listing["checkedAt"] > recent:
                        skipped += 1
                    else:
                        jobs.setdefault(listing["source"], []).append(dict(listing))
            total = sum(map(len, jobs.values()))
            self.update = {
                "running": bool(jobs), "done": 0, "total": total, "skipped": skipped, "errors": [],
                "finishedAt": None if jobs else now_iso(),
            }
        if jobs:
            threading.Thread(target=self.run_update, args=(jobs,), daemon=True).start()

    def run_update(self, jobs):
        try:
            with ThreadPoolExecutor(len(jobs)) as pool:
                list(pool.map(lambda name: self.update_source(name, jobs[name]), jobs))
        finally:
            self.update.update(running=False, finishedAt=now_iso())
            self.improve_covers_soon()

    def update_source(self, name, listings):
        try:
            for old, fresh in self.fetchers[name].refresh(listings):
                with self.db.lock:
                    self.update["done"] += 1
                    record, listing = self.db.find_listing(name, old["productId"])
                    if not record:
                        continue  # removed from the shelf meanwhile
                    if fresh:
                        self.db.add_price(listing, fresh)
                    else:
                        listing.update(gone=True, inStock=False, checkedAt=now_iso())
                    self.check_alert(record)
                    self.db.save()
        except Exception as error:
            if not isinstance(error, SourceError):
                traceback.print_exc()
            message = str(error) if isinstance(error, SourceError) else "The shop's reply was not in the expected format."
            self.update["errors"].append({"source": name, "message": message})

    # New versions of the app

    def check_version(self):
        self.updater.check()

    def check_version_quietly(self):
        try:
            self.updater.check()
        except UpdateError:
            pass  # offline is fine: the user can check by hand

    def install_version(self):
        with self.db.lock:  # nothing can be saved while files are being replaced
            if self.update["running"]:
                raise UpdateError("Wait until the price update has finished.")
            self.updater.install()
            print("\n{}, instalando a versão {}. O app vai reiniciar sozinho.".format(self.config["userName"], self.updater.latest), flush=True)
            self.restart()

    # Settings and the page's view of everything

    def save_settings(self, postcode, delivery):
        code = clean_postcode(postcode)
        if not code:
            raise ValueError("Enter a full UK postcode, such as SW1A 1AA.")
        sources = {}
        for name, price in delivery.items():
            if name not in self.config["sources"]:
                raise ValueError("Unknown shop.")
            blank = str(price).strip() == ""
            if not blank and to_pence(price) is None:
                raise ValueError("Enter delivery as a price such as 3.50, or leave it empty.")
            sources[name] = {"delivery": {"flatPence": None if blank else to_pence(price)}}
        settings.save_settings({"postcode": code, "sources": sources}, self.data_dir)
        with self.db.lock:
            fresh = settings.load_config(self.data_dir)
            self.config["postcode"] = fresh["postcode"]
            for name, source in fresh["sources"].items():
                self.config["sources"][name]["delivery"] = source["delivery"]
            for record in self.db.data["records"]:
                self.check_alert(record)
            self.db.save()

    def state(self):
        with self.db.lock:
            unread = {n["recordId"] for n in self.db.data["notifications"] if not n["read"]}
            records = []
            for record in self.db.data["records"]:
                listings = [
                    {
                        **listing, **self.cost(listing["source"], listing["prices"][-1]["pence"]),
                        "pricePence": listing["prices"][-1]["pence"],
                        "differences": pressing_differences(record, listing),
                    }
                    for listing in record["listings"] if listing["source"] in self.config["sources"]
                ]
                ranked = self.ranked(record)
                records.append({**record, "listings": listings, "best": ranked[0] if ranked else None, "unread": record["id"] in unread})
            return {
                "appName": self.config["appName"], "version": self.version, "newVersion": self.updater.latest,
                "postcode": self.config["postcode"], "zone": self.zone,
                "sources": [
                    {
                        "id": name, "name": s["name"], "searchUrl": s["searchUrl"], "note": s.get("note"),
                        "automatic": self.fetchers[name].automatic, "flatPence": s["delivery"].get("flatPence"),
                    }
                    for name, s in self.config["sources"].items()
                ],
                "records": records, "notifications": list(self.db.data["notifications"]), "update": dict(self.update),
            }
