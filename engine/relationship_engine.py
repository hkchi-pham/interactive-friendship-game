"""
=============================================================================
MEMBER 2 — RELATIONSHIP ENGINE
=============================================================================
NPC data, relationship calculations, affection, compatibility, friendship levels.

DESIGN TABLE — every relationship variable, as specified in the task.

  Variable   Increases when...          Decreases when...        Min Max Decay/day  Gameplay effect
  ---------  -------------------------- ------------------------ --- --- ---------  ------------------------------
  trust      promises kept, honesty,    lies, betrayal, siding    0  100  -0.3      gates vulnerable/secret dialogue;
             defending them             with their enemy                            below 15 they stop confiding
  respect    competence, boundaries,    pushover behaviour,       0  100   0.0      NPC's own choices toward you;
             standing firm              cruelty to others                            low respect = they talk over you
  comfort    shared time, humour,       awkwardness, long gaps,   0  100  -0.5      gates casual/banter options;
             empathy, small talk        public conflict                              low comfort = stilted dialogue
  tension    conflict, contradiction,   apology, time, repair    0  100  -5.0      suppresses affection; above 70
             boundary they dislike      minigame success                            triggers conflict scenes
  affection  DERIVED from the four      DERIVED                   0  100   n/a      drives friendship_level
             above (see formula)

  Two variables have no decay on purpose. Respect doesn't fade — once someone
  has seen you stand your ground, they remember. Affection is derived, so
  decaying it directly would double-count trust/comfort decay.

FRIENDSHIP LEVELS (derived from affection, gated by trust)
  0 Stranger      affection <20
  1 Acquaintance  affection >=20
  2 Friend        affection >=40 AND trust >=35
  3 Close Friend  affection >=60 AND trust >=55
  4 Best Friend   affection >=80 AND trust >=70 AND tension <=20

  The trust gates matter: they stop a player from reaching "Close Friend" with
  Felix purely by being funny and agreeable. Depth requires trust, which is the
  design doc's "tracks depth, not popularity."

COMPATIBILITY
  Each NPC has style_affinity: a multiplier per dialogue style. The same choice
  moves different characters by different amounts. Felix rewards aggressive and
  punishes boundary-setting; An/Lan is the reverse. This is what makes the
  social world feel like it has real people in it rather than one shared meter.

All functions here are PURE: values in, values out. No database, no state dict,
no imports beyond the standard library.
=============================================================================
"""

VAR_MIN = 0.0
VAR_MAX = 100.0

# Natural drift per in-game day, applied by decay_relationship().
DECAY_PER_DAY = {
    "trust": -0.3,
    "respect": 0.0,
    "comfort": -0.5,
    "tension": -5.0,
}

# Weights in the affection formula. Must sum to 1.0 across the positive terms.
AFFECTION_WEIGHTS = {"trust": 0.35, "respect": 0.20, "comfort": 0.45}
TENSION_PENALTY = 0.40

FRIENDSHIP_TIERS = ("Stranger", "Acquaintance", "Friend", "Close Friend", "Best Friend")


def _clamp(value, low=VAR_MIN, high=VAR_MAX):
    return max(low, min(high, value))


# ---------------------------------------------------------------------------
# Compatibility
# ---------------------------------------------------------------------------

def compatibility_multiplier(npc, style):
    """
    How strongly this NPC reacts to this dialogue style. 1.0 = neutral.
    An NPC with no style_affinity entry for a style is neutral to it.
    """
    if not style:
        return 1.0
    return float((npc.get("style_affinity") or {}).get(style, 1.0))


def apply_compatibility(delta, npc, style):
    """
    Scale a delta by compatibility. Negative deltas scale too — an NPC who
    loves humour is also hurt more when you mock them, which keeps
    high-affinity characters from being risk-free.
    """
    return delta * compatibility_multiplier(npc, style)


# ---------------------------------------------------------------------------
# Trust
# ---------------------------------------------------------------------------

def increase_trust(current, amount, npc):
    """
    Guarded NPCs give trust slowly. guardedness 0 -> full effect,
    guardedness 100 -> half effect.
    """
    guardedness = float(npc.get("guardedness", 50))
    return _clamp(current + amount * (1.0 - guardedness / 200.0))


def decrease_trust(current, amount, npc):
    """
    Forgiving NPCs lose trust slowly for the same offence.
    `amount` is positive — the sign is applied here.

    Note the asymmetry: trust is harder to gain than to lose for guarded,
    unforgiving characters like Felix, which is the point of him.
    """
    forgiveness = float(npc.get("forgiveness", 50))
    return _clamp(current - amount * (1.0 - forgiveness / 200.0))


# ---------------------------------------------------------------------------
# Respect / comfort
# ---------------------------------------------------------------------------

def increase_respect(current, amount):
    return _clamp(current + amount)


def decrease_respect(current, amount):
    return _clamp(current - amount)


def update_comfort(current, delta):
    return _clamp(current + delta)


