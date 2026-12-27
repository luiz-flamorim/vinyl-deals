import io
import json
import tempfile
import threading
import time
import unittest
import unittest.mock
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from app import config
from app.delivery import clean_postcode, delivery_pence, zone_for
from app.http_client import BlockedError, HttpClient, NotFound, SourceError
from app.money import to_pence
from app.orchestrator import Orchestrator
from app.covers import CoverFinder, image_width
from app.fetchers.artist_pages import pick_artists
from app.parsers import raven, whatrecords
from app.parsers.flashback import split_name
from app.server import make_handler
from app.variants import parse_colour, pressing_differences

FIXTURES = Path(__file__).parent / "fixtures"
fixture = lambda name: json.loads((FIXTURES / name).read_text())
UK = ["mainland"]


class Delivery(unittest.TestCase):
    hmv = {"flatPence": 299, "freeFrom": {"pence": 2500, "inclusive": True}, "zones": UK}
    over = {"flatPence": None, "freeFrom": {"pence": 1000, "inclusive": False}, "zones": UK}

    def test_from_includes_the_threshold(self):
        self.assertEqual([delivery_pence(p, self.hmv, "mainland") for p in (2499, 2500, 2501)], [299, 0, 0])

    def test_over_does_not_and_unknown_is_never_free(self):
        self.assertEqual([delivery_pence(p, self.over, "mainland") for p in (999, 1000, 1001)], [None, None, 0])
        self.assertIsNone(delivery_pence(5000, self.hmv, "channelIslands"))
        self.assertIsNone(delivery_pence(5000, self.hmv, None))

    def test_cap(self):
        self.assertEqual(delivery_pence(5000, {"flatPence": 900, "capPence": 800, "zones": UK}, "mainland"), 800)

    def test_postcodes(self):
        zones = config.read_json(config.CONFIG_DIR / "config.json")["zones"]
        self.assertEqual(clean_postcode("1 High Street, London sw1a 1aa"), "SW1A 1AA")
        self.assertIsNone(clean_postcode("London"))
        found = [zone_for(p, zones) for p in ("SW1A 1AA", "BT1 1AA", "PA19 1AA", "PA20 1AA", "JE2 3AB", "")]
        self.assertEqual(found, ["mainland", "northernIreland", "mainland", "highlandsIslands", "channelIslands", None])

    def test_money(self):
        self.assertEqual([to_pence(v) for v in ("19.99", "£25", "4.5", "x", "-1", "")], [1999, 2500, 450, None, None, None])


