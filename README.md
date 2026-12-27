# Vinyl Deals

**A gift for a friend who loves vinyl.**

Finding a record is the fun part. Checking shop after shop to see who has it cheapest isn't. Vinyl Deals does that part: it searches UK record shops for new vinyl, keeps the records you want on a shelf of covers, and tells you when the price drops below what you'd like to pay.

It runs on your own Mac. There's no account to create, and your records stay on your computer. It's a small personal project: nothing is sold here, and no shop is involved.

## Use

### Install

1. On this page, click the green **Code** button, then **Download ZIP**.
2. Open the ZIP in your Downloads folder. You get a folder with the app inside.
3. Move that folder somewhere you'll keep it, such as **Documents**.
4. Open the folder and double-click **Start Vinyl Deals**.
5. **Your Mac will block it the first time**, because it didn't come from the App Store. This is expected:
    1. Close the warning. Don't move the file to the Bin.
    2. Open **System Settings**, then **Privacy & Security**.
    3. Scroll down to the message about "Start Vinyl Deals" and click **Open Anyway**.
    4. Confirm. You only do this once.

The first start needs the internet and can take a minute or two. After that it's quick.

### Open and close

- **Open:** double-click **Start Vinyl Deals**. A window with text (in Portuguese) appears, then the app opens in your browser.
- **Keep the text window open** while you use the app.
- **Close:** close the text window. If your Mac asks, choose **Terminate**.

### Follow your records

1. **Set your postcode.** Click the cog at the top right. If you know what a shop charges for delivery, add that too.
2. **Search** for an artist or album, then click **Follow** on the one you want.
3. **My shelf** shows everything you follow. Each cover has a price tag, which turns green when the price is below your limit. Click a cover for its details, shop links and price history.
4. **Set a limit.** On a record, fill in **Alert me below** with the most you'd pay.
5. Click the cog, then **Update now**, whenever you want fresh prices. Once a day is plenty.
6. A **red dot** on a cover means the price fell below your limit. Click the bell at the top right to see it and mark it as read.

### The same record in two shops

Open it from your shelf, click **Find at other shops**, and choose **Same pressing** next to the match. Check the colour and number of discs first.

### Shops you check by hand

**HMV, Rarewaves and Rough Trade** don't allow apps to check their prices. The search page links to them, and you can type in a price you find under **Add a price by hand**.

## Good to know

- **"Delivery unknown"** means the shop doesn't publish its rate. The price shown doesn't include delivery.
- **Only new vinyl is shown.** Used records and CDs are left out.
- **Raven Records doesn't name the artist.** The app suggests one when it can. Check it on the record's page and click **Save**, or type it in yourself.
- **What Records can only be searched by artist**, so include the artist's name.
- **The first search takes longer**, up to about two minutes, because the app fetches the shops' lists.
- **Covers can get sharper later.** The app looks for a larger one in the background and may need a few tries.
- Always check the price on the shop's own page before you buy.
<details>
<summary><b>Shops and sources</b></summary>

**Checked by the app**

| Shop | What it collects |
|---|---|
| [Flashback](https://flashback.co.uk) | Price, stock, cover, artist, title, label, catalogue number, pressing, country and year |
| [Raven Records](https://ravenrecordshop.com) | Price, stock, cover, title and pressing. It doesn't name the artist or label |
| [What Records](https://www.whatrecords.co.uk) | Price, stock, cover, artist, title, label, pressing and release date |

"Pressing" means the format, number of discs, colour and edition, when the shop gives them.

**Checked by you**

| Shop | What the app keeps |
|---|---|
| [HMV](https://hmv.com), [Rarewaves](https://www.rarewaves.com), [Rough Trade](https://www.roughtrade.com) | Only the price and link you type in. The app never reads these sites |

**Extra details**

| Source | What it collects |
|---|---|
| [MusicBrainz](https://musicbrainz.org) | The artist's name, when a shop doesn't give it |
| [Cover Art Archive](https://coverartarchive.org) | A larger cover, when the shop's is small |

The app reads slowly, one page at a time from each site. Your postcode is never sent to any of them.

</details>

## Troubleshooting

| What you see | What to do |
|---|---|
| "The app is not running" | Double-click **Start Vinyl Deals** again |
| "The shop is busy" | Wait a few minutes, then try again |
| "A instalação não funcionou" | Check your internet connection, then start it again |
| "This version was kept" during an update | Nothing was lost. Tell the person who sent you the app |
| The browser didn't open | Go to http://localhost:4173 |


<details>
<summary><b>For developers</b></summary>

Python 3.9 or later, standard library only. For personal, non-commercial use.

    python3 -m app.server --open        run
    python3 -m unittest discover tests  test

| Path | What it holds |
|---|---|
| `config/config.json` | Main settings: the list of sources, formats, timings, delivery zones |
| `config/sources/` | One file per shop, naming the fetcher and parser it uses |
| `app/orchestrator.py` | Runs search, follow, updates and alerts |
| `app/updater.py` | Installs new versions from GitHub |
| `app/covers.py` | Finds larger covers and suggests artists |
| `app/fetchers/` | Reusable ways to get data: Shopify, WooCommerce, artist pages, manual |
| `app/parsers/` | One per shop: turns its wording into a record |
| `web/` | The pages |
| `data/` | Personal data. Never committed. `settings.json` here overrides the config |

**Publish a new version:** change `VERSION` and `CHANGELOG.md`, commit, then tag and push it. The tag must match `VERSION`, with a `v` in front:

    git tag v1.4.0
    git push origin main --tags

The app looks for tags in the repo named in `config/config.json` (`repository`).

**Add a shop:** read its terms and `robots.txt`, and note the result in `docs/sources.md`. Then add `config/sources/<shop>.json` and a parser, and list the shop in `config/config.json`.

</details>
