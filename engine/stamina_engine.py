"""
=============================================================================
MEMBER 1 — SOCIAL STAMINA
=============================================================================
STATUS: working baseline written by Member 4 so the game runs end-to-end.
        Member 1 owns this file — tune the numbers, replace the TODOs.
        Everything below is a placeholder you are expected to change.

Contract (do not change these signatures — effects_engine.py calls them):
    spend_stamina(current, cost)   -> float
    recover_stamina(current, amt)  -> float
    sleep(current)                 -> float
    can_afford(current, cost)      -> bool
    exhaustion_level(current)      -> str
=============================================================================
"""

STAMINA_MAX = 100.0
STAMINA_MIN = 0.0

# From the team's spec. TODO(member1): confirm against playtesting.
ACTION_COSTS = {
    "meet_new_people": 15,
    "join_club": 20,
    "conflict": 25,
    "long_chat_argument": 20,
    "small_talk": 5,
}
RECOVERY = {"sleep": 50, "self_care": 20, "time_alone": 10}


def _clamp(value):
    return max(STAMINA_MIN, min(STAMINA_MAX, value))


def spend_stamina(current, cost):
    return _clamp(current - abs(cost))


def recover_stamina(current, amount):
    return _clamp(current + amount)


def sleep(current):
    return _clamp(current + RECOVERY["sleep"])


def apply_action(current, action):
    if action in ACTION_COSTS:
        return spend_stamina(current, ACTION_COSTS[action])
    if action in RECOVERY:
        return recover_stamina(current, RECOVERY[action])
    raise ValueError("Unknown stamina action: %s" % action)


def can_afford(current, cost):
    """dialogue_engine calls this to grey out choices the player is too tired for."""
    return current >= abs(cost)


def exhaustion_level(current):
    """
    'ok' | 'tired' | 'drained' | 'empty'

    The design doc says low stamina should make the player MORE likely to
    respond passively or aggressively. Member 3's chapters can gate choices on
    this, and Member 1 should decide the exact thresholds.
    """
    if current >= 60:
        return "ok"
    if current >= 35:
        return "tired"
    if current > 0:
        return "drained"
    return "empty"


# TODO(member1): the doc says at zero stamina the player should misread messages
# more negatively. Suggested shape — effects_engine would call this when
# rendering inbox scenes:
#
# def perception_bias(current):
#     """Returns a negativity multiplier for ambiguous message interpretation."""
#     return 1.0 if current >= 35 else 1.4
