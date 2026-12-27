# Sources: terms, robots.txt and delivery

Check these again before enabling a connector, and at least every six months.

## Summary

| Shop | Automated access | Route in the app | Checked |
|---|---|---|---|
| Flashback | No prohibition found | Connector, on | 26 Dec 2026 |
| Rarewaves | **Prohibited by its terms** | Manual prices only | 26 Dec 2026 |
| HMV | **Prohibited by its terms** (from the project brief) | Manual prices only | Not re-checked |
| Raven Records | No prohibition found | Connector, on | 26 Dec 2026 |
| What Records | No prohibition found, except its search page | Connector, on | 27 Dec 2026 |
| Rough Trade | **Refused with a 403** | Manual prices only | 27 Dec 2026 |
| MusicBrainz, Cover Art Archive | API free for non-commercial use | Covers and artist names, on | 27 Dec 2026 |
| Discogs | Terms not read (page refused with a 403) | None | 27 Dec 2026 |

## Rarewaves

- **Terms** (https://www.rarewaves.com/policies/terms-of-service): the prohibited uses include "to spam, phish, pharm, pretext, spider, crawl, or scrape". Another clause bans reproducing or exploiting any part of the service without written permission.
- **robots.txt**: allows product and collection pages. This conflicts with the terms, and we follow the stricter one.
- **agents.md**: invites shopping assistants to use Shopify's own agent interface (UCP). This might be a permitted route, but the terms don't mention it. Ask Rarewaves first.
- **Decision:** no connector. Written permission from Rarewaves would change this.
- **Delivery:** free over £10 (from the project brief). The rate below that is unknown.

## Flashback

- **Terms** (https://flashback.co.uk/policies/terms-of-service): the page exists but has no text. No other policy page we read mentions automated access.
- **robots.txt**: allows product and collection pages. It blocks cart, checkout, account, sorted and multi-filter URLs. We use none of those.
- **agents.md**: says AI agents should identify themselves and prefer Shopify's agent interface. Our importer is a plain script with an honest User-Agent and reads only public collection feeds.
- **Rate limit:** requests about 1.5 seconds apart got a 429 on 26 Dec 2026, so the app waits 5 seconds. Checking single product files one after another also stalled on 27 Dec.
- **Route used:** the public search-suggestion feed, `/search/suggest.json`. It returns at most 10 results. A query such as `id:1 OR id:2` checks up to 10 followed records in one request.
- **Barcodes:** the one product checked at `/products/{handle}.js` had an empty barcode. Some catalogue numbers are barcodes.
- **Delivery:** free on UK orders over £100. Orders above £20 go Royal Mail First Class Signed For, and orders over 2 kg go by courier. The price of either is not published.
- **Condition:** new records are unplayed but may not be sealed.
- **Stock:** shared with the physical shops, so listings can be out of date.

## Raven Records

- **Terms** (https://ravenrecordshop.com/terms-of-service/): no mention of scraping or crawling. They ban automated *purchasing*, which the app doesn't do, and reusing content without permission. The app doesn't keep the shop's descriptions, only a list of words for searching.
- **robots.txt**: allows product pages. It blocks add-to-cart links and `/wp-admin/`, which we don't use.
- **Route used:** the public WooCommerce Store API, `/wp-json/wc/store/v1/products`. The vinyl category (id 25) had 713 products on 27 Dec 2026.
- **Search:** the shop's own search ignores artist names. The app downloads the product list once a day (about 8 requests) and searches it locally.
- **Prices:** a product's own price is its cheapest version, often the CD. The app always reads the price of each vinyl version.
- **Missing facts:** no artist, label, catalogue number or barcode.
- **Delivery:** no rate found in the terms or returns pages.

## What Records

- **Terms** (https://www.whatrecords.co.uk/terms.htm): no mention of scraping or automated access.
- **robots.txt**: blocks `/search-results.htm`, `/admin/` and `/testtoken.htm` for everyone, and asks price bots to wait 2 seconds between requests. The app waits 2 seconds and never uses the search page, which also has a bot check.
- **Route used:** the A to Z artist list (27 pages, renewed weekly), then the pages of the one or two artists searched for (15 pages each at most, kept for an hour). Updates read each followed record's own page.
- **Why not the whole shop:** its vinyl list has over 20,000 items on 1,144 pages.
- **Limits:** a search needs the artist's name. The sitemap lists every artist too, but takes 40 seconds or more to load.
- **Missing facts:** no catalogue number, barcode or country. Album and pressing share one line of text, so the app splits them by wording.
- **Delivery:** capped at £8 per order (from the project brief). The rate for one record is unknown.

## Rough Trade

- The home page answered an honest script with a 403 on 27 Dec 2026, so we stopped there. Its terms were not read.
- **Decision:** no connector. Written permission or a feed would change this.

## MusicBrainz and the Cover Art Archive

- **Terms** (https://musicbrainz.org/doc/MusicBrainz_API): "Non-commercial use of this web service is free." At most one request per second. The app waits 2 seconds.
- **User-Agent:** they ask for an app name and a contact address. The app sends only its name, to keep the owner's details private. If they start refusing it, a contact is the first thing to add.
- **robots.txt** blocks `/ws` for web crawlers. The app isn't a crawler: it makes single lookups through the documented API.
- **Often busy:** many requests get a 503, so the app tries up to 7 times, then again the next time it starts or updates.
- **Matching:** the album and artist must both match exactly. An artist is only suggested when the shop's own text names them, and the user confirms it.
- **Images** belong to their copyright owners. The app keeps one copy on the user's own computer.

**Ruled out for covers:** Deezer bans local copies. Apple allows artwork only to promote its store.
