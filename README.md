# Croquet Player Cards

Baseball-card style player cards for croquet tournaments. Type in a name and a
grade (and optionally a photo), get a clean printable PNG. Built for tournament
directors who want a polished player card without fighting a design tool.

It's **pure [Pillow](https://python-pillow.org/)** — no website to log into, no
account, no cloud service, nothing to pay for. It runs on your own computer and
the cards never leave it.

| Simple card | Stats card | Re-branded for another club |
|---|---|---|
| ![simple](examples/card_simple_example.png) | ![stats](examples/card_stats_example.png) | ![rebrand](examples/card_rebrand_example.png) |

---

## What you need

- **Python 3.9 or newer** (`python3 --version` to check)
- That's it. Installing the package pulls in Pillow automatically.

## Install

```bash
# from the project folder
python3 -m pip install -e .
```

That gives you a `croquet-cards` command. (If you'd rather not install, you can
run everything as `python3 -m croquet_cards ...` from this folder instead.)

---

## Make one card

```bash
croquet-cards one --name "Jordan Avery" --grade 1850 --photo jordan.jpg
```

The card lands in a `cards/` folder. Leave off `--photo` and it draws a tidy
"NO PHOTO" placeholder.

## Make a whole field at once

Put your players in a spreadsheet, save it as CSV, and point the tool at it:

```bash
croquet-cards roster players.csv --photos-dir photos/ --out cards/
```

That reads every row and writes one card per player into `cards/`.

### The roster file

A plain CSV. Only a **name** column is required. See
[`roster.example.csv`](roster.example.csv).

```csv
name,grade,club,photo
Jordan Avery,1850,Birmingham Croquet Club,jordan.jpg
Sam Whitfield,1720,Birmingham Croquet Club,
Riley Carter,1640,Birmingham Croquet Club,riley.jpg
```

- **name** — the player's full name (required).
- **grade** — the number printed under the name. WCF grade, USCA index, seed —
  whatever you want to show. Optional.
- **club** — overrides the banner club name for that one player (handy for a
  multi-club field). Optional.
- **photo** — a filename or path. If blank, the tool looks in your
  `--photos-dir` for a photo named after the player (e.g. `Jordan_Avery.jpg`).
  Optional.

Column names are forgiving — `player`, `rating`, `wcf_grade`, `image`, etc. all
work. Excel's invisible "BOM" character and quoted names like `"Smith, John"`
are handled.

### Photos

Drop portraits in a folder and pass `--photos-dir photos/`. For a player named
"Jordan Avery" the tool will find `Jordan_Avery.jpg`, `Jordan_Avery.png`, or
`Jordan Avery.jpg` automatically. Photos are cropped to fit — portrait
orientation looks best.

---

## Make it your club's card

By default the cards use Birmingham Croquet Club's colors. Change them with
flags:

```bash
croquet-cards roster players.csv \
  --club "Mountain Brook Croquet Club" \
  --primary "#1A7A3A" \
  --secondary "#0B2E18"
```

- `--primary` is the banner color, `--secondary` is the footer and photo frame.
  Both take hex colors (the `#1A7A3A` style — your web designer will know them,
  or grab them from a color picker).
- `--logo logo.png` puts your club's logo in the corner badge instead of the
  default "+". `--no-badge` hides the badge entirely.

Rather not type the colors every time? Put them in a small file. Copy
[`config.example.yaml`](config.example.yaml) to `config.yaml`, edit it, and pass
`--config config.yaml`. (That needs PyYAML: `pip install pyyaml`.)

---

## Live stats cards (optional)

There are two card styles:

- **simple** (default) — name, grade, photo. 100% offline.
- **stats** — adds a panel with the player's World Croquet Federation record:
  peak grade, career W–L, and a year-by-year table.

```bash
croquet-cards roster players.csv --style stats --enrich
```

`--enrich` looks each player up live on the public
[WCF GC rankings site](http://rank.worldcroquet.org/gcrankdg/) by name, fills in
their grade and stats, and **caches the result for 24 hours** so repeat runs are
fast and polite to that volunteer-run site. This is the only feature that uses
the internet; everything else is offline. If a player isn't found, the card just
falls back to the simple layout with whatever grade you supplied.

---

## Use it from your own Python

The rendering engine has no idea where data comes from, so it's easy to wire
into your own tournament software:

```python
from croquet_cards import render_card, save_card, make_cards_from_roster, ClubStyle

# one card
save_card(render_card("Jordan Avery", "1850", club="Birmingham Croquet Club"), "jordan.png")

# a whole roster
make_cards_from_roster(
    "players.csv", "cards/",
    style=ClubStyle(club="Birmingham Croquet Club", primary="#E85D3A", secondary="#2A3550"),
    photos_dir="photos/",
)
```

Key functions: `render_card`, `render_stats_card`, `save_card`,
`make_cards_from_roster`, `read_roster`, and `ClubStyle`. See
[`croquet_cards/__init__.py`](croquet_cards/__init__.py) for the full list.

---

## Command reference

```
croquet-cards one     --name NAME [--grade N] [--photo FILE] [style options]
croquet-cards roster  CSV [--photos-dir DIR] [style options]

Style options (either command):
  --config FILE        YAML style file (club name + colors)
  --club NAME          club name on the banner
  --primary HEX        banner color           (default #E85D3A)
  --secondary HEX      footer/frame color      (default #2A3550)
  --logo FILE          logo PNG for the badge
  --no-badge           hide the corner badge
  --style {simple,stats}
  --enrich             look up live WCF stats by name
  --out DIR            output folder           (default ./cards)
  -v, --verbose        show progress
```

Card size is a standard 2.5″ × 3.5″ trading card at 300 DPI (750 × 1050 px),
ready to print.

---

## Running the tests

```bash
python3 -m pip install -e ".[dev]"
python3 -m pytest
```

31 tests cover rendering, roster parsing, and the WCF parser. None of them touch
the network.

---

## How it's put together

```
croquet_cards/
  cards.py      the drawing engine (pure Pillow) — render_card, render_stats_card
  roster.py     read a CSV into players, match photos by name
  style.py      ClubStyle: club name + colors + logo
  wcf.py        optional live WCF grade lookup (standard library only)
  generate.py   tie it together: roster -> saved PNGs
  cli.py        the croquet-cards command
```

The drawing engine in `cards.py` is deliberately separate from everything else —
it just takes a name, a number, some colors, and an optional photo. Swap out the
roster reader for a database, a web form, or your own tournament system without
touching the rendering.

## License

MIT — free to use, change, and share. See [LICENSE](LICENSE).

Originally built for the Birmingham Croquet Club; shared for any club that wants it.
