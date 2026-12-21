"""
=============================================================================
MEMBER 3 — DIALOGUE / CHAPTER ENGINE
=============================================================================
STATUS: fully written by Member 4 as tooling. Member 3 does NOT need to edit
this file — Member 3 writes chapter JSON, and this loads and validates it.
Only touch this if the FORMAT itself needs to change (talk to Member 4 first,
because the transpiler in tools/ and the Ren'Py bridge both read this).

Chapter loading, condition evaluation, scene traversal, and validation.

The big addition vs v1 is condition evaluation. The Chapter 1 script is full of
"this only happens if..." lines, so scenes and choices can both be gated.
"""
import json
import os
from typing import Optional, List, Dict, Any

CHAPTERS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "chapters"
)

_cache: Dict[str, dict] = {}


def load_chapter(chapter_id: str, use_cache: bool = True) -> dict:
    if use_cache and chapter_id in _cache:
        return _cache[chapter_id]
    path = os.path.join(CHAPTERS_DIR, f"{chapter_id}.json")
    if not os.path.exists(path):
        raise FileNotFoundError(f"Chapter file not found: {path}")
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    _cache[chapter_id] = data
    return data


def load_npc_seed() -> dict:
    with open(os.path.join(CHAPTERS_DIR, "npcs.json"), "r", encoding="utf-8") as f:
        return json.load(f)


def get_scene(chapter_data: dict, scene_id: str) -> Optional[dict]:
    for scene in chapter_data.get("scenes", []):
        if scene["scene_id"] == scene_id:
            return scene
    return None


# ---------------------------------------------------------------------------
# Conditions
# ---------------------------------------------------------------------------

def check_conditions(conditions: Optional[dict], state: dict) -> bool:
    """
    `state` is a plain dict the caller assembles:
        {
          "flags":     {"sat_with_felix": True},
          "affection": {"felix": 30, "an_lan": 45},
          "meters":    {"social_stamina": 60, ...},
          "skills":    {"boundary_setting": 12, ...},
        }
    Returns True if every listed condition passes. No conditions -> True.
    """
    if not conditions:
        return True

    flags = state.get("flags", {})
    for flag in conditions.get("flags_all", []):
        if not flags.get(flag):
            return False
    for flag in conditions.get("flags_none", []):
        if flags.get(flag):
            return False

    for npc_key, minimum in conditions.get("min_affection", {}).items():
        if state.get("affection", {}).get(npc_key, 0) < minimum:
            return False
    for meter, minimum in conditions.get("min_meter", {}).items():
        if state.get("meters", {}).get(meter, 0) < minimum:
            return False
    for skill, minimum in conditions.get("min_skill", {}).items():
        if state.get("skills", {}).get(skill, 0) < minimum:
            return False

    return True


def resolve_scene(chapter_data: dict, scene_id: str, state: dict) -> Optional[dict]:
    """
    Returns the scene the player should actually see. If the requested scene's
    conditions fail, follows `fallback_scene` (chasing up to 10 hops so a
    typo'd loop can't hang the game).
    """
    seen = set()
    current = scene_id
    for _ in range(10):
        if current in (None, "END"):
            return None
        if current in seen:
            raise ValueError(f"Fallback loop detected at scene {current}")
        seen.add(current)

        scene = get_scene(chapter_data, current)
        if scene is None:
            raise ValueError(f"Scene not found: {current}")
        if check_conditions(scene.get("conditions"), state):
            return scene
        current = scene.get("fallback_scene")
    raise ValueError(f"Fallback chain too long starting at {scene_id}")


def get_choices(scene: dict, state: dict) -> List[dict]:
    """Only the choices whose conditions currently pass."""
    return [c for c in scene.get("choices", []) if check_conditions(c.get("conditions"), state)]


def get_choice(scene: dict, choice_id: str) -> dict:
    for choice in scene.get("choices", []):
        if choice["id"] == choice_id:
            return choice
    raise ValueError(f"choice_id '{choice_id}' not in scene '{scene.get('scene_id')}'")


