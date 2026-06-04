from __future__ import annotations

"""Roster input — read players from a CSV, and match photos by name.

The CSV is meant to be filled in by a tournament director in any spreadsheet
program. Column names are forgiving (case-insensitive, common aliases), and
only ``name`` is required.

Recognized columns (first match wins):
    name   : name, player, player_name, full_name
    grade  : grade, index, number, wcf_grade, usca_index, rating
    club   : club, club_name, team
    photo  : photo, photo_path, image, picture
"""

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Union

PathLike = Union[str, Path]

_ALIASES = {
    "name": ["name", "player", "player_name", "full_name"],
    "grade": ["grade", "index", "number", "wcf_grade", "usca_index", "rating", "seed"],
    "club": ["club", "club_name", "team"],
    "photo": ["photo", "photo_path", "image", "picture"],
}

_PHOTO_EXTS = ("jpg", "jpeg", "png", "JPG", "JPEG", "PNG")


@dataclass
class Player:
    """One row of a roster: who the card is for."""

    name: str
    grade: str = ""
    club: Optional[str] = None
    photo: Optional[str] = None


def read_roster(csv_path: PathLike, photos_dir: Optional[PathLike] = None) -> List[Player]:
    """Read a roster CSV into a list of :class:`Player`.

    Args:
        csv_path:   Path to the CSV file.
        photos_dir: Optional folder of portraits. When a row has no photo, we
                    look here for ``First_Last.jpg`` (and .jpeg/.png).

    Raises:
        ValueError: if the file has no recognizable ``name`` column.
    """
    path = Path(csv_path)
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise ValueError(f"Roster file is empty: {path}")
        colmap = _map_columns(reader.fieldnames)
        if "name" not in colmap:
            raise ValueError(
                f"Couldn't find a name column in {path}. "
                f"Found columns: {', '.join(reader.fieldnames)}. "
                f"Add a column called 'name'."
            )

        players: List[Player] = []
        for row in reader:
            name = (row.get(colmap["name"]) or "").strip()
            if not name:
                continue  # skip blank rows
            player = Player(
                name=name,
                grade=(row.get(colmap.get("grade", "")) or "").strip(),
                club=(row.get(colmap.get("club", "")) or "").strip() or None,
                photo=(row.get(colmap.get("photo", "")) or "").strip() or None,
            )
            _resolve_photo(player, path.parent, photos_dir)
            players.append(player)

    return players


def find_photo(name: str, photos_dir: PathLike) -> Optional[str]:
    """Find a portrait for ``name`` in ``photos_dir`` by trying common forms.

    Tries ``First_Last``, ``first_last``, and ``First Last`` with each of the
    common image extensions. Returns the path as a string, or None.
    """
    d = Path(photos_dir)
    if not d.is_dir():
        return None
    # Ordered, most-expected spelling first, so we return the real file's
    # casing even on a case-insensitive filesystem (macOS/Windows).
    candidates = [name.replace(" ", "_"), name, name.replace(" ", "_").lower()]
    stems = list(dict.fromkeys(candidates))  # de-dupe, keep order
    for stem in stems:
        for ext in _PHOTO_EXTS:
            candidate = d / f"{stem}.{ext}"
            if candidate.exists():
                return str(candidate)
    return None


def _map_columns(fieldnames: List[str]) -> dict:
    """Map our canonical keys to the actual header names in the file."""
    lowered = {fn.strip().lower(): fn for fn in fieldnames}
    colmap = {}
    for key, aliases in _ALIASES.items():
        for alias in aliases:
            if alias in lowered:
                colmap[key] = lowered[alias]
                break
    return colmap


def _resolve_photo(player: Player, roster_dir: Path, photos_dir: Optional[PathLike]) -> None:
    """Turn a row's photo value into a usable path, or auto-match by name."""
    if player.photo:
        p = Path(player.photo)
        if not p.is_absolute():
            # Resolve relative to photos_dir first, then to the CSV's folder.
            for base in filter(None, [photos_dir, roster_dir]):
                candidate = Path(base) / player.photo
                if candidate.exists():
                    player.photo = str(candidate)
                    return
        player.photo = str(p) if p.exists() else None
        if player.photo:
            return
    if photos_dir:
        player.photo = find_photo(player.name, photos_dir)
