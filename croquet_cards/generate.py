from __future__ import annotations

"""High-level helpers: turn players into saved PNG cards.

This is the layer the CLI uses, and the easiest entry point for your own
scripts. It glues together :mod:`roster`, :mod:`style`, :mod:`cards`, and the
optional :mod:`wcf` lookup.
"""

import logging
from pathlib import Path
from typing import List, Optional, Union

from . import cards as _cards
from .roster import Player, read_roster
from .style import ClubStyle

logger = logging.getLogger(__name__)

PathLike = Union[str, Path]


def make_card(
    player: Player,
    style: ClubStyle,
    out_dir: PathLike,
    *,
    stats_style: bool = False,
    enrich: bool = False,
) -> Path:
    """Render and save one player's card. Returns the saved path.

    Args:
        player:      Who the card is for.
        style:       Club look (name, colors, logo).
        out_dir:     Folder to write the PNG into.
        stats_style: Use the stats card layout (needs WCF data).
        enrich:      Look up live WCF stats for this player. Implies a stats
                     card if data is found.
    """
    club = player.club or style.club
    grade = player.grade
    stats = None

    if enrich or stats_style:
        from . import wcf  # imported lazily — keeps the network code optional
        record = wcf.fetch(player.name)
        if record:
            stats = record
            wcf_grade = wcf.display_grade(record)
            if wcf_grade:
                grade = str(wcf_grade)

    if stats:
        image = _cards.render_stats_card(
            player.name, grade, stats,
            club=club, primary=style.primary, secondary=style.secondary,
            photo=player.photo, logo=style.logo, show_badge=style.show_badge,
        )
    else:
        if stats_style and not stats:
            logger.warning("No WCF stats for %s — using the simple card.", player.name)
        image = _cards.render_card(
            player.name, grade,
            club=club, primary=style.primary, secondary=style.secondary,
            photo=player.photo, logo=style.logo, show_badge=style.show_badge,
        )

    safe = player.name.replace(" ", "_").replace("/", "-")
    return _cards.save_card(image, Path(out_dir) / f"card_{safe}.png")


def make_cards_from_roster(
    csv_path: PathLike,
    out_dir: PathLike,
    *,
    style: Optional[ClubStyle] = None,
    photos_dir: Optional[PathLike] = None,
    stats_style: bool = False,
    enrich: bool = False,
) -> List[Path]:
    """Read a roster CSV and write a card for every player. Returns the paths.

    One bad row never sinks the batch — failures are logged and skipped.
    """
    style = style or ClubStyle()
    players = read_roster(csv_path, photos_dir=photos_dir)
    out_dir = Path(out_dir)
    paths: List[Path] = []
    for player in players:
        try:
            paths.append(
                make_card(player, style, out_dir,
                          stats_style=stats_style, enrich=enrich)
            )
        except Exception as e:  # noqa: BLE001
            logger.error("Failed to make a card for %s: %s", player.name, e)
    return paths