# ---------------------------------------------------------------------------
# Tension
# ---------------------------------------------------------------------------

def update_tension(current, delta, npc):
    """
    Conflict-sensitive NPCs spike harder. Only *increases* are amplified —
    a sensitive person doesn't calm down faster than anyone else.
    """
    if delta > 0:
        sensitivity = float(npc.get("conflict_sensitivity", 50))
        delta = delta * (1.0 + sensitivity / 100.0)
    return _clamp(current + delta)


def decay_tension(current, rate=5.0, npc=None):
    """
    Time cools things off, but forgiving people cool off faster.
    forgiveness 100 -> 1.5x rate, forgiveness 0 -> 0.5x rate.
    """
    if npc is not None:
        rate = rate * (0.5 + float(npc.get("forgiveness", 50)) / 100.0)
    return _clamp(current - rate)


# ---------------------------------------------------------------------------
# Derived values
# ---------------------------------------------------------------------------

def calculate_affection(trust, respect, comfort, tension):
    """
    Weighted blend, with tension acting as an active suppressor rather than
    just an absence of warmth. Two people can like each other and still have
    a bad relationship — that's what tension models.
    """
    positive = (
        trust * AFFECTION_WEIGHTS["trust"]
        + respect * AFFECTION_WEIGHTS["respect"]
        + comfort * AFFECTION_WEIGHTS["comfort"]
    )
    return _clamp(positive - tension * TENSION_PENALTY)


def calculate_friendship_level(affection, trust=None, tension=None):
    """
    Tiered, with trust gates on the upper levels so charm alone can't buy depth.
    Passing only affection still works (backwards compatible) but skips the gates.
    """
    if affection < 20:
        return 0
    if affection < 40:
        return 1
    if trust is None:
        return 2 if affection < 60 else (3 if affection < 80 else 4)

    if affection >= 80 and trust >= 70 and (tension is None or tension <= 20):
        return 4
    if affection >= 60 and trust >= 55:
        return 3
    if affection >= 40 and trust >= 35:
        return 2
    return 1


def friendship_label(level):
    return FRIENDSHIP_TIERS[max(0, min(len(FRIENDSHIP_TIERS) - 1, level))]


def recalculate(rel, npc=None):
    """
    Recompute affection + friendship_level in place after any change.
    Call this after ANY edit to trust/respect/comfort/tension.
    """
    rel["affection"] = calculate_affection(
        rel["trust"], rel["respect"], rel["comfort"], rel["tension"]
    )
    rel["friendship_level"] = calculate_friendship_level(
        rel["affection"], rel["trust"], rel["tension"]
    )
    return rel


# ---------------------------------------------------------------------------
# The main entry point used by effects_engine
# ---------------------------------------------------------------------------

def apply_deltas(rel, deltas, npc, style=None):
    """
    Apply a chapter JSON `effects.relationship.<npc>` block to one relationship.
    Returns a NEW dict; does not mutate the input.

    `deltas` values are either numbers, or {"set": n} for a hard set
    (Felix wiping the friendship — the script's "removes all friendship points").
    Hard sets bypass compatibility and personality scaling, because a scripted
    story beat should land exactly as written.
    """
    out = dict(rel)

    for var, delta in deltas.items():
        if isinstance(delta, dict) and "set" in delta:
            out[var] = _clamp(float(delta["set"]))
            continue

        scaled = apply_compatibility(delta, npc, style)

        if var == "trust":
            out[var] = (
                increase_trust(out[var], scaled, npc) if scaled >= 0
                else decrease_trust(out[var], -scaled, npc)
            )
        elif var == "respect":
            out[var] = increase_respect(out[var], scaled) if scaled >= 0 else decrease_respect(out[var], -scaled)
        elif var == "comfort":
            out[var] = update_comfort(out[var], scaled)
        elif var == "tension":
            out[var] = update_tension(out[var], scaled, npc)
        elif var == "affection":
            out[var] = _clamp(out[var] + scaled)
        else:
            continue

    # Track conflicts for the repair system
    if out["tension"] > rel["tension"] + 15:
        out["conflict_count"] = rel.get("conflict_count", 0) + 1

    return recalculate(out, npc)


def decay_relationship(rel, npc, days=1):
    """End-of-day drift. Returns a new dict."""
    out = dict(rel)
    for var, rate in DECAY_PER_DAY.items():
        if var == "tension":
            out[var] = decay_tension(out[var], rate=-rate * days, npc=npc)
        elif rate:
            out[var] = _clamp(out[var] + rate * days)
    return recalculate(out, npc)


# ---------------------------------------------------------------------------
# Repair system — the design doc's apology minigame
# ---------------------------------------------------------------------------

# The five components of a sincere apology, in the order the doc specifies.
APOLOGY_COMPONENTS = (
    "acknowledge",   # name what you did
    "validate",      # name how it made them feel
    "responsibility",  # own it without excuses
    "repair",        # offer to make it right
    "commit",        # say what you'll do differently
)


