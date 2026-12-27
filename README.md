# Vinyl Deals

Search UK record shops for new vinyl, keep the records you want on a shelf, and see when the price drops.

It runs on your own Mac. Your records stay on your computer, and there is no account to create.

## Install it (once)

1. On this page, click the green **Code** button, then **Download ZIP**.
2. Open the ZIP in your Downloads folder. You get a folder with the app inside.
3. Move that folder somewhere you'll keep it, such as **Documents**.
4. Open the folder and double-click **Start Vinyl Deals**.

**Your Mac will block it the first time**, because it didn't come from the App Store. This is expected:

1. Close the warning. Don't move the file to the Bin.
2. Open **System Settings**, then **Privacy & Security**.
3. Scroll down to the message about "Start Vinyl Deals" and click **Open Anyway**.
4. Confirm. You only do this once.

The first start needs the internet and can take a minute or two. After that it's quick.

## Open and close it

- **Open:** double-click **Start Vinyl Deals**. A window with text (in Portuguese) appears, then the app opens in your browser.
- **Keep the text window open** while you use the app.
- **Close:** close the text window. If your Mac asks, choose **Terminate**.

## Use it

1. **Set your postcode.** Click the cog at the top right. If you know what a shop charges for delivery, add that too.
2. **Search** for an artist or album, then click **Follow** on the one you want.
3. **My shelf** shows everything you follow. Each cover has a price tag, which turns green when the price is below your limit. Click a cover for its details, shop links and price history.
4. **Set a limit.** On a record, fill in **Alert me below** with the most you'd pay.
5. Click the cog, then **Update now**, whenever you want fresh prices. Once a day is plenty.
6. A **red dot** on a cover means the price fell below your limit. Click the bell at the top right to see it and mark it as read.

**Is the same record in two shops?** Open it from your shelf, click **Find at other shops**, and choose **Same pressing** next to the match. Check the colour and number of discs first.

**HMV, Rarewaves and Rough Trade** don't allow apps to check their prices. The search page links to them, and you can type in a price you find under **Add a price by hand**.

## Good to know

- **"Delivery unknown"** means the shop doesn't publish its rate. The price shown doesn't include delivery.
- **Only new vinyl is shown.** Used records and CDs are left out.
- **Raven Records doesn't name the artist.** The app suggests one when it can. Check it on the record's page and click **Save**, or type it in yourself.
- **What Records can only be searched by artist**, so include the artist's name.
- **The first search takes longer**, up to about two minutes, because the app fetches the shops' lists.
- **Covers can get sharper later.** The app looks for a larger one in the background and may need a few tries.
- Always check the price on the shop's own page before you buy.

## Get a new version

When there's a new version, a white **Get version** button appears at the top of the app. Click it and wait a few seconds. The app restarts by itself, and your records stay where they are.

To check by hand, click the cog, then **Check for a new version**.

Everything you've saved is in the folder called **data**. Before each update, the app keeps a copy of it.

## If something goes wrong

| What you see | What to do |
|---|---|
| "The app is not running" | Double-click **Start Vinyl Deals** again |
| "The shop is busy" | Wait a few minutes, then try again |
| "A instalação não funcionou" | Check your internet connection, then start it again |
| "This version was kept" during an update | Nothing was lost. Tell the person who sent you the app |
| The browser didn't open | Go to http://localhost:4173 |

---

## For developers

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

    git tag v1.2.0
    git push origin main --tags

The app looks for tags in the repo named in `config/config.json` (`repository`).

**Add a shop:** read its terms and `robots.txt`, and note the result in `docs/sources.md`. Then add `config/sources/<shop>.json` and a parser, and list the shop in `config/config.json`.

### To do

- [x] Work on the look and feel
- [ ] Animations

**New sources.** Check each one's terms and `robots.txt` before building it.

Shops, for prices:

- [x] What Records
- [ ] Rough Trade: prices are typed in by hand because its site refuses automated access. Ask for permission
- [ ] Rarewaves: prices are typed in by hand because its terms ban scraping. Ask for permission
- [ ] HMV: prices are typed in by hand because its terms ban scraping. Ask for permission or a product feed

Record details and larger covers, not prices:

- [x] MusicBrainz and the Cover Art Archive
- [ ] Discogs: its API terms page couldn't be opened by a script. Read it by hand first. Don't use its marketplace prices

Ruled out for covers: Deezer (bans local copies) and Apple/iTunes (artwork only for promoting its store).
