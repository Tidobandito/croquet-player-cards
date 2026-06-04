from __future__ import annotations

"""Optional: live World Croquet Federation (WCF) Golf Croquet grade lookup.

Scrapes the public WCF GC Grading System (http://rank.worldcroquet.org/gcrankdg/),
the authoritative source for WCF GC grades, maintained by the WCF Ranking Officer.
Results are cached on disk (24h by default) to be a good citizen toward a
volunteer-run service.

Standard library only — no extra dependencies. This module is OPTIONAL: the
plain cards never call it. Only the ``stats`` card style does, and only when
you ask for enrichment.

Returns structured dicts, not HTML. See :func:`fetch`.
"""

import json
import logging
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

WCF_BASE = "http://rank.worldcroquet.org/gcrankdg"
USER_AGENT = "croquet-player-cards/1.0 (club tournament tool; respects rate limits)"
DEFAULT_TIMEOUT = 15
DEFAULT_TTL_SECONDS = 86_400  # 24 hours
_DEFAULT_CACHE = Path.home() / ".cache" / "croquet-player-cards" / "wcf"


def fetch(
    full_name: str,
    *,
    cache_dir: Optional[Path] = None,
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
    force_refresh: bool = False,
    timeout: int = DEFAULT_TIMEOUT,
) -> Optional[dict]:
    """Fetch a player's WCF GC record by full name, using a disk cache.

    Returns a dict (see :func:`parse_player_record`) or None if not found.
    Network or parse failures return None rather than raising — a missing
    record just means the card falls back to whatever grade you supplied.
    """
    cache_dir = Path(cache_dir) if cache_dir else _DEFAULT_CACHE
    cache_file = cache_dir / f"{_safe(full_name)}.json"

    if not force_refresh:
        cached = _read_cache(cache_file, ttl_seconds)
        if cached is not None:
            return cached or None  # cached-empty ({}) means "looked, not found"

    first, last = split_name(full_name)
    record: Optional[dict] = None
    if last:
        try:
            record = fetch_player_record(first, last, timeout=timeout)
        except Exception as e:  # noqa: BLE001
            logger.warning("WCF lookup failed for %s: %s", full_name, e)

    _write_cache(cache_file, record or {})
    return record


def display_grade(record: Optional[dict]) -> Optional[int]:
    """The single most meaningful number to print on a card.

    Prefers peak grade over the last 12 months, then the most recent year's
    DGrade. Returns None if the record carries no grade.
    """
    if not record:
        return None
    for key in ("max_dg_12m", "current_dgrade"):
        if record.get(key):
            return record[key]
    years = record.get("years") or []
    return years[-1].get("dgrade") if years else None


def fetch_player_record(first_name: str, surname: str, *,
                        preferred_names: bool = True,
                        timeout: int = DEFAULT_TIMEOUT) -> Optional[dict]:
    """Fetch + parse one WCF record. Separated for callers that have names split."""
    params = {
        "pffn": first_name,
        "pfsn": surname,
        "prefer_name": "true" if preferred_names else "false",
    }
    url = f"{WCF_BASE}/player_full.php?{urllib.parse.urlencode(params)}"
    html = _http_get(url, timeout)
    return parse_player_record(html, source_url=url)


def parse_player_record(html: str, source_url: str = "") -> Optional[dict]:
    """Parse the WCF ``player_full.php`` HTML into structured data.

    Kept separate from the network call so it can be tested against fixtures.
    """
    if "Full listing for" not in html and "Full record for" not in html:
        return None

    result = {
        "name": None, "country": None, "playcode": None, "years": [],
        "current_dgrade": None, "max_dg_12m": None,
        "total_games": None, "total_wins": None, "total_percent": None,
        "source_url": source_url,
    }

    m = re.search(
        r"<b>\s*Full\s+(?:listing|record)\s+for\s+([^<(]+?)\s*\(([^)]+)\)\s*</b>",
        html, re.IGNORECASE,
    )
    if not m:
        m = re.search(r"<b>([^<]+?)\s*\(([^)]+)\)\s*</b>", html)
    if m:
        result["name"] = m.group(1).strip()
        result["country"] = m.group(2).strip()

    m = re.search(r"name=['\"]playcode['\"]\s+value=(\d+)", html)
    if m:
        result["playcode"] = m.group(1)

    year_pattern = re.compile(
        r'player\.php\?year=(\d+)[^"]*"[^>]*>\s*(\d+)\s*</a>\s*</b>\s*</td>'
        r'\s*<td>\s*(\d+)\s*</td>'    # games
        r'\s*<td>\s*(\d+)\s*</td>'    # wins
        r'\s*<td>\s*(\d+)\s*</td>'    # %wins
        r'\s*<td>\s*(-?\d+)\s*</td>'  # DGrade
        r'\s*<td>\s*(-?\d+)\s*</td>'  # EGrade
        r'\s*<td>\s*(-?\d+)\s*</td>'  # Grade
        r'\s*<td>\s*(-?\d+)\s*</td>', # Idx20
        re.DOTALL,
    )
    for m in year_pattern.finditer(html):
        _, year, games, wins, pct, dg, eg, grade, idx20 = m.groups()
        result["years"].append({
            "year": int(year), "games": int(games), "wins": int(wins),
            "percent_wins": int(pct), "dgrade": int(dg), "egrade": int(eg),
            "grade": int(grade), "idx20": int(idx20),
        })
    if result["years"]:
        result["years"].sort(key=lambda y: y["year"])
        result["current_dgrade"] = result["years"][-1]["dgrade"]

    m = re.search(r"Max DG in last 12 months[:\s]*<[^>]+>\s*(\d+)", html) or \
        re.search(r"Max DG in last 12 months:\s*(\d+)", html)
    if m:
        result["max_dg_12m"] = int(m.group(1))

    total = re.search(
        r"<b>Total</b>\s*</td>\s*<td>\s*(\d+)\s*</td>\s*<td>\s*(\d+)\s*</td>\s*<td>\s*(\d+)",
        html, re.DOTALL,
    )
    if total:
        result["total_games"] = int(total.group(1))
        result["total_wins"] = int(total.group(2))
        result["total_percent"] = int(total.group(3))

    return result if (result["name"] or result["years"]) else None


def split_name(full_name: str) -> tuple:
    """'Jordan Avery' -> ('Jordan', 'Avery'); 'Lee van der Berg' -> ('Lee', 'van der Berg')."""
    parts = full_name.strip().split(None, 1)
    return (parts[0], "") if len(parts) == 1 else (parts[0], parts[1])


# --- internals ---

def _http_get(url: str, timeout: int) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 (trusted host)
        return resp.read().decode("utf-8", errors="replace")


def _safe(name: str) -> str:
    return name.strip().lower().replace(" ", "_").replace("/", "-")


def _read_cache(path: Path, ttl_seconds: int):
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None
    if time.time() - data.get("_fetched_at", 0) > ttl_seconds:
        return None
    return data.get("record")


def _write_cache(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"_fetched_at": int(time.time()), "record": record}
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
