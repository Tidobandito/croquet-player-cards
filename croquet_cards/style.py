from __future__ import annotations

"""Club style — the look of the card (name, colors, logo, badge).

Kept tiny on purpose. Either pass these as arguments, or load a small YAML
file. Everything has a default, so the tool works with no config at all.
"""

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Optional, Union

from .cards import DEFAULT_PRIMARY, DEFAULT_SECONDARY

PathLike = Union[str, Path]


@dataclass
class ClubStyle:
    """Everything about how a card looks (not who is on it)."""

    club: str = "Croquet Club"
    primary: str = DEFAULT_PRIMARY
    secondary: str = DEFAULT_SECONDARY
    logo: Optional[str] = None
    show_badge: bool = True

    @classmethod
    def from_yaml(cls, path: PathLike) -> "ClubStyle":
        """Load a style from a YAML file. Unknown keys are ignored.

        Accepts either a flat file or one nested under a top-level ``club:`` key
        (so a Secretary-Bot ``config.yaml`` works too). Raises a clear error if
        PyYAML is not installed.
        """
        try:
            import yaml
        except ImportError as e:  # pragma: no cover - environment dependent
            raise RuntimeError(
                "Reading a YAML style file needs PyYAML. Install it with "
                "'pip install pyyaml', or pass --club/--primary/--secondary instead."
            ) from e

        data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        if isinstance(data.get("club"), dict):   # nested Secretary-Bot shape
            section = data["club"]
            data = {
                "club": section.get("name", cls.club),
                "primary": section.get("primary_color", DEFAULT_PRIMARY),
                "secondary": section.get("secondary_color", DEFAULT_SECONDARY),
                "logo": section.get("logo_path") or None,
            }
        allowed = {f for f in cls().__dict__}
        return cls(**{k: v for k, v in data.items() if k in allowed and v is not None})

    def to_dict(self) -> dict:
        return asdict(self)
