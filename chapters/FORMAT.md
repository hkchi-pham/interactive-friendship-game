# Chapter JSON Format (v2)

Owner: **Member 3**. Everyone else reads this to know what they'll receive.

## Why v2 differs from the first sketch

The original example had flat effects:

```json
"effects": { "trust": 5, "self_identity": 2 }
```

That breaks the moment a scene has two NPCs in it — `trust` with *whom*?
Chapter 1 has Felix and An/Lan in the same room reacting to the same choice
in opposite directions, so effects are now **namespaced by target**.

The script also needs things a flat format can't express:

| Script line | What it needs |
|---|---|
| "This scene only happens if the player sits next to them" | `conditions` |
| "The dialogue changes depending on the player's previous action" | `conditions` + `set_flags` |
| "could maybe require higher friendship with Felix" | `conditions.min_affection` |
| "removes ALL friendship points with Felix" | `effects.relationship.felix.set` |
| "\*Blocks the player's user\*" | `set_state.felix.is_blocked` |
| Hall navigation / unscramble the word | `type: "minigame"` |
| Instagram DMs | `type: "inbox"` |
| "give them an option to retry" | `type: "retry_point"` |

## Top-level shape

```json
{
  "chapter_id": "chapter_01",
  "title": "First Day",
  "focus": "Pressure to Conform",
  "start_scene": "bus_001",
  "goals": [ ... ],
  "scenes": [ ... ]
}
```

`focus` maps to one problem from the objectives doc — one chapter, one
psychological theme. `goals` matter because the doc says a chapter doesn't
save unless a goal is achieved.

## Scene types

- `dialogue` — an NPC speaks, player picks a choice
- `inner_thought` — the player's own narration (the bus scene), usually no choices
- `minigame` — hands off to Godot; `minigame` field names which one
- `inbox` — a digital message the player responds to
- `reflection` — end-of-chapter journal prompt, awards skill XP
- `retry_point` — offers a redo (bedtime "retry" in the script)

## Conditions

A scene or a choice can be gated. All conditions must pass:

```json
"conditions": {
  "flags_all":  ["sat_with_felix"],        // all must be true
  "flags_none": ["felix_blocked_player"],  // none may be true
  "min_affection": { "felix": 40 },
  "min_meter":    { "social_stamina": 20 },
  "min_skill":    { "assertive_communication": 10 }
}
```

If a **choice** fails its conditions it's hidden (or shown greyed out —
Godot's call). If a **scene** fails, the engine follows `fallback_scene`.

## Effects

```json
"effects": {
  "relationship": {
    "felix": { "trust": 5, "affection": 3 },
    "an_lan": { "comfort": -4 }
  },
  "meters":   { "reputation": -10, "social_stamina": -5 },
  "skills":   { "assertive_communication": 3 },
  "emotions": { "anxiety": 8, "joy": -4 }
}
```

Special forms:
- `"affection": {"set": 0}` — hard-set instead of add (Felix wiping friendship)
- Relationship deltas get multiplied by that NPC's `style_affinity` for the
  choice's `style`. Same choice, different result per character — this is the
  compatibility system from the design doc.

Note: **you don't need to hand-write skill XP for every choice.** Tagging a
choice `"style": "assertive"` auto-awards assertive_communication XP via
`constants.STYLE_SKILL_XP`. Only add explicit `skills` when a choice deserves
more than its style implies.

## State changes (not meters)

```json
"set_flags": { "felix_blocked_player": true },
"set_state": { "felix": { "is_blocked": true, "is_following": false } }
```

## Text placeholders

- `{player}` — the player's chosen name
- `{an_lan}` — resolves to An or Lan depending on the runtime variant
- Any NPC key in braces resolves to that NPC's display name

## Minimum viable scene

```json
{
  "scene_id": "bus_004",
  "type": "dialogue",
  "phase": "morning",
  "speaker": "felix",
  "text": "Yo, are you the new kid?",
  "choices": [
    {
      "id": "A",
      "style": "assertive",
      "text": "Why shouldn't I talk to them?",
      "effects": { "relationship": { "felix": { "respect": 3, "tension": 5 } } },
      "next_scene": "bus_005"
    }
  ]
}
```

Set `"next_scene": "END"` to finish the chapter.
