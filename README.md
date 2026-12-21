# Interactive Friendship Game — Engine & Tools

A social-growth simulator for Ren'Py. The game engine is pure Python with
**zero third-party dependencies**, so it drops straight into Ren'Py.

## 30-second start

```bash
python3 tools/simulate.py --compare        # play 4 branches, see the balance
python3 -m pytest tests/ -q                # 19 tests
python3 tools/build_renpy.py /path/to/MyRenpyProject/game
```

## Who owns what

| | Owner | Files | Status |
|---|---|---|---|
| Stamina, growth meters, emotion, XP, reflection | **Member 1** | `engine/stamina_engine.py`, `growth_engine.py`, `emotion_engine.py` | working baseline, TODOs marked — see `docs/MEMBER_1_GUIDE.md` |
| NPCs, relationships, affection, compatibility | **Member 2** | `engine/relationship_engine.py`, `npc_data.py`, `chapters/npcs.json` | **complete**, 19 tests |
| Dialogue, chapters, branching | **Member 3** | `chapters/*.json`, `renpy_game/overlays/` | ch.1 encoded — see `docs/MEMBER_3_GUIDE.md` |
| Architecture, integration, build, tools | **Member 4** | `engine/effects_engine.py`, `state.py`, `tools/`, `server/`, `renpy_game/engine_bridge.rpy` | **complete** |

## Layout

```
engine/          pure Python, no dependencies — copied into Ren'Py
chapters/        chapter JSON + NPC data (the content)
renpy_game/      Ren'Py bridge, overlays, generated .rpy
tools/           simulate, transpile, build
server/          OPTIONAL dev tooling (validation UI, playtest telemetry)
tests/           pytest
docs/            per-member guides + design findings
```

## How it fits together

```
chapters/*.json ──> tools/transpile.py ──> generated .rpy labels
                          │
                          └─ validates against engine/constants.py

Ren'Py menu choice
   └─> engine_bridge.rpy: apply()
         └─> effects_engine.apply_choice()          [Member 4]
               ├─ effects.relationship → relationship_engine  [Member 2]
               ├─ effects.meters       → growth_engine        [Member 1]
               ├─ effects.skills       → growth_engine        [Member 1]
               ├─ effects.emotions     → emotion_engine       [Member 1]
               └─ set_flags/set_state  → state dict           [Member 4]
```

**Every engine function is pure** — values in, new values out, no database, no
Ren'Py import, no globals. That's what keeps four people out of each other's way
and makes the whole game testable in a terminal.

## Git workflow

- `main` stays runnable; branch as `feature/m2-affection-tuning`.
- Before every push:
  ```bash
  python3 -m pytest tests/ -q
  python3 tools/simulate.py --validate
  ```
- Adding a meter, skill, or style? Edit `engine/constants.py` **first** and tell
  the team — the validator rejects chapter JSON using undeclared names, and
  Member 4 must add a line to `after_load` in `engine_bridge.rpy` or old saves
  will crash.
- Never hand-edit `renpy_game/generated/` — regenerated every build.

## Read next

- `docs/ARCHITECTURE.md` — why Ren'Py changed the design, and the rollback trap
- `docs/MEMBER_1_GUIDE.md`, `docs/MEMBER_3_GUIDE.md`
- `docs/MEMBER_2_NOTES.md` — the relationship design tables
- `docs/DESIGN_GAPS.md` — open questions from implementing Chapter 1