def score_apology(selected_order):
    """
    Grades the repair minigame. Returns (score 0.0-1.0, feedback string).

    Scoring is by relative order, not exact position: a player who picks only
    three components in the right sequence still gets partial credit. That
    matters because the minigame is meant to teach the *shape* of an apology,
    not to be a memory test.

    Missing "responsibility" is capped hard — an apology that never takes
    responsibility is the one that reads as fake, which is the actual lesson.
    """
    if not selected_order:
        return 0.0, "You didn't say anything."

    valid = [c for c in selected_order if c in APOLOGY_COMPONENTS]
    if not valid:
        return 0.0, "None of that was really an apology."

    ideal = {c: i for i, c in enumerate(APOLOGY_COMPONENTS)}
    pairs = 0
    ordered = 0
    for i in range(len(valid)):
        for j in range(i + 1, len(valid)):
            pairs += 1
            if ideal[valid[i]] < ideal[valid[j]]:
                ordered += 1
    order_score = (ordered / pairs) if pairs else 1.0
    coverage = len(set(valid)) / len(APOLOGY_COMPONENTS)

    score = 0.6 * order_score + 0.4 * coverage

    if "responsibility" not in valid:
        score = min(score, 0.45)
        return score, "It sounded like you were explaining, not apologising."
    if "validate" not in valid:
        score = min(score, 0.7)
        return score, "You owned it, but you never said you understood how they felt."
    if score >= 0.85:
        return score, "That sounded like you meant it."
    if score >= 0.6:
        return score, "It landed, mostly."
    return score, "The words were there but the order made it feel rehearsed."


def apply_repair(rel, npc, apology_score):
    """
    Applies a repair attempt. Returns (new_rel, outcome_string).

    Three things stop this from being a consequence-eraser:
      1. Each attempt is worth less than the last (repair_attempts).
      2. Unforgiving NPCs recover less, so Felix stays hard to fix.
      3. A bad apology *raises* tension. Trying and failing costs you.
    """
    out = dict(rel)
    attempts = out.get("repair_attempts", 0)
    diminishing = 1.0 / (1.0 + attempts * 0.6)
    forgiveness = float(npc.get("forgiveness", 50)) / 100.0

    out["repair_attempts"] = attempts + 1

    if apology_score < 0.45:
        out["tension"] = update_tension(out["tension"], 8, npc)
        out["comfort"] = update_comfort(out["comfort"], -3)
        return recalculate(out, npc), "rejected"

    effect = apology_score * diminishing * (0.5 + forgiveness)
    out["tension"] = _clamp(out["tension"] - 35 * effect)
    out["trust"] = increase_trust(out["trust"], 12 * effect, npc)
    out["comfort"] = update_comfort(out["comfort"], 8 * effect)
    out["respect"] = increase_respect(out["respect"], 4 * effect)

    outcome = "healed" if apology_score >= 0.85 and attempts == 0 else "partial"
    return recalculate(out, npc), outcome


# ---------------------------------------------------------------------------
# Queries the UI and the dialogue conditions need
# ---------------------------------------------------------------------------

def needs_repair(rel, threshold=60):
    """True when the doc's repair trigger fires: tension high or trust collapsed."""
    return rel["tension"] >= threshold or rel["trust"] < 10


def is_healthy(rel):
    """
    A relationship the game should hold up as a good one. Deliberately strict:
    high affection with high tension is not health, it's a Frenemy.
    """
    return (
        rel["affection"] >= 45
        and rel["trust"] >= 40
        and rel["respect"] >= 35
        and rel["tension"] <= 25
    )


def is_toxic(rel, npc):
    """
    Flags the Frenemy pattern for the reflection phase: the player likes them,
    but there's no trust and the NPC is manipulative. This is what lets the
    end-of-week journal ask "which friendship actually felt safe?"
    """
    return (
        rel["affection"] >= 40
        and (rel["trust"] < 30 or rel["tension"] >= 40)
        and float(npc.get("manipulation", 0)) >= 50
    )


def relationship_quality_score(relationships, npc_lookup):
    """
    The doc's Relationship Quality Score: depth, not popularity.

    Takes the best three peer relationships rather than summing all of them,
    so collecting shallow acquaintances doesn't beat one real friendship.
    Toxic relationships score zero no matter how high the affection.
    """
    scored = []
    for key, rel in relationships.items():
        npc = npc_lookup.get(key, {})
        if npc.get("is_adult"):
            continue
        if not rel.get("has_met"):
            continue
        if is_toxic(rel, npc):
            scored.append(0.0)
            continue
        depth = rel["affection"] * (0.5 + 0.5 * (rel["trust"] / 100.0))
        scored.append(max(0.0, depth - rel["tension"] * 0.4))

    if not scored:
        return 0.0
    scored.sort(reverse=True)
    top = scored[:3]
    return _clamp(sum(top) / len(top))
