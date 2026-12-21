"""
Owner: Member 4
Game state as PLAIN DICTS AND LISTS ONLY.

=== WHY THIS IS NOT A DATACLASS (important, don't "improve" this) ===

Ren'Py's rollback (the player scrolling back with the mouse wheel) works by
swapping Python's built-in containers for its own revertable versions.
A `dict` in the Ren'Py store becomes a RevertableDict and rolls back correctly.

A custom class instance does NOT. If you make GameState a dataclass and the
player rolls back three lines, the dialogue rewinds but trust/affection/flags
DON'T — the player keeps consequences from a choice they just undid. That bug
is extremely hard to trace, so we avoid it structurally: state is dicts, all
the way down.

Rules for anything that touches state:
  1. dict, list, str, int, float, bool, None only. No sets, no tuples, no objects.
  2. Engine functions never mutate their input. Copy, change the copy, return it.
  3. No imports outside the standard library. This package gets copied into
     Ren'Py's game/python-packages/ and cannot pip-install anything.
"""
import copy

from engine.constants import SKILLS, EMOTIONS, PLAYER_METERS, RELATIONSHIP_VARS


def new_game_state(player_name="Player", pronouns="they/them"):
    """A fresh state dict for a new save."""
    return {
        "player_name": player_name,
        "pronouns": pronouns,
        "day": 1,
        "phase": "morning",
        "chapter_id": None,
        "scene_id": None,
        "meters": {name: spec[4] for name, spec in PLAYER_METERS.items()},
        "emotions": {e: 50.0 for e in EMOTIONS},
        "skills": {s: 0 for s in SKILLS},
        "flags": {},
        "relationships": {},
        "clubs": [],
        "history": [],
    }


def new_relationship():
    return {
        "trust": 20.0,
        "respect": 20.0,
        "comfort": 20.0,
        "tension": 0.0,
        "affection": 0.0,
        "friendship_level": 0,
        "is_blocked": False,
        "is_following": False,
        "has_met": False,
        "last_conflict_day": None,
        "repair_attempts": 0,
        "conflict_count": 0,
    }


def ensure_relationship(state, npc_key):
    """Mutates in place — only call on a state you already own."""
    if npc_key not in state["relationships"]:
        state["relationships"][npc_key] = new_relationship()
    return state["relationships"][npc_key]


def clone(state):
    """Deep copy. Engine functions call this so callers can diff or roll back."""
    return copy.deepcopy(state)


def clamp(value, low=0.0, high=100.0):
    return max(low, min(high, value))


# --- read helpers, used by condition checks and by the UI ---

def affection_map(state):
    return {k: v["affection"] for k, v in state["relationships"].items()}


def get_meter(state, name):
    return state["meters"].get(name, 0.0)


def get_skill(state, name):
    return state["skills"].get(name, 0)


def get_flag(state, name):
    return bool(state["flags"].get(name))


def condition_view(state):
    """The shape dialogue_engine.check_conditions() expects."""
    return {
        "flags": state["flags"],
        "affection": affection_map(state),
        "meters": state["meters"],
        "skills": state["skills"],
        "relationships": state["relationships"],
        "day": state["day"],
    }


def validate_state(state):
    """Returns a list of problems. Use in tests to catch state corruption early."""
    problems = []
    for key in ("player_name", "day", "meters", "emotions", "skills", "flags", "relationships"):
        if key not in state:
            problems.append("missing top-level key: %s" % key)
    for meter, value in state.get("meters", {}).items():
        if meter not in PLAYER_METERS:
            problems.append("unknown meter: %s" % meter)
        elif not (PLAYER_METERS[meter][0] <= value <= PLAYER_METERS[meter][1]):
            problems.append("meter %s out of range: %s" % (meter, value))
    for skill in state.get("skills", {}):
        if skill not in SKILLS:
            problems.append("unknown skill: %s" % skill)
    for key, rel in state.get("relationships", {}).items():
        for var in RELATIONSHIP_VARS:
            if var not in rel:
                problems.append("relationship %s missing %s" % (key, var))
            elif not (0 <= rel[var] <= 100):
                problems.append("relationship %s.%s out of range: %s" % (key, var, rel[var]))
    return problems
