from __future__ import annotations

"""Croquet player-card rendering engine.

Pure Pillow — no browser, no database, no external services. Outputs PNG.

This module is the heart of the tool and has ZERO knowledge of where the
player data comes from. Every drawing function takes plain values (a name,
a number, colors, an optional photo) and returns a Pillow ``Image``. Feed it
from a CSV, a web form, a spreadsheet, or hand-typed arguments — it does not
care.

Card design (a 2.5" x 3.5" baseball card at 300 DPI):
  - Top banner in the club's primary color, club name in white
  - A round badge in the top-right corner ("+" by default, or your own logo)
  - A rounded photo frame (draws a "NO PHOTO" placeholder when none is given)
  - A footer with the player's name (large) and their grade/index below
"""

import logging
import os
from pathlib import Path
from typing import Optional, Tuple, Union

from PIL import Image, ImageDraw, ImageFont, ImageOps

logger = logging.getLogger(__name__)

# --- Card geometry (2.5" x 3.5" at 300 DPI) ---
CARD_W = 750
CARD_H = 1050
BANNER_H = 130
FOOTER_H = 220
FRAME_MARGIN = 30

# Default Birmingham Croquet Club palette. Override per call or via a style file.
DEFAULT_PRIMARY = "#E85D3A"     # banner / accent
DEFAULT_SECONDARY = "#2A3550"   # footer / frame
DEFAULT_PAPER = "#EDEDE5"       # card background ("paper")