class Parsing(unittest.TestCase):
    def test_colour(self):
        cases = {
            "Gatefold, Inner, Red Vinyl, Download": "red", "Inner, Transparent Blue": "transparent blue",
            "Die Cut Sleeve, Blue Inner": None, "Blue Note Classic Vinyl Series, Stereo": None,
            "Plain Sleeve, White Label": None, "Graphite Vinyl": "graphite", "Limited 180g Red Viny": "red",
            "Limited Edition Sunburst Colour Vinyl with Alternative Artwork": "sunburst",
            "Black Vinyl + Download Code": "black", "Random Colour Recycled Vinyl": "unnamed colour",
            "Inner, 180 Gram Vinyl": None, "DOUBLE 180G CHARCOAL/RED VINYL LP": "charcoal/red",
        }
        for text, colour in cases.items():
            self.assertEqual(parse_colour(text), colour, text)

    def test_comma_in_artist(self):
        self.assertEqual(split_name("TYLER, THE CREATOR, Igor (Columbia; 1)", "TYLER, THE CREATOR - IGOR"), ("TYLER, THE CREATOR", "Igor"))

    def test_raven_versions(self):
        product = {"name": "SCUM (SIGNED)", "preOrder": False}
        self.assertIsNone(raven.parse(product, "(SIGNED) DIGIPACK CD"))
        self.assertIsNone(raven.parse(product, "DOUBLE DVD/CD"))
        signed, plain = raven.parse(product, "(SIGNED) DOUBLE GOLD VINYL LP"), raven.parse(product, "(NOT SIGNED) VINYL LP2")
        self.assertEqual((signed["title"], signed["discCount"], signed["colour"], signed["editions"]), ("SCUM", 2, "gold", ["signed"]))
        self.assertEqual((plain["discCount"], plain["editions"]), (2, []))

    def test_what_records_names(self):
        def parse(name, kind="LP Vinyl"):
            found = whatrecords.parse({"name": name, "artist": "X", "facts": {"Format": kind}})
            return found and (found["title"], found["discCount"], found["colour"], found["format"])
        cases = {
            "Animals 50 Limited Orange Vinyl LP": ("Animals 50", 1, "orange", "LP"),
            "Low, 50th Anniversary Limited Half Speed Master 180gram Vinyl LP": ("Low", 1, None, "LP"),
            "Station to Station(50th Anniversary) Limited Half Speed Mastered LP": ("Station to Station", 1, None, "LP"),
            "Keep Planting Flowers Limited Gatefold Red Yellow Galaxy Vinyl LP": ("Keep Planting Flowers", 1, "red yellow galaxy", "LP"),
            "Oh! Limited Deluxe Gatefold Blue Note 180gram Vinyl 2LP Set": ("Oh!", 2, None, "LP"),
            "Look Back (Original Motion Picture Soundtrack) Limited Spring Green LP": ("Look Back (Original Motion Picture Soundtrack)", 1, "spring green", "LP"),
        }
        for name, facts in cases.items():
            self.assertEqual(parse(name), facts, name)
        self.assertEqual(parse('Lorraine Limited 7" Vinyl Single', "7inch Vinyl Single"), ("Lorraine", 1, None, '7"'))
        self.assertIsNone(parse("Low", "CD"))

    def test_what_records_pages(self):
        items = {i["id"]: i for i in whatrecords.items((FIXTURES / "whatrecords_artist.html").read_text())}
        self.assertEqual((items["113407"]["inStock"], items["114430"]["preOrder"]), (False, True))
        sale = next(i for i in items.values() if i["name"].startswith("The Next Day"))
        self.assertEqual((sale["pricePence"], sale["wasPence"], sale["artist"]), (3799, 4699, "DAVID BOWIE"))
        item = whatrecords.item((FIXTURES / "whatrecords_item.html").read_text())
        self.assertEqual((item["id"], item["pricePence"], item["preOrder"]), ("114345", 2499, True))

    def test_picking_an_artist(self):
        artists = [["david bowie", "a"], ["queen and david bowie", "b"], ["acdc", "c"], ["the", "d"], ["low", "e"]]
        picks = lambda q: [path for _, path in pick_artists(q, artists)]
        self.assertEqual([picks(q) for q in ("bowie", "David Bowie Low", "AC/DC", "the wall")], [["a", "b"], ["a"], ["c"], []])

    def test_different_pressings_are_flagged(self):
        a = {"format": "LP", "discCount": 1, "colour": None, "editions": []}
        self.assertEqual(pressing_differences(a, dict(a, colour="black")), [])
        self.assertEqual(len(pressing_differences(a, dict(a, colour="red", discCount=2, editions=["signed"]))), 3)


class Http(unittest.TestCase):
    settings = {"userAgent": "t", "secondsBetweenRequests": 5, "timeoutSeconds": 1, "maxTries": 3, "firstRetrySeconds": 60}

    def client(self, *replies):
        self.now, self.calls, replies = 0, 0, list(replies)

        def sleep(seconds):
            self.now += seconds

        def opener(request, timeout):
            self.calls += 1
            reply = replies.pop(0)
            if isinstance(reply, tuple):
                raise urllib.error.HTTPError("x", reply[0], "", reply[1], None)
            body = io.BytesIO(reply)
            body.headers = {}
            return body

        return HttpClient(self.settings, opener, sleep, lambda: self.now)

    def test_spacing(self):
        client = self.client(b"{}", b"{}")
        client.get("https://a.test/1")
        client.get("https://a.test/2")
        self.assertEqual(self.now, 5)

    def test_429_waits_when_patient_and_fails_fast_when_not(self):
        client = self.client((429, {"Retry-After": "90"}), b"{}")
        client.get("https://a.test/", patient=True)
        self.assertEqual(self.now, 90)
        client = self.client((429, {}), b"{}")
        for _ in range(2):
            self.assertRaises(SourceError, client.get, "https://a.test/")
        self.assertEqual(self.calls, 1)

    def test_403_stops_the_shop_for_good(self):
        client = self.client((403, {}), b"{}")
        for _ in range(2):
            self.assertRaises(BlockedError, client.get, "https://a.test/", True)
        self.assertEqual(self.calls, 1)