def move_to_next_scene(scene: dict, choice_id: str) -> Optional[str]:
    nxt = get_choice(scene, choice_id).get("next_scene")
    return None if nxt == "END" else nxt


# ---------------------------------------------------------------------------
# Text rendering
# ---------------------------------------------------------------------------

def render_text(text: str, player_name: str, npc_names: Dict[str, str]) -> str:
    """Substitutes {player} and any {npc_key} placeholders."""
    out = text.replace("{player}", player_name)
    for key, display in npc_names.items():
        out = out.replace("{" + key + "}", display)
    return out


# ---------------------------------------------------------------------------
# Chapter goals
# ---------------------------------------------------------------------------

def evaluate_goals(chapter_data: dict, state: dict) -> List[str]:
    """Returns ids of goals currently met. The doc says a chapter only saves
    once a goal is achieved — this is what that check reads."""
    return [
        goal["id"]
        for goal in chapter_data.get("goals", [])
        if check_conditions(goal.get("condition"), state)
    ]


# ---------------------------------------------------------------------------
# Validation — run this before committing a new chapter!
# ---------------------------------------------------------------------------

def validate_chapter(chapter_data: dict) -> List[str]:
    """
    Catches the mistakes that actually happen when writing chapters by hand:
    dangling next_scene ids, unknown styles, unreachable scenes, bad effect keys.
    Returns a list of problem strings — empty list means the chapter is clean.
    """
    from engine.constants import STYLES, is_skill, is_player_meter, is_emotion, is_relationship_var

    problems: List[str] = []
    scenes = chapter_data.get("scenes", [])
    ids = {s["scene_id"] for s in scenes}

    if len(ids) != len(scenes):
        problems.append("Duplicate scene_id values present.")

    start = chapter_data.get("start_scene")
    if start not in ids:
        problems.append(f"start_scene '{start}' does not exist.")

    reachable = set()

    def walk(sid):
        if sid in (None, "END") or sid in reachable:
            return
        if sid not in ids:
            return
        reachable.add(sid)
        scene = next(s for s in scenes if s["scene_id"] == sid)
        walk(scene.get("fallback_scene"))
        walk(scene.get("retry_scene"))
        for ch in scene.get("choices", []):
            walk(ch.get("next_scene"))

    walk(start)

    for scene in scenes:
        sid = scene["scene_id"]

        for target_field in ("fallback_scene", "retry_scene"):
            target = scene.get(target_field)
            if target and target not in ids and target != "END":
                problems.append(f"{sid}: {target_field} points at missing scene '{target}'")

        if sid not in reachable:
            problems.append(f"{sid}: unreachable from start_scene")

        if not scene.get("choices") and scene.get("type") != "ending":
            problems.append(f"{sid}: has no choices, story will dead-end here")

        for ch in scene.get("choices", []):
            cid = f"{sid}/{ch.get('id')}"
            if ch.get("style") not in STYLES:
                problems.append(f"{cid}: unknown style '{ch.get('style')}'")
            nxt = ch.get("next_scene")
            if nxt is None:
                problems.append(f"{cid}: missing next_scene")
            elif nxt != "END" and nxt not in ids:
                problems.append(f"{cid}: next_scene points at missing scene '{nxt}'")

            eff = ch.get("effects", {})
            for key in eff:
                if key not in ("relationship", "meters", "skills", "emotions"):
                    problems.append(f"{cid}: unknown effects category '{key}'")
            for skill in eff.get("skills", {}):
                if not is_skill(skill):
                    problems.append(f"{cid}: unknown skill '{skill}'")
            for meter in eff.get("meters", {}):
                if not is_player_meter(meter):
                    problems.append(f"{cid}: unknown meter '{meter}'")
            for emo in eff.get("emotions", {}):
                if not is_emotion(emo):
                    problems.append(f"{cid}: unknown emotion '{emo}'")
            for npc_key, deltas in eff.get("relationship", {}).items():
                for var in deltas:
                    if not is_relationship_var(var):
                        problems.append(f"{cid}: unknown relationship var '{var}' on {npc_key}")

    return problems
