# Member 3 — Guide

**You own:** dialogue, chapters, branching, scene progression, the JSON format.

**Your files:**
```
chapters/chapter_01.json      <- the script, already encoded
chapters/chapter_02.json      <- yours to write
renpy_game/overlays/*.rpy     <- backgrounds, sprites, music per scene
```

You do **not** need to edit any Python. `engine/dialogue_engine.py` is tooling
that reads your JSON — Member 4 maintains it.

---

## The thing to understand first: why JSON *and* Ren'Py

Ren'Py's `.rpy` is already a dialogue format, and a good one. So why write JSON?

Because hand-written `.rpy` can't be checked. Nothing stops you typing
`"trust": 5` for a character who doesn't exist, or jumping to a label someone
renamed, until a playtester hits it.

So we do both:

```
chapters/chapter_02.json   →   tools/transpile.py   →   generated/chapter_02.rpy
   (you write this)              (validates + converts)      (never edit this)
```

You write JSON. It gets validated. It becomes real Ren'Py labels with menus,
which means Ren'Py's sprites, transitions, voice, and translation all still work.

**Presentation lives separately.** The transpiler generates an empty
`chapter_overlay_<scene_id>` label for every scene. You fill those in by hand
with backgrounds and sprites, in a file the transpiler never touches:

```renpy
# renpy_game/overlays/chapter_01_overlay.rpy
label chapter_overlay_lunch_002:
    scene bg cafeteria with fade
    show felix angry at right
    play music "tense.ogg" fadein 1.0
    return
```

So: **structure in JSON, presentation in .rpy.** You never lose Ren'Py's
features, and you never ship a broken branch.

---

## Your workflow

```bash
# 1. write chapters/chapter_02.json
# 2. check it
python3 tools/simulate.py --validate

# 3. play it in the terminal — no Ren'Py, no art needed
python3 tools/simulate.py --auto A,B,A

# 4. generate Ren'Py
python3 tools/transpile.py chapter_02
```

Step 3 is the one that will save you the most time. You can test whether a
branch works in about four seconds.

**The transpiler refuses to run on an invalid chapter.** That's on purpose — a
broken chapter can't reach the game.

---

## The format

