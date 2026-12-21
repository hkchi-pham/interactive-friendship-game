"""
=============================================================================
MEMBER 1 — EMOTIONAL STATE
=============================================================================
STATUS: working baseline written by Member 4 so the game runs end-to-end.
        Member 1 owns this file.

Contract (do not change these signatures):
    apply_emotional_effects(state, effects) -> dict
    decay_emotional_state(state, rate)      -> dict
    dominant_emotion(state)                 -> str
    emotional_modifiers(state)              -> dict
=============================================================================
"""
from engine.constants import EMOTIONS

EMOTION_MIN = 0.0
EMOTION_MAX = 100.0
BASELINE = 50.0


def _clamp(value):
    return max(EMOTION_MIN, min(EMOTION_MAX, value))


def default_emotional_state():
    return {e: BASELINE for e in EMOTIONS}


def apply_emotional_effects(current, effects):
    out = dict(current)
    for dimension, delta in effects.items():
        if dimension in EMOTIONS:
            out[dimension] = _clamp(out.get(dimension, BASELINE) + delta)
    return out


def decay_emotional_state(current, rate=3.0):
    """Emotions drift back toward baseline over time. Nothing stays extreme."""
    out = {}
    for dimension, value in current.items():
        if value > BASELINE:
            out[dimension] = max(BASELINE, value - rate)
        elif value < BASELINE:
            out[dimension] = min(BASELINE, value + rate)
        else:
            out[dimension] = value
    return out


def dominant_emotion(current):
    """The furthest-from-baseline emotion — what the portrait/music should reflect."""
    if not current:
        return "neutral"
    dimension = max(current, key=lambda d: abs(current[d] - BASELINE))
    if abs(current[dimension] - BASELINE) < 10:
        return "neutral"
    return dimension


def is_distressed(current, threshold=70):
    return any(current.get(d, 0) >= threshold for d in ("anxiety", "anger", "sadness", "loneliness"))


def emotional_modifiers(current):
    """
    What the player's emotional state does to gameplay.
    Read by dialogue_engine when deciding which choices to offer.

    TODO(member1): the design doc says high distress should make healthy
    choices HARDER to pick, not impossible — that's the lesson (regulate first,
    then talk). Decide whether locked choices are hidden or shown greyed out
    with a hint like "you're too angry to say this calmly right now."
    """
    return {
        "stressed": is_distressed(current),
        "dominant": dominant_emotion(current),
        # TODO(member1): e.g. {"locked_styles": ["assertive"]} when anger > 75
        "locked_styles": [],
    }