class FakeHttp:
    """Answers from saved replies. Tests never contact a shop."""
    def __init__(self):
        self.urls, self.price, self.gone, self.missing, self.fail = [], 1499, False, False, False

    def get(self, url, patient=False):
        if "whatrecords" in url:
            self.urls.append(url)
            if "filter=" in url:
                names = {"D": ("david-bowie/139", "David Bowie"), "Q": ("queen-and-david-bowie/918", "Queen &amp; David Bowie")}
                found = names.get(url[-1])
                return ('<a href="/artists/{}.htm">{}</a>'.format(*found) if found else "").encode(), {}
            if "/items/" in url and self.gone:
                raise NotFound("gone")
            page = "whatrecords_item.html" if "/items/" in url else "whatrecords_artist.html"
            return (FIXTURES / page).read_bytes(), {}
        return b"image", {"Content-Type": "image/jpeg"}

    def get_json(self, url, patient=False):
        self.urls.append(url)
        if self.fail:
            raise SourceError("The shop is busy.")
        if "id%3A" in url:
            item = fixture("flashback_product.json")
            found = [] if self.gone or self.missing else [{
                "id": item["id"], "title": item["title"], "available": True,
                "price": "{:.2f}".format(self.price / 100), "compare_at_price_max": "0.00"}]
            return {"resources": {"results": {"products": found}}}
        if "/search/suggest.json" in url:
            data = fixture("flashback_search.json")
            wiley = fixture("flashback_product.json")
            data["resources"]["results"]["products"].append({
                "id": wiley["id"], "handle": wiley["handle"], "title": wiley["title"], "body": wiley["description"],
                "type": wiley["type"], "tags": [], "available": True, "price": "14.99", "compare_at_price_max": "0.00",
                "image": "https://cdn.shopify.com/a.jpg"})
            return data
        if url.endswith(".js"):
            if self.gone:
                raise NotFound("gone")
            return dict(fixture("flashback_product.json"), price=self.price)
        if "type=variation" in url:
            ids = url.split("include=")[1].split("&")[0].split(",")
            return [{"id": int(i), "prices": {"price": str(self.price), "regular_price": "2000"}, "is_in_stock": True,
                     "permalink": "https://ravenrecordshop.com/product/x/", "images": []} for i in ids]
        return fixture("raven_catalogue.json")