Full spec: `chapters/FORMAT.md`. Working example: `chapters/chapter_01.json`
(all 29 scenes of the team's Chapter 1 script). The short version:

```json
{
  "scene_id": "lunch_002",
  "type": "dialogue",
  "phase": "school",
  "speaker": "felix",
  "text": "So I saw you hanging out with {an_lan}...",
  "choices": [
    {
      "id": "B",
      "style": "boundary",
      "text": "Yeah. So?",
      "stamina_cost": 10,
      "conditions": { "flags_all": ["met_an_lan"] },
      "effects": {
        "relationship": { "felix": {"tension": 15}, "an_lan": {"trust": 10} },
        "meters":   { "self_respect": 15 },
        "skills":   { "boundary_setting": 6 },
        "emotions": { "anxiety": 8 }
      },
      "set_flags": { "stood_up_for_an_lan": true },
      "next_scene": "lunch_003"
    }
  ]
}
```

### Three things that trip people up

**1. Effects are namespaced by target.** Not `{"trust": 5}` — trust with
*whom*? Chapter 1 has scenes where one choice moves Felix up and An/Lan down.
Always `effects.relationship.<npc_key>.<var>`.

**2. You usually don't write `skills` by hand.** Tagging a choice
`"style": "boundary"` automatically grants boundary_setting XP. Only add an
explicit `skills` block when a choice deserves *more* than its style implies.
Look at `STYLE_SKILL_XP` in `engine/constants.py` to see what each style gives.

**3. Every name is checked.** NPC keys, meters, skills, emotions, styles — all
validated against `engine/constants.py` and `chapters/npcs.json`. Typo
`"self_respekt"` and the validator catches it instead of the game silently
doing nothing.

### Scene types

| type | use for |
|---|---|
| `dialogue` | an NPC speaks |
| `inner_thought` | player narration (the bus scene) |
| `minigame` | hands off to a Ren'Py label you write |
| `inbox` | phone / DM / group chat |
| `reflection` | end-of-chapter journal |
| `retry_point` | offers a redo |

### The eight styles

`assertive`, `passive`, `aggressive`, `boundary`, `empathy`, `apology`,
`humour`, `ignore`, plus `neutral` for non-social choices.

The design doc's core loop is **passive / aggressive / assertive** — most
meaningful scenes should offer all three, so the player experiences the
difference rather than being told about it.

### Conditions

```json
"conditions": {
  "flags_all":  ["sat_with_felix"],
  "flags_none": ["felix_blocked_player"],
  "min_affection": { "felix": 40 },
  "min_meter":     { "social_stamina": 20 },
  "min_skill":     { "boundary_setting": 10 }
}
```

On a **choice**: it's hidden when conditions fail.
On a **scene**: the engine jumps to `fallback_scene` instead.

This is how you write "this only happens if the player sat next to Felix" and
"this unlocks once you know them better."

---

## Writing a scenario (the doc's checklist)

The design doc says every scenario must define seven things. Here's where each
one lives:

| Requirement | Where it goes |
|---|---|
| Trigger event | `conditions` on the scene |
| Emotional context | `effects.emotions` on scene entry |
| Dialogue branches (3 styles) | at least passive / aggressive / assertive choices |
| Stamina cost | `stamina_cost` on each choice |
| Digital continuation | an `inbox` scene next day, gated on a flag |
| Repair possibility | a scene calling the apology minigame |
| Growth meter impact | `effects.meters` and `effects.skills` |

If a scene is missing three or more of these, it's probably flavour rather than
a scenario, which is fine — just don't count it toward the chapter's teaching.

---

## Chapter goals

```json
"goals": [
  { "id": "kept_own_values",
    "description": "Did not disown An/Lan to win Felix's approval.",
    "condition": { "flags_none": ["disowned_an_lan"] } }
]
```

The design doc says a chapter doesn't save unless a goal is achieved. Goals are
how the game knows whether the chapter taught anything.

Write goals about **what the player did**, not how far they got. "Reached the
end" isn't a goal, it's attendance.

---

## What Chapter 2 should probably cover

Chapter 1 trains self_identity and boundary_setting heavily. Check what's thin:

```bash
curl localhost:8000/authoring/skill-coverage/chapter_01
```
or read the `never_trained` list it returns.

Currently underweight: `digital_etiquette` (1 choice), `help_seeking` (1),
`conflict_resolution` (2), `critical_thinking` (2).

The design doc's obvious next scenario is the **group chat misunderstanding** —
it trains digital_etiquette and critical_thinking, it directly follows Chapter
1's ending, and the doc describes the mechanic in detail (ambiguous tone, choose
emoji / clarify / ignore / confront privately / screenshot / seek help).

Also unused and free: **Hana calls Minh "disgusting" in period 3 of Chapter 1**
and nothing happens. That's a complete bystander scenario sitting in a scene
that already exists.

---

## One warning about Chapter 1's ending

Run `python3 tools/simulate.py --compare`. The branch where the player stands up
for An/Lan wins on skills and goals — good — but ends with **higher sadness and
loneliness** than the branch where they conform.

That's honest to real life. But if Chapter 2 doesn't pay off the An/Lan
relationship, the felt lesson a child takes away is *"being brave made me feel
worse."* The numbers say one thing and the emotions say another, and kids will
believe the emotions.

This is a writing problem, not a code problem, and it's yours. Chapter 2 should
give the player something back for the cost they paid.

---

## What you should not do

- Don't edit `renpy_game/generated/*.rpy` — regenerated every build, your edits
  vanish. Presentation goes in the overlay files.
- Don't edit `engine/*.py` — if the format needs to change, ask Member 4.
- Don't invent new meter, skill, or NPC names in JSON. Ask the owner to add
  them to `constants.py` / `npcs.json` first, or validation will reject it.

## Before you push

```bash
python3 tools/simulate.py --validate
python3 tools/transpile.py
```
