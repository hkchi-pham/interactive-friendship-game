"""
=============================================================================
MEMBER 4 — EFFECTS ENGINE (the integration layer)
=============================================================================
This is where the four workstreams become one game. A choice's `effects` block
gets split and dispatched:

    effects.relationship -> relationship_engine   (Member 2)
    effects.meters       -> stamina/growth        (Member 1)
    effects.skills       -> growth_engine         (Member 1)
    effects.emotions     -> emotion_engine        (Member 1)
    set_flags/set_state  -> state dict            (Member 4)

Plus automatic skill XP derived from the choice's `style`, so writers don't
hand-annotate XP on every line.

PURE FUNCTIONS. state dict in, NEW state dict out. Nothing here touches a
database, a file, or Ren'Py. That's what makes the whole game unit-testable.
=============================================================================
"""
from engine import state as st
from engine import relationship_engine as rel_engine
from engine import stamina_engine, growth_engine, emotion_engine
from engine.constants import STYLE_SKILL_XP, PLAYER_METERS


def apply_scene_entry(game_state, scene, npcs):
    """Scene-level effects fire when the scene is shown, before any choice."""
    return _apply(
        game_state, npcs,
        effects=scene.get("effects", {}),
        set_flags=scene.get("set_flags", {}),
        set_state=scene.get("set_state", {}),
        style=None,
        stamina_cost=0,
    )


def apply_choice(game_state, choice, npcs):
    """Main entry point: everything a chosen option does."""
    new_state = _apply(
        game_state, npcs,
        effects=choice.get("effects", {}),
        set_flags=choice.get("set_flags", {}),
        set_state=choice.get("set_state", {}),
        style=choice.get("style"),
        stamina_cost=choice.get("stamina_cost", 0),
    )
    new_state["history"] = list(new_state["history"])[-49:] + [{
        "day": new_state["day"],
        "scene": new_state.get("scene_id"),
        "choice": choice.get("id"),
        "style": choice.get("style"),
    }]
    return new_state


def apply_minigame_result(game_state, scene, success, npcs):
    """Applies a minigame's success/failure block from its minigame_config."""
    config = scene.get("minigame_config", {})
    block = config.get("success" if success else "failure", {})
    return _apply(game_state, npcs, block, {}, {}, None, 0)


def _apply(game_state, npcs, effects, set_flags, set_state, style, stamina_cost):
    s = st.clone(game_state)

    # 1. Stamina cost of the interaction itself.
    if stamina_cost:
        s["meters"]["social_stamina"] = stamina_engine.spend_stamina(
            s["meters"]["social_stamina"], stamina_cost
        )

    # 2. Player meters.
    for meter, delta in (effects.get("meters") or {}).items():
        if meter not in s["meters"]:
            continue
        low, high = PLAYER_METERS[meter][0], PLAYER_METERS[meter][1]
        s["meters"][meter] = growth_engine.update_meter(
            s["meters"][meter], delta, low, high
        )

    # 3. Emotions.
    if effects.get("emotions"):
        s["emotions"] = emotion_engine.apply_emotional_effects(
            s["emotions"], effects["emotions"]
        )

    # 4. Skill XP — automatic from style, then explicit from the choice.
    auto = STYLE_SKILL_XP.get(style, {}) if style else {}
    for skill, amount in list(auto.items()) + list((effects.get("skills") or {}).items()):
        if skill in s["skills"]:
            s["skills"][skill] = growth_engine.gain_skill_xp(s["skills"][skill], amount)

    # 5. Relationships, via Member 2's engine (compatibility applied inside).
    for npc_key, deltas in (effects.get("relationship") or {}).items():
        npc = npcs.get(npc_key, {})
        rel = st.ensure_relationship(s, npc_key)
        s["relationships"][npc_key] = rel_engine.apply_deltas(rel, deltas, npc, style)

    # 6. Flags.
    s["flags"].update(set_flags or {})

    # 7. Direct state (is_blocked, has_met, ...).
    for npc_key, fields in (set_state or {}).items():
        st.ensure_relationship(s, npc_key)
        s["relationships"][npc_key].update(fields)

    # 8. Derived: relationship quality (depth, not popularity).
    s["meters"]["relationship_quality"] = rel_engine.relationship_quality_score(
        s["relationships"], npcs
    )
    return s


def apply_repair(game_state, npc_key, selected_components, npcs):
    """
    Runs the apology minigame result. Returns (new_state, score, feedback, outcome).
    Success also grants conflict-resolution and empathy XP.
    """
    s = st.clone(game_state)
    npc = npcs.get(npc_key, {})
    rel = st.ensure_relationship(s, npc_key)

    score, feedback = rel_engine.score_apology(selected_components)
    new_rel, outcome = rel_engine.apply_repair(rel, npc, score)
    s["relationships"][npc_key] = new_rel

    if outcome != "rejected":
        s["skills"]["conflict_resolution"] = growth_engine.gain_skill_xp(
            s["skills"]["conflict_resolution"], int(round(6 * score))
        )
        s["skills"]["empathy"] = growth_engine.gain_skill_xp(
            s["skills"]["empathy"], int(round(4 * score))
        )
    s["meters"]["relationship_quality"] = rel_engine.relationship_quality_score(
        s["relationships"], npcs
    )
    return s, score, feedback, outcome


def end_day(game_state, npcs):
    """Sleep + decay. Call at the end of the reflection phase."""
    s = st.clone(game_state)
    s["meters"]["social_stamina"] = stamina_engine.sleep(s["meters"]["social_stamina"])
    s["meters"] = growth_engine.decay_meters(s["meters"])
    s["emotions"] = emotion_engine.decay_emotional_state(s["emotions"])
    for key, rel in s["relationships"].items():
        s["relationships"][key] = rel_engine.decay_relationship(rel, npcs.get(key, {}))
    s["meters"]["relationship_quality"] = rel_engine.relationship_quality_score(
        s["relationships"], npcs
    )
    s["day"] += 1
    s["phase"] = "morning"
    return s


def relationship_summary(game_state, npcs):
    """
    What the UI should show. Note it deliberately reports Felix-style
    relationships as toxic even when affection is high — see DESIGN_GAPS.md
    on why raw affection bars are dangerous to display.
    """
    out = {}
    for key, rel in game_state["relationships"].items():
        if not rel.get("has_met"):
            continue
        npc = npcs.get(key, {})
        out[key] = {
            "name": npc.get("name", key),
            "level": rel["friendship_level"],
            "label": rel_engine.friendship_label(rel["friendship_level"]),
            "is_adult": bool(npc.get("is_adult")),
            "healthy": rel_engine.is_healthy(rel),
            "toxic": rel_engine.is_toxic(rel, npc),
            "needs_repair": rel_engine.needs_repair(rel),
            "blocked": rel.get("is_blocked", False),
        }
    return out