class App(unittest.TestCase):
    def setUp(self):
        (config.ROOT / ".runtime").mkdir(exist_ok=True)
        folder = tempfile.TemporaryDirectory(dir=config.ROOT / ".runtime")
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        self.http = FakeHttp()
        self.app = Orchestrator(self.dir, self.http)
        self.app.save_settings("SW1A 1AA", {})
        self.app.config["minutesBetweenUpdates"] = -1
        self.app.config["covers"]["enabled"] = False

    def search(self, query):
        for _ in range(100):
            answer = self.app.search(query)
            if all(s["status"] != "loading" for s in answer["sources"]):
                return answer
            time.sleep(0.02)
        self.fail("catalogue never loaded")

    def follow_wiley(self):
        item = self.search("wiley")["results"][0]
        return self.app.follow(item["source"], item["productId"])["recordId"]

    def update(self):
        self.app.update_now()
        while self.app.update["running"]:
            time.sleep(0.01)

    def test_search_keeps_only_new_vinyl(self):
        results = self.search("metallica")["results"]
        self.assertEqual(len(results), 4)
        self.assertTrue(all(r["format"] == "LP" and r["source"] == "flashback" for r in results))

    def test_raven_finds_artists_named_only_in_the_description(self):
        results = self.search("xentrix")["results"]
        self.assertEqual({r["title"] for r in results}, {"ALLIED WITH THE ENEMY"})
        self.assertTrue(all("CD" not in r["versionText"] for r in results))
        saved = (self.dir / "cache" / "raven-catalogue.json").read_text()
        self.assertNotIn("veterans XENTRIX return", saved)

    def test_one_broken_shop_does_not_stop_the_other(self):
        self.search("xentrix")
        self.app.fetchers["flashback"].search = lambda q: 1 / 0
        with unittest.mock.patch("traceback.print_exc"):
            answer = self.search("void of time")
        self.assertEqual([s["status"] for s in answer["sources"]], ["error", "ok", "ok"])
        self.assertTrue(answer["results"])

    def test_banned_shops_are_never_contacted(self):
        self.follow_wiley()
        self.update()
        self.assertFalse([u for u in self.http.urls if "hmv" in u or "rarewaves" in u or "roughtrade" in u])

    def test_update_adds_a_dated_price_and_survives_a_restart(self):
        record_id = self.follow_wiley()
        self.http.price = 1299
        self.update()
        prices = Orchestrator(self.dir, self.http).db.record(record_id)["listings"][0]["prices"]
        self.assertEqual([p["pence"] for p in prices], [1499, 1299])
        self.assertTrue(all(p["date"] for p in prices))

    def test_failed_update_keeps_old_data(self):
        record_id = self.follow_wiley()
        self.http.fail = True
        self.update()
        self.assertEqual(len(self.app.db.record(record_id)["listings"][0]["prices"]), 1)
        self.assertEqual(self.app.update["errors"][0]["source"], "flashback")

    def test_record_missing_from_the_batch_is_checked_alone(self):
        record_id = self.follow_wiley()
        self.http.missing, self.http.price = True, 1100
        self.update()
        listing = self.app.db.record(record_id)["listings"][0]
        self.assertEqual((listing["prices"][-1]["pence"], listing["gone"]), (1100, False))

    def test_removed_product_is_marked_not_deleted(self):
        record_id = self.follow_wiley()
        self.http.gone = True
        self.update()
        listing = self.app.db.record(record_id)["listings"][0]
        self.assertTrue(listing["gone"])
        self.assertIsNone(self.app.state()["records"][0]["best"])

    def test_alerts(self):
        record_id = self.follow_wiley()
        notes = lambda: self.app.db.data["notifications"]
        self.app.set_threshold(record_id, "14.99")
        self.assertEqual(notes(), [])  # equal is not below
        for price, count in ((1400, 1), (1400, 1), (1300, 2), (1350, 2), (1600, 2), (1400, 3)):
            self.http.price = price
            self.update()
            self.assertEqual(len(notes()), count, price)
        self.assertFalse(notes()[0]["deliveryKnown"])
        self.assertTrue(self.app.state()["records"][0]["unread"])
        self.app.mark_read("all")
        self.assertFalse(self.app.state()["records"][0]["unread"])

    def test_known_delivery_counts_towards_the_limit(self):
        record_id = self.follow_wiley()
        self.app.save_settings("SW1A 1AA", {"flashback": "3.50"})
        self.app.set_threshold(record_id, "16")
        self.assertEqual(self.app.db.data["notifications"], [])
        self.app.set_threshold(record_id, "18.50")
        self.assertEqual(self.app.db.data["notifications"][0]["pence"], 1849)

    def test_what_records_reads_one_artist_only(self):
        results = [r for r in self.search("david bowie")["results"] if r["source"] == "whatrecords"]
        self.assertEqual(len(results), 4)  # the CD is left out
        pages = [u for u in self.http.urls if "whatrecords" in u and "filter=" not in u]
        self.assertEqual([u.rsplit("/", 1)[1] for u in pages], ["139.htm", "918.htm"])
        answer = self.search("hunky dory")
        self.assertIn("by artist", next(s for s in answer["sources"] if s["id"] == "whatrecords")["message"])

    def test_what_records_update(self):
        page = (FIXTURES / "whatrecords_item.html").read_text()
        fetcher = self.app.fetchers["whatrecords"]
        listing = {"productId": "114345", "ref": "/items/x/114345.htm"}
        self.assertEqual(next(fetcher.refresh([listing]))[1]["pricePence"], 2499)
        self.assertRaises(SourceError, next, fetcher.refresh([dict(listing, productId="1")]))  # wrong page
        self.http.gone = True
        self.assertIsNone(next(fetcher.refresh([listing]))[1])

    def test_larger_cover_replaces_a_small_one_only_on_an_exact_match(self):
        def jpeg(width):
            return b"\xff\xd8\xff\xc0\x00\x11\x08" + (9).to_bytes(2, "big") + width.to_bytes(2, "big") + b"\x00" * 8
        self.assertEqual(image_width(jpeg(315)), 315)
        record_id = self.follow_wiley()
        record = self.app.db.record(record_id)
        old = self.dir / "covers" / record["cover"]
        old.write_bytes(jpeg(315))
        group = lambda title, artist: {"id": "x", "title": title, "primary-type": "Album", "artist-credit": [{"name": artist}]}
        http = unittest.mock.Mock()
        http.get.return_value = (jpeg(1200), {"Content-Type": "image/jpeg"})
        self.app.covers = CoverFinder(http)

        http.get_json.side_effect = SourceError("busy")
        self.app.improve_covers()
        self.assertFalse(record.get("coverChecked"))  # tried again next time
        http.get_json.side_effect = None
        http.get_json.return_value = {"release-groups": [group("Paper Boy", "Someone Else"), group("Paper Boy 2", "Wiley")]}
        self.app.improve_covers()
        self.assertTrue(record["coverChecked"] and old.exists())
        http.get_json.return_value = {"release-groups": [group("Paper Boy", "Wiley")]}
        self.app.set_artist(record_id, "WILEY")
        self.app.improve_covers()
        self.assertFalse(old.exists())
        self.assertEqual(image_width((self.dir / "covers" / record["cover"]).read_bytes()), 1200)

    def test_artist_suggestion_needs_the_shop_to_mention_one(self):
        group = lambda artist: {"id": "x", "title": "Shout at the Devil", "primary-type": "Album", "artist-credit": [{"name": artist}]}
        http = unittest.mock.Mock()
        http.get_json.return_value = {"release-groups": [group("Mötley Crüe"), group("Some Tribute")]}
        finder = CoverFinder(http)
        self.assertEqual(finder.suggest_artist("Shout At The Devil", "glam motley crue devil"), "Mötley Crüe")
        self.assertIsNone(finder.suggest_artist("Shout At The Devil", "glam devil"))
        self.assertIsNone(finder.suggest_artist("Shout At The Devil", "motley crue some tribute"))

    def test_link_manual_price_and_unfollow(self):
        record_id = self.follow_wiley()
        other = self.search("void of time")["results"][0]
        self.app.follow(other["source"], other["productId"], record_id)
        self.assertRaises(ValueError, self.app.follow, other["source"], other["productId"])
        self.app.set_manual_price(record_id, "hmv", "9.99")
        self.app.set_manual_price(record_id, "hmv", "8.99")
        self.assertRaises(ValueError, self.app.set_manual_price, record_id, "flashback", "1")
        self.assertRaises(ValueError, self.app.set_manual_price, record_id, "hmv", "1", "javascript:alert(1)")
        record = self.app.state()["records"][0]
        self.assertEqual([len(x["prices"]) for x in record["listings"]], [1, 1, 2])
        self.assertEqual(record["best"]["deliveredPence"], 899 + 299)
        self.app.remove_listing(record_id, "raven", other["productId"])
        self.app.unfollow(record_id)
        self.assertEqual(self.app.state()["records"], [])
        self.assertEqual(list((self.dir / "covers").iterdir()), [])

    def test_server(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.app))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        def status(path, body=None, **headers):
            request = urllib.request.Request("http://127.0.0.1:{}{}".format(server.server_port, path), body, {k.replace("_", "-"): v for k, v in headers.items()})
            try:
                with urllib.request.urlopen(request) as reply:
                    return reply.status
            except urllib.error.HTTPError as error:
                with error:
                    return error.code

        for path, expected in {"/": 200, "/js/main.js": 200, "/api/state": 200, "/data/settings.json": 404, "/js/..%2f..%2fVERSION": 404, "/covers/x.jpg": 404}.items():
            self.assertEqual(status(path), expected, path)
        self.assertEqual(status("/api/state", Origin="https://evil.test"), 403)
        self.assertEqual(status("/api/state", Host="evil.test"), 403)
        self.assertEqual(status("/api/search?q=abba", Sec_Fetch_Site="cross-site"), 403)
        self.assertEqual(status("/api/read", b'{"id":"all"}', Content_Type="application/json"), 200)
        self.assertEqual(status("/api/read", b"{}", Content_Type="text/plain"), 415)
        self.assertEqual(status("/api/threshold", b'{"recordId":"no","price":"1"}', Content_Type="application/json"), 400)


if __name__ == "__main__":
    unittest.main()