PathLike = Union[str, Path]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def render_card(
    name: str,
    grade: str = "",
    *,
    club: str = "Croquet Club",
    primary: str = DEFAULT_PRIMARY,
    secondary: str = DEFAULT_SECONDARY,
    photo: Optional[PathLike] = None,
    logo: Optional[PathLike] = None,
    show_badge: bool = True,
) -> Image.Image:
    """Render a simple player card and return the Pillow image.

    Args:
        name:   Player's full name (shown large in the footer).
        grade:  Number under the name — WCF grade, USCA index, seed, anything.
        club:   Club name shown on the banner.
        primary/secondary: Hex colors for banner and footer/frame.
        photo:  Path to a portrait. A placeholder is drawn if missing.
        logo:   Path to a logo PNG for the corner badge. Overrides the "+".
        show_badge: Draw the corner badge at all (ignored if ``logo`` given).

    Returns:
        A ``PIL.Image.Image`` you can ``.save(...)`` to PNG.
    """
    card = _new_card(club, primary, secondary, logo=logo, show_badge=show_badge)
    draw = ImageDraw.Draw(card, "RGBA")
    secondary_rgb = _hex_to_rgb(secondary)
    primary_rgb = _hex_to_rgb(primary)

    # Photo frame — fills the body between banner and footer.
    frame_top = BANNER_H + 30
    frame_bottom = CARD_H - FOOTER_H - 30
    _draw_photo_frame(card, draw, frame_top, frame_bottom, primary_rgb, secondary_rgb, photo)

    # Footer: name + grade.
    footer_top = CARD_H - FOOTER_H
    draw.rounded_rectangle(
        [15, footer_top, CARD_W - 15, CARD_H - 15],
        radius=15,
        fill=secondary_rgb,
    )
    _draw_fitted_text(
        draw, name.upper(), (CARD_W // 2, footer_top + 70),
        max_width=CARD_W - 80, sizes=(62, 56, 50, 44, 40),
        bold=True, fill=DEFAULT_PAPER, anchor="mm",
    )
    if grade:
        draw.text(
            (CARD_W // 2, footer_top + 150),
            str(grade),
            font=_load_font(40),
            fill=DEFAULT_PAPER,
            anchor="mm",
        )

    return card


def render_stats_card(
    name: str,
    grade: str,
    stats: dict,
    *,
    club: str = "Croquet Club",
    primary: str = DEFAULT_PRIMARY,
    secondary: str = DEFAULT_SECONDARY,
    photo: Optional[PathLike] = None,
    logo: Optional[PathLike] = None,
    show_badge: bool = True,
) -> Image.Image:
    """Render a stats-rich card with a WCF data panel below the photo.

    ``stats`` is a dict in the shape returned by :func:`croquet_cards.wcf.fetch`:
    it may carry ``max_dg_12m``, ``country``, ``total_games``, ``total_wins``,
    ``total_percent`` and a ``years`` list of {year, games, wins, dgrade}.
    Missing keys are rendered as an em dash, so a partial record is fine.
    """
    card = _new_card(club, primary, secondary, logo=logo, show_badge=show_badge)
    draw = ImageDraw.Draw(card, "RGBA")
    secondary_rgb = _hex_to_rgb(secondary)
    primary_rgb = _hex_to_rgb(primary)

    # Photo frame — shorter than the simple card to leave room for stats.
    frame_top = BANNER_H + 30
    frame_bottom = frame_top + 500
    _draw_photo_frame(card, draw, frame_top, frame_bottom, primary_rgb, secondary_rgb, photo)

    # Name block, just below the photo.
    name_y = frame_bottom + 40
    _draw_fitted_text(
        draw, name.upper(), (CARD_W // 2, name_y),
        max_width=CARD_W - 60, sizes=(54, 48, 42, 36),
        bold=True, fill=secondary_rgb, anchor="mm",
    )

    # Stats panel.
    stats_top = name_y + 45
    stats_bottom = CARD_H - 20
    draw.rounded_rectangle(
        [15, stats_top, CARD_W - 15, stats_bottom],
        radius=15,
        fill=secondary_rgb,
    )

    row_y = stats_top + 25
    label_font = _load_font(22)
    value_font = _load_font(34, bold=True)
    muted = "#8899a6"

    col_width = (CARD_W - 60) // 3
    columns = [
        ("WCF GRADE", grade or "—"),
        ("PEAK 12M", str(stats.get("max_dg_12m") or "—")),
        ("COUNTRY", stats.get("country") or "—"),
    ]
    for i, (label, value) in enumerate(columns):
        cx = 30 + col_width // 2 + i * col_width
        draw.text((cx, row_y + 8), label, font=label_font, fill=muted, anchor="mm")
        draw.text((cx, row_y + 42), str(value), font=value_font, fill=DEFAULT_PAPER, anchor="mm")

    # Career line.
    career_y = row_y + 90
    if stats.get("total_games") is not None:
        wins = stats.get("total_wins", 0)
        losses = stats["total_games"] - wins
        line = f"{stats['total_games']} games   {wins}W–{losses}L   ({stats.get('total_percent', 0)}%)"
        draw.text((CARD_W // 2, career_y), line, font=label_font, fill=muted, anchor="mm")

    # Year-by-year (most recent 3).
    years = stats.get("years") or []
    if years:
        yrows_y = career_y + 30
        header_font = _load_font(16)
        data_font = _load_font(22, bold=True)
        col_x = [90, 240, 340, 520]
        for cx, label in zip(col_x, ["Year", "G", "W", "DG"]):
            draw.text((cx, yrows_y), label, font=header_font, fill=muted, anchor="lm")
        for idx, y in enumerate(years[-3:]):
            yr = yrows_y + 28 + idx * 32
            vals = [str(y.get("year", "")), str(y.get("games", "")),
                    str(y.get("wins", "")), str(y.get("dgrade", ""))]
            for cx, v in zip(col_x, vals):
                draw.text((cx, yr), v, font=data_font, fill=DEFAULT_PAPER, anchor="lm")

    draw.text(
        (CARD_W // 2, stats_bottom - 15),
        "WCF-verified stats • worldcroquet.org",
        font=_load_font(18), fill="#4f8ef7", anchor="mm",
    )
    return card


def save_card(image: Image.Image, out_path: PathLike) -> Path:
    """Save a rendered card to PNG, creating parent folders as needed."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    image.save(out, "PNG")
    logger.info("Saved card: %s", out)
    return out


# ---------------------------------------------------------------------------
# Shared drawing pieces
# ---------------------------------------------------------------------------

def _new_card(
    club: str,
    primary: str,
    secondary: str,
    logo: Optional[PathLike],
    show_badge: bool,
) -> Image.Image:
    """Create the base card with paper background, banner, club name, badge."""
    card = Image.new("RGB", (CARD_W, CARD_H), DEFAULT_PAPER)
    draw = ImageDraw.Draw(card, "RGBA")
    primary_rgb = _hex_to_rgb(primary)
    secondary_rgb = _hex_to_rgb(secondary)

    _draw_banner(draw, primary_rgb, secondary_rgb)

    # Club name on the banner, fit to the space left of the badge.
    avail_w = CARD_W - 50 - 160
    _draw_fitted_text(
        draw, club.upper(), (50, BANNER_H // 2),
        max_width=avail_w, sizes=(46, 42, 38, 34, 30, 26),
        bold=True, fill="white", anchor="lm",
    )

    if logo:
        _draw_logo_badge(card, draw, secondary_rgb, logo)
    elif show_badge:
        _draw_plus_badge(card, draw, secondary_rgb)

    return card


def _draw_banner(draw: ImageDraw.ImageDraw, primary: tuple, secondary: tuple) -> None:
    """Top banner with dark caps on each end (a flag-tail effect)."""
    draw.rectangle([0, 0, CARD_W, BANNER_H], fill=primary)
    cap_w = 40
    draw.polygon([(0, 0), (cap_w, 0), (0, BANNER_H)], fill=secondary)
    draw.polygon(
        [(CARD_W - cap_w, 0), (CARD_W, 0), (CARD_W, BANNER_H), (CARD_W - cap_w, BANNER_H)],
        fill=secondary,
    )


def _draw_plus_badge(card: Image.Image, draw: ImageDraw.ImageDraw, secondary: tuple) -> None:
    """The default round "+" badge at the top-right of the banner."""
    cx, cy = CARD_W - 95, BANNER_H // 2
    r_outer, r_inner = 70, 48
    draw.ellipse([cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer],
                 fill=secondary, outline="white", width=3)
    draw.ellipse([cx - r_inner, cy - r_inner, cx + r_inner, cy + r_inner],
                 fill="#4A9EE8", outline="white", width=2)
    arm, thick = 20, 9
    draw.rectangle([cx - arm, cy - thick // 2, cx + arm, cy + thick // 2], fill="white")
    draw.rectangle([cx - thick // 2, cy - arm, cx + thick // 2, cy + arm], fill="white")


def _draw_logo_badge(card: Image.Image, draw: ImageDraw.ImageDraw,
                     secondary: tuple, logo_path: PathLike) -> None:
    """Render a club logo inside the round badge instead of the "+"."""
    cx, cy, r = CARD_W - 95, BANNER_H // 2, 70
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=secondary, outline="white", width=3)
    try:
        logo = Image.open(logo_path).convert("RGBA")
        inner = int(r * 1.5)
        logo = ImageOps.contain(logo, (inner, inner), Image.LANCZOS)
        mask = Image.new("L", (2 * r, 2 * r), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, 2 * r, 2 * r], fill=255)
        slot = Image.new("RGBA", (2 * r, 2 * r), (0, 0, 0, 0))
        slot.paste(logo, ((2 * r - logo.width) // 2, (2 * r - logo.height) // 2), logo)
        card.paste(slot, (cx - r, cy - r), Image.composite(slot, Image.new("RGBA", slot.size), mask).split()[-1])
    except Exception as e:  # noqa: BLE001 — a bad logo should never kill the card
        logger.warning("Could not load logo %s: %s — using '+' badge", logo_path, e)
        _draw_plus_badge(card, draw, secondary)


def _draw_photo_frame(
    card: Image.Image,
    draw: ImageDraw.ImageDraw,
    frame_top: int,
    frame_bottom: int,
    primary: tuple,
    secondary: tuple,
    photo_path: Optional[PathLike],
) -> None:
    """Rounded photo frame with the portrait, or a placeholder if missing."""
    left, right = FRAME_MARGIN, CARD_W - FRAME_MARGIN
    frame_w, frame_h = right - left, frame_bottom - frame_top

    draw.rounded_rectangle([left, frame_top, right, frame_bottom],
                           radius=18, fill=secondary, outline=primary, width=4)

    if photo_path and Path(photo_path).exists():
        try:
            photo = Image.open(photo_path).convert("RGB")
            photo = ImageOps.fit(photo, (frame_w - 16, frame_h - 16), Image.LANCZOS)
            mask = Image.new("L", photo.size, 0)
            ImageDraw.Draw(mask).rounded_rectangle(
                [0, 0, photo.size[0], photo.size[1]], radius=14, fill=255)
            card.paste(photo, (left + 8, frame_top + 8), mask)
            return
        except Exception as e:  # noqa: BLE001
            logger.warning("Could not load photo %s: %s", photo_path, e)

    _draw_photo_placeholder(draw, left + 8, frame_top + 8, right - 8, frame_bottom - 8, secondary)


def _draw_photo_placeholder(draw: ImageDraw.ImageDraw, l: int, t: int, r: int, b: int,
                            secondary: tuple) -> None:
    """A "NO PHOTO" placeholder tinted to match the club's secondary color."""
    draw.rounded_rectangle([l, t, r, b], radius=14, fill=_mix(secondary, (255, 255, 255), 0.12))
    cx, cy = (l + r) // 2, (t + b) // 2
    label = _mix(secondary, (255, 255, 255), 0.45)
    draw.text((cx, cy), "NO PHOTO", font=_load_font(44), fill=label, anchor="mm")


# ---------------------------------------------------------------------------
# Text + color helpers
# ---------------------------------------------------------------------------

def _draw_fitted_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    xy: Tuple[int, int],
    *,
    max_width: int,
    sizes: Tuple[int, ...],
    bold: bool = False,
    fill="black",
    anchor: str = "lm",
) -> None:
    """Draw text, shrinking through ``sizes`` until it fits ``max_width``."""
    font = _load_font(sizes[0], bold=bold)
    for size in sizes:
        font = _load_font(size, bold=bold)
        if _text_width(draw, text, font) <= max_width:
            break
    draw.text(xy, text, font=font, fill=fill, anchor=anchor)


def _text_width(draw: ImageDraw.ImageDraw, text: str, font) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0]


def _hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    h = str(hex_color).lstrip("#")
    if len(h) == 3:  # shorthand like #abc
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def _mix(a: tuple, b: tuple, t: float) -> Tuple[int, int, int]:
    """Blend two RGB colors. ``t``=0 returns ``a``, ``t``=1 returns ``b``."""
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))  # type: ignore[return-value]


# Font candidates across macOS / Linux / Windows, plus env overrides.
_BOLD_CANDIDATES = [
    os.environ.get("CROQUET_CARDS_FONT_BOLD", ""),
    "/System/Library/Fonts/Helvetica.ttc",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "C:\\Windows\\Fonts\\arialbd.ttf",
]
_REGULAR_CANDIDATES = [
    os.environ.get("CROQUET_CARDS_FONT", ""),
    "/System/Library/Fonts/Helvetica.ttc",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "C:\\Windows\\Fonts\\arial.ttf",
]


def _load_font(size: int, bold: bool = False):
    """Load a TrueType font, trying system fonts then Pillow's scalable default.

    Pillow 10.1+ returns a scalable (DejaVu-based) font from ``load_default(size)``
    that supports anchors — so cards render well even with no system fonts.
    """
    for path in (_BOLD_CANDIDATES if bold else _REGULAR_CANDIDATES):
        if path and Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:  # noqa: BLE001
                continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # very old Pillow — bitmap default, no anchor support
        return ImageFont.load_default()
