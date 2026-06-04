from __future__ import annotations

"""croquet-player-cards — baseball-card style cards for croquet tournaments.

Quick start (Python):

    from croquet_cards import render_card, save_card

    card = render_card("Jordan Avery", "2125", club="Birmingham Croquet Club")
    save_card(card, "john.png")

Batch from a roster CSV:

    from croquet_cards import make_cards_from_roster, ClubStyle

    make_cards_from_roster(
        "roster.csv", "out/",
        style=ClubStyle(club="Birmingham Croquet Club"),
        photos_dir="photos/",
    )

Or use the command line: ``croquet-cards --help``.
"""

from .cards import (
    render_card,
    render_stats_card,
    save_card,
    CARD_W,
    CARD_H,
    DEFAULT_PRIMARY,
    DEFAULT_SECONDARY,
)
from .roster import Player, read_roster, find_photo
from .style import ClubStyle
from .generate import make_card, make_cards_from_roster

__version__ = "1.0.0"

__all__ = [
    "render_card",
    "render_stats_card",
    "save_card",
    "Player",
    "read_roster",
    "find_photo",
    "ClubStyle",
    "make_card",
    "make_cards_from_roster",
    "CARD_W",
    "CARD_H",
    "DEFAULT_PRIMARY",
    "DEFAULT_SECONDARY",
    "__version__",
]
