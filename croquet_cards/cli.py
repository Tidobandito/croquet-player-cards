from __future__ import annotations

"""Command-line interface: ``croquet-cards``.

Two ways to make cards:

    # one card
    croquet-cards one --name "Jordan Avery" --grade 1850 --photo jordan.jpg

    # a whole field from a roster spreadsheet
    croquet-cards roster players.csv --photos-dir photos/ --out cards/

Club look comes from flags (--club/--primary/--secondary/--logo) or a small
YAML file (--config). With no style given, it uses the Birmingham defaults.
"""

import argparse
import logging
import sys
from pathlib import Path

from . import __version__
from .cards import render_card, render_stats_card, save_card, DEFAULT_PRIMARY, DEFAULT_SECONDARY
from .generate import make_card, make_cards_from_roster
from .roster import Player
from .style import ClubStyle


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="croquet-cards",
        description="Make baseball-card style player cards for croquet tournaments.",
    )
    parser.add_argument("--version", action="version", version=f"croquet-cards {__version__}")
    parser.add_argument("-v", "--verbose", action="store_true", help="Show progress logs.")

    sub = parser.add_subparsers(dest="command", required=True)

    # Style options shared by every subcommand.
    style = argparse.ArgumentParser(add_help=False)
    # Let -v work either before or after the subcommand. SUPPRESS keeps an
    # absent flag here from overriding the value parsed on the main parser.
    style.add_argument("-v", "--verbose", action="store_true",
                       default=argparse.SUPPRESS, help="Show progress logs.")
    g = style.add_argument_group("club style")
    g.add_argument("--config", metavar="FILE", help="YAML style file (club name + colors).")
    g.add_argument("--club", help="Club name shown on the banner.")
    g.add_argument("--primary", help=f"Banner color, hex. Default {DEFAULT_PRIMARY}.")
    g.add_argument("--secondary", help=f"Footer/frame color, hex. Default {DEFAULT_SECONDARY}.")
    g.add_argument("--logo", metavar="FILE", help="Logo PNG for the corner badge.")
    g.add_argument("--no-badge", action="store_true", help="Hide the corner badge entirely.")
    g.add_argument("--style", choices=["simple", "stats"], default="simple",
                   help="Card layout. 'stats' adds a WCF data panel.")
    g.add_argument("--enrich", action="store_true",
                   help="Look up live WCF grades/stats by name (needs internet).")
    g.add_argument("--out", metavar="DIR", default="cards",
                   help="Output folder. Default: ./cards")

    p_one = sub.add_parser("one", parents=[style], help="Make a single card.")
    p_one.add_argument("--name", required=True, help="Player's full name.")
    p_one.add_argument("--grade", default="", help="Number on the card (WCF grade, USCA index...).")
    p_one.add_argument("--photo", help="Path to the player's photo.")
    p_one.add_argument("--club-override", help="Use this club name for just this card.")

    p_roster = sub.add_parser("roster", parents=[style], help="Make cards from a roster CSV.")
    p_roster.add_argument("csv", help="Roster CSV (needs at least a 'name' column).")
    p_roster.add_argument("--photos-dir", metavar="DIR",
                          help="Folder of portraits, auto-matched by name.")

    return parser


def _style_from_args(args) -> ClubStyle:
    """Build a ClubStyle from --config, then let individual flags override it."""
    style = ClubStyle.from_yaml(args.config) if args.config else ClubStyle()
    if args.club:
        style.club = args.club
    if args.primary:
        style.primary = args.primary
    if args.secondary:
        style.secondary = args.secondary
    if args.logo:
        style.logo = args.logo
    if args.no_badge:
        style.show_badge = False
    return style


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if getattr(args, "verbose", False) else logging.WARNING,
        format="%(message)s",
    )

    try:
        style = _style_from_args(args)
    except Exception as e:  # noqa: BLE001 — surface config errors cleanly
        print(f"Error reading style: {e}", file=sys.stderr)
        return 2

    stats_style = args.style == "stats"

    if args.command == "one":
        player = Player(
            name=args.name,
            grade=args.grade,
            club=args.club_override or None,
            photo=args.photo,
        )
        try:
            path = make_card(player, style, args.out,
                             stats_style=stats_style, enrich=args.enrich)
        except Exception as e:  # noqa: BLE001
            print(f"Error: {e}", file=sys.stderr)
            return 1
        print(f"Saved: {path}")
        return 0

    if args.command == "roster":
        if not Path(args.csv).exists():
            print(f"Roster not found: {args.csv}", file=sys.stderr)
            return 2
        try:
            paths = make_cards_from_roster(
                args.csv, args.out,
                style=style, photos_dir=args.photos_dir,
                stats_style=stats_style, enrich=args.enrich,
            )
        except Exception as e:  # noqa: BLE001
            print(f"Error: {e}", file=sys.stderr)
            return 1
        print(f"Saved {len(paths)} cards to {args.out}/")
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
