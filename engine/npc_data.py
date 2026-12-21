"""
=============================================================================
MEMBER 2 — NPC DATA
=============================================================================
Loads chapters/npcs.json and answers questions about characters.

NPC STRUCTURE (fixed, designed values — these never change during play):

  key                   stable id used everywhere in JSON and code ("felix")
  name                  display name
  archetype             human-readable label ("Frenemy / Popular Gatekeeper")
  is_adult              teachers: trust/respect only, no affection or friendship
  name_variants         alternate names (An/Lan) chosen at new game

  forgiveness      0-100  how fast they let go of a hurt. Scales trust LOSS
                          and tension decay.
  manipulation     0-100  Frenemy detector. Feeds is_toxic() and reflection.
  conflict_sensitivity 0-100  how hard tension spikes on friction.
  guardedness      0-100  how slowly they give trust. Scales trust GAIN.

  style_affinity        {style: multiplier} — the compatibility system.
  clubs                 which clubs they attend (friendship matching engine)

WHY THESE FOUR STATS AND NOT MORE: each one modifies a different edge of the
relationship math (trust gain, trust loss, tension gain, tension decay). Adding
a fifth stat without a mechanic attached would be flavour text pretending to
be a system. If you add one, say which function reads it.
=============================================================================
"""
import json
import os

_NPC_CACHE = None

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "chapters")

DEFAULT_NPC = {
    "forgiveness": 50.0,
    "manipulation": 0.0,
    "conflict_sensitivity": 50.0,
    "guardedness": 50.0,
    "style_affinity": {},
    "clubs": [],
    "is_adult": False,
}


def load_npcs(path=None, force=False):
    """Returns {key: npc_dict}. Cached; pass force=True after editing the file."""
    global _NPC_CACHE
    if _NPC_CACHE is not None and not force:
        return _NPC_CACHE

    path = path or os.path.join(DATA_DIR, "npcs.json")
    with open(path, "r", encoding="utf-8") as handle:
        raw = json.load(handle)

    npcs = {}
    for entry in raw["npcs"]:
        npc = dict(DEFAULT_NPC)
        npc.update(entry)
        npcs[npc["key"]] = npc

    _NPC_CACHE = npcs
    return npcs


def get_npc(key, npcs=None):
    npcs = npcs or load_npcs()
    if key not in npcs:
        raise KeyError(
            "Unknown NPC '%s'. Add them to chapters/npcs.json. Known: %s"
            % (key, ", ".join(sorted(npcs)))
        )
    return npcs[key]


def display_names(npcs=None, variant_choices=None):
    """
    {key: name} for text rendering. `variant_choices` overrides names chosen at
    new game, e.g. {"an_lan": "Lan"}.
    """
    npcs = npcs or load_npcs()
    variant_choices = variant_choices or {}
    return {key: variant_choices.get(key, npc["name"]) for key, npc in npcs.items()}


def peers(npcs=None):
    """Non-adult NPCs — the ones with a friendship system."""
    npcs = npcs or load_npcs()
    return {k: v for k, v in npcs.items() if not v.get("is_adult")}


def npcs_in_club(club, npcs=None):
    npcs = npcs or load_npcs()
    return [k for k, v in npcs.items() if club in (v.get("clubs") or [])]


def compatibility_report(npc_key, npcs=None):
    """
    Which styles work on this character and which backfire. Use this in the
    in-game "character stats" screen the design doc asks for, and use it when
    balancing: if every NPC's best style is the same one, the roster is flat.
    """
    npc = get_npc(npc_key, npcs)
    affinity = npc.get("style_affinity") or {}
    likes = sorted([s for s, m in affinity.items() if m > 1.05], key=lambda s: -affinity[s])
    dislikes = sorted([s for s, m in affinity.items() if m < 0.95], key=lambda s: affinity[s])
    return {
        "key": npc_key,
        "name": npc["name"],
        "archetype": npc.get("archetype"),
        "responds_well_to": likes,
        "responds_badly_to": dislikes,
        "is_frenemy_risk": float(npc.get("manipulation", 0)) >= 50,
        "hard_to_trust": float(npc.get("guardedness", 50)) >= 60,
        "holds_grudges": float(npc.get("forgiveness", 50)) <= 30,
    }


def validate_npcs(npcs=None):
    """Returns a list of problems. Run this in CI alongside chapter validation."""
    from engine.constants import STYLES, CLUBS

    npcs = npcs or load_npcs()
    problems = []
    for key, npc in npcs.items():
        if not npc.get("name"):
            problems.append("%s: missing name" % key)
        for stat in ("forgiveness", "manipulation", "conflict_sensitivity", "guardedness"):
            value = npc.get(stat)
            if not isinstance(value, (int, float)) or not (0 <= value <= 100):
                problems.append("%s: %s must be 0-100, got %r" % (key, stat, value))
        for style, multiplier in (npc.get("style_affinity") or {}).items():
            if style not in STYLES:
                problems.append("%s: unknown style '%s' in style_affinity" % (key, style))
            if not (0.0 <= multiplier <= 2.0):
                problems.append("%s: style_affinity['%s']=%s outside 0.0-2.0" % (key, style, multiplier))
        for club in (npc.get("clubs") or []):
            if club not in CLUBS:
                problems.append("%s: unknown club '%s'" % (key, club))
        if npc.get("is_adult") and npc.get("style_affinity"):
            problems.append("%s: adults shouldn't have style_affinity (no affection system)" % key)
    return problems
