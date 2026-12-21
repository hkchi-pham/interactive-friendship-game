"""
=============================================================================
MEMBER 1 — GROWTH METERS, SKILL XP, REFLECTION
=============================================================================
STATUS: working baseline written by Member 4 so the game runs end-to-end.
        Member 1 owns this file. Tune the numbers, finish the TODOs.

Contract (do not change these signatures):
    update_meter(current, delta, low, high) -> float
    gain_skill_xp(current_xp, amount)       -> int
    skill_level(xp)                         -> int
    decay_meters(meters_dict)               -> dict
    reflection_rewards(prompt_id, choice_id, game_state) -> dict of effects

FILL IN THIS TABLE as you build (it IS the design deliverable, keep it here
so it can't drift from the code):

  Meter                Changes on                     Min Max Visible Decay  Gameplay effect
  -------------------- ------------------------------ --- --- ------- -----  --------------------------------
  social_stamina       social actions / sleep          0  100  yes     no     gates choices when low
  self_respect         assertive & boundary choices    0  100  no      no     ??? TODO
  reputation           public choices, NPC gossip      0  100  yes     -0.5   ??? TODO
  academics            classwork choices               0  100  yes     no     ??? TODO
  resilience_index     recovering from setbacks        0  100  no      no     ??? TODO
  relationship_quality DERIVED (Member 2 computes)     0  100  no      n/a    end-of-chapter scoring
=============================================================================
"""
from engine.constants import PLAYER_METERS, SKILLS

XP_PER_LEVEL = 25


def update_meter(current, delta, low=0.0, high=100.0):
    return max(low, min(high, current + delta))


def gain_skill_xp(current_xp, amount):
    """Skill XP never goes below zero. Negative amounts represent regression."""
    return max(0, int(current_xp + amount))


def skill_level(xp):
    return 1 + int(xp) // XP_PER_LEVEL


def skill_levels(skills):
    return {name: skill_level(xp) for name, xp in skills.items()}


def decay_meters(meters):
    """Applies each meter's per-day decay from constants.PLAYER_METERS."""
    out = dict(meters)
    for name, spec in PLAYER_METERS.items():
        low, high, _visible, decay = spec[0], spec[1], spec[2], spec[3]
        if decay and name in out:
            out[name] = update_meter(out[name], -decay, low, high)
    return out


def dominant_skills(skills, top=3):
    """For the end-of-chapter summary screen: what did the player actually grow?"""
    ranked = sorted(((v, k) for k, v in skills.items() if v > 0), reverse=True)
    return [name for _xp, name in ranked[:top]]


def neglected_skills(skills):
    """Skills still at zero — useful for steering the player toward new content."""
    return [name for name in SKILLS if skills.get(name, 0) == 0]


def reflection_rewards(prompt_id, choice_id, game_state):
    """
    Called at the end-of-chapter / end-of-week reflection.
    Returns an EFFECTS DICT in the same shape as a chapter JSON choice:
        {"skills": {...}, "meters": {...}, "emotions": {...}}

    TODO(member1): this is the single most important function you own. The
    design doc's whole loop is experience -> choice -> consequence ->
    REFLECTION -> growth. Right now chapter JSON hardcodes the rewards; this
    function should eventually make them respond to what actually happened.

    Suggested shape: read game_state["history"] and game_state["flags"], and
    reward the player MORE for a reflection that matches their real behaviour
    than for one that flatters them. Naming a hard truth should pay better than
    picking the comfortable answer.
    """
    return {}
