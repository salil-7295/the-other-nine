"""Position names, in SkillCorner's own groups (position_group in their match file)."""

from __future__ import annotations

LINE = {**dict.fromkeys(("CB", "LCB", "RCB"), "central defender"),
        **dict.fromkeys(("LB", "RB", "LWB", "RWB"), "full back"),
        **dict.fromkeys(("DM", "LDM", "RDM", "AM", "LM", "RM", "CM", "LCM", "RCM"), "midfielder"),
        **dict.fromkeys(("LW", "RW", "LF", "RF"), "wide attacker"), "CF": "centre forward"}
NAME = {"LB": "left back", "RB": "right back", "LWB": "left wing-back", "RWB": "right wing-back",
        "CB": "centre-back", "LCB": "left centre-back", "RCB": "right centre-back",
        "DM": "defensive midfielder", "LDM": "left defensive midfielder",
        "RDM": "right defensive midfielder", "AM": "attacking midfielder", "CM": "midfielder",
        "LCM": "left midfielder", "RCM": "right midfielder", "LM": "left midfielder",
        "RM": "right midfielder", "LW": "left winger", "RW": "right winger",
        "LF": "left forward", "RF": "right forward", "CF": "centre forward", "SUB": "substitute"}
DEFENDERS = ("central defender", "full back")


def line_of(position: str) -> str:
    """central defender, full back, midfielder, wide attacker, centre forward or substitute."""
    return LINE.get(str(position), "substitute")


def name_of(position: str) -> str:
    """The position in words: "LCB" -> "left centre-back". Unknown ones come back as they are."""
    return NAME.get(str(position), str(position))
