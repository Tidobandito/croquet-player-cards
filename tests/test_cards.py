"""Rendering tests — all offline, no network."""

from pathlib import Path

import pytest
from PIL import Image

from croquet_cards import render_card, render_stats_card, save_card, CARD_W, CARD_H
from croquet_cards.cards import _hex_to_rgb, _mix


def test_simple_card_dimensions_and_mode():
    card = render_card("Jordan Avery", "2125", club="Birmingham Croquet Club")
    assert card.size == (CARD_W, CARD_H)
    assert card.mode == "RGB"


def test_card_with_no_grade_still_renders():
    card = render_card("Jane Doe")  # no grade, no photo
    assert card.size == (CARD_W, CARD_H)


def test_long_name_does_not_overflow_or_crash():
    # The footer auto-shrinks the font; this should simply not raise.
    card = render_card("Wilhelmina Featherstonehaugh-Worthington", "1500")
    assert card.size == (CARD_W, CARD_H)


def test_save_card_writes_valid_png(tmp_path):
    card = render_card("Jordan Avery", "2125")
    out = save_card(card, tmp_path / "john.png")
    assert out.exists()
    with Image.open(out) as reopened:
        assert reopened.format == "PNG"
        assert reopened.size == (CARD_W, CARD_H)


def test_card_with_real_photo(tmp_path):
    photo = tmp_path / "p.jpg"
    Image.new("RGB", (400, 600), "#3366aa").save(photo)
    card = render_card("Photo Player", "1800", photo=str(photo))
    assert card.size == (CARD_W, CARD_H)


def test_bad_photo_path_falls_back_to_placeholder():
    # Nonexistent photo should render the placeholder, not raise.
    card = render_card("No Photo", "1700", photo="/does/not/exist.jpg")
    assert card.size == (CARD_W, CARD_H)


def test_bad_logo_path_falls_back_to_plus_badge():
    card = render_card("Logo Test", "1600", logo="/does/not/exist.png")
    assert card.size == (CARD_W, CARD_H)


def test_no_badge_option_renders():
    card = render_card("Plain Banner", "1600", show_badge=False)
    assert card.size == (CARD_W, CARD_H)


def test_custom_colors_render():
    card = render_card("Green Club", "1500",
                       club="Verdant CC", primary="#1A7A3A", secondary="#0B2E18")
    assert card.size == (CARD_W, CARD_H)


def test_stats_card_full_record():
    stats = {
        "country": "USA",
        "max_dg_12m": 2150,
        "total_games": 80,
        "total_wins": 56,
        "total_percent": 70,
        "years": [
            {"year": 2024, "games": 40, "wins": 27, "dgrade": 2100},
            {"year": 2025, "games": 40, "wins": 29, "dgrade": 2125},
        ],
    }
    card = render_stats_card("Jordan Avery", "2125", stats, club="Birmingham Croquet Club")
    assert card.size == (CARD_W, CARD_H)


def test_stats_card_partial_record_uses_dashes():
    # Missing keys must not crash — they render as em dashes.
    card = render_stats_card("Sparse Stats", "1900", {"country": "USA"})
    assert card.size == (CARD_W, CARD_H)


@pytest.mark.parametrize("hex_in,expected", [
    ("#E85D3A", (232, 93, 58)),
    ("2A3550", (42, 53, 80)),
    ("#abc", (170, 187, 204)),  # shorthand expands
])
def test_hex_to_rgb(hex_in, expected):
    assert _hex_to_rgb(hex_in) == expected


def test_mix_endpoints():
    black, white = (0, 0, 0), (255, 255, 255)
    assert _mix(black, white, 0.0) == black
    assert _mix(black, white, 1.0) == white
    assert _mix(black, white, 0.5) == (128, 128, 128)
