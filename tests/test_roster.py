"""Roster CSV parsing + photo matching tests."""

import pytest
from PIL import Image

from croquet_cards.roster import read_roster, find_photo, Player


def _write(path, text):
    path.write_text(text, encoding="utf-8")
    return path


def test_basic_roster(tmp_path):
    csv = _write(tmp_path / "r.csv", "name,grade,club\nJordan Avery,2125,BCC\nSam Whitfield,2087,BCC\n")
    players = read_roster(csv)
    assert [p.name for p in players] == ["Jordan Avery", "Sam Whitfield"]
    assert players[0].grade == "2125"
    assert players[0].club == "BCC"


def test_column_aliases(tmp_path):
    # 'player' and 'rating' are accepted aliases for name/grade.
    csv = _write(tmp_path / "r.csv", "Player,Rating\nJane Doe,1800\n")
    players = read_roster(csv)
    assert players[0].name == "Jane Doe"
    assert players[0].grade == "1800"


def test_blank_rows_skipped(tmp_path):
    csv = _write(tmp_path / "r.csv", "name,grade\nJohn,2000\n,\n   ,\nMary,1900\n")
    players = read_roster(csv)
    assert [p.name for p in players] == ["John", "Mary"]


def test_missing_name_column_raises(tmp_path):
    csv = _write(tmp_path / "r.csv", "rating,club\n2000,BCC\n")
    with pytest.raises(ValueError, match="name column"):
        read_roster(csv)


def test_bom_and_quoting(tmp_path):
    # utf-8-sig handles a leading BOM (Excel loves to add one).
    csv = _write(tmp_path / "r.csv", "﻿name,club\n\"Smith, John\",BCC\n")
    players = read_roster(csv)
    assert players[0].name == "Smith, John"


def test_photo_auto_match_by_name(tmp_path):
    photos = tmp_path / "photos"
    photos.mkdir()
    Image.new("RGB", (10, 10), "blue").save(photos / "Jordan_Avery.png")
    csv = _write(tmp_path / "r.csv", "name,grade\nJordan Avery,2125\n")
    players = read_roster(csv, photos_dir=photos)
    assert players[0].photo is not None
    assert players[0].photo.endswith("Jordan_Avery.png")


def test_explicit_relative_photo_resolved_against_photos_dir(tmp_path):
    photos = tmp_path / "photos"
    photos.mkdir()
    Image.new("RGB", (10, 10), "red").save(photos / "headshot.png")
    csv = _write(tmp_path / "r.csv", "name,photo\nJohn,headshot.png\n")
    players = read_roster(csv, photos_dir=photos)
    assert players[0].photo.endswith("headshot.png")


def test_missing_photo_resolves_to_none(tmp_path):
    csv = _write(tmp_path / "r.csv", "name,photo\nJohn,nope.png\n")
    players = read_roster(csv)
    assert players[0].photo is None


def test_find_photo_direct(tmp_path):
    Image.new("RGB", (10, 10), "green").save(tmp_path / "Mary_Smith.jpg")
    assert find_photo("Mary Smith", tmp_path).endswith("Mary_Smith.jpg")
    assert find_photo("Nobody Here", tmp_path) is None
