# Member 2 — Relationship system (implemented)

Files: `engine/relationship_engine.py`, `engine/npc_data.py`, `chapters/npcs.json`
Tests: `tests/test_relationship_engine.py` (19, all passing)

## Relationship variables

| Variable | Increases when | Decreases when | Min | Max | Decay/day | Gameplay effect |
|---|---|---|---|---|---|---|
| trust | promises kept, honesty, defending them | lies, betrayal, siding with their enemy | 0 | 100 | −0.3 | gates vulnerable dialogue; below 15 they stop confiding |
| respect | competence, boundaries, standing firm | pushover behaviour, cruelty to others | 0 | 100 | 0 | drives the NPC's own choices toward you |
| comfort | shared time, humour, empathy | awkwardness, long gaps, public conflict | 0 | 100 | −0.5 | gates casual/banter options |
| tension | conflict, contradiction, unwelcome boundaries | apology, time, successful repair | 0 | 100 | −5.0 | suppresses affection; >70 triggers conflict scenes |
| affection | **derived** from the four above | derived | 0 | 100 | n/a | drives friendship_level |

Two have no decay on purpose. **Respect doesn't fade** — once someone has seen
you stand your ground, they remember. **Affection is derived**, so decaying it
directly would double-count trust and comfort decay.

```
affection = 0.35·trust + 0.20·respect + 0.45·comfort − 0.40·tension
```

Tension is an active suppressor, not just absent warmth. Two people can like
each other and still have a bad relationship — that's what tension models.

## Friendship levels — gated on trust, not just affection

| Level | Requires |
|---|---|
| 0 Stranger | affection < 20 |
| 1 Acquaintance | affection ≥ 20 |
| 2 Friend | affection ≥ 40 **and trust ≥ 35** |
| 3 Close Friend | affection ≥ 60 **and trust ≥ 55** |
| 4 Best Friend | affection ≥ 80, trust ≥ 70, **tension ≤ 20** |

The trust gates stop a player from reaching Close Friend with Felix purely by
being funny and agreeable. This is the design doc's "depth, not popularity"
made mechanical rather than aspirational.

## How the four NPC stats plug in

Each stat modifies a **different edge** of the math. If you add a fifth, say
which function reads it — otherwise it's flavour text pretending to be a system.

| Stat | Function it modifies |
|---|---|
| guardedness | `increase_trust` — how slowly they give trust |
| forgiveness | `decrease_trust`, `decay_tension`, `apply_repair` — how fast they let go |
| conflict_sensitivity | `update_tension` — how hard tension spikes |
| manipulation | `is_toxic` — the Frenemy detector |

## Compatibility

`style_affinity` is a multiplier per dialogue style. Same choice, different
result per character:

| | Felix | An/Lan |
|---|---|---|
| aggressive | 1.4 | 0.3 |
| boundary | **0.3** | **1.3** |
| empathy | 0.5 | 1.5 |
| apology | **1.3** | 1.4 |

Multipliers scale negative deltas too — an NPC who loves humour is also hurt
more by cruel humour. No free-win styles.

**Felix's numbers encode a trap on purpose.** Apologising to him works
(1.3); standing up to him doesn't (0.3). That's an accurate model of a
manipulative friend, and it's what makes him a Frenemy rather than a bully.
The risk is that his affection number *goes up* when the player debases
themselves — see `DESIGN_GAPS.md` on why his affection bar shouldn't be shown.

## Toxic detection

```python
is_toxic(rel, npc)  # affection ≥ 40 AND (trust < 30 OR tension ≥ 40) AND manipulation ≥ 50
```

The player likes them, but there's no trust and the NPC is manipulative. This
is what lets the reflection phase ask *"which friendship actually felt safe?"*
and get a real answer. Toxic relationships score **zero** toward relationship
quality no matter how high the affection.

## Relationship Quality Score

Takes the best **three** peer relationships rather than summing all of them, so
collecting shallow acquaintances can't beat one real friendship. Adults are
excluded. Toxic relationships contribute zero.

## Repair minigame

Five components, in order: `acknowledge → validate → responsibility → repair → commit`.

Scored on *relative* order plus coverage, not exact position — a player who
picks three in the right sequence gets partial credit. It teaches the shape of
an apology, not memorisation.

Three things stop it being a consequence-eraser:

1. **Diminishing returns** — each attempt is worth less
2. **Forgiveness scaling** — Felix stays hard to fix
3. **Bad apologies raise tension** — trying and failing costs you

Missing `responsibility` caps the score at 0.45 and gets rejected. That's the
lesson: an apology that never takes responsibility is the one that reads as fake.

Verified output:

```
perfect apology     score=1.00  healed    trust  8.0→18.1  tension 70→28
no responsibility   score=0.45  partial   trust  8.0→12.5  tension 70→51
scrambled           score=0.40  rejected  trust  8.0→ 8.0  tension 70→83
```

## Open item

Chapter 1 is too short for any relationship to reach `is_healthy` (needs
affection ≥ 45 and trust ≥ 40). An/Lan tops out around 33 affection. Either the
gains in Chapter 1 are too small, or — more likely — real friendship should take
more than one day, and Chapter 2 needs to pay it off. Worth a team decision.
