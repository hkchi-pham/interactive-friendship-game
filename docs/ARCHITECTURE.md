# Architecture

## The Ren'Py decision

Moving from Godot to Ren'Py removes an entire layer. Godot would have needed the
game to talk to a Python backend over HTTP — which means shipping a server with
the game, or writing the logic twice.

Ren'Py *is* Python. So the engine is imported directly:

```
game/python-packages/engine/   <- the engine package, copied verbatim
game/engine_bridge.rpy         <- thin wrapper exposing it to .rpy scripts
```

No server, no HTTP, no serialisation. `apply("chapter_01", "lunch_002", "B")` is
a function call.

**Consequence:** the engine must have zero third-party dependencies. No
SQLAlchemy, no pydantic, no requests. Standard library only. This is enforced by
convention — check with:

```bash
grep -rhE "^\s*(import|from) " engine/ | grep -v "from engine" | sort -u
```

Should show only `copy`, `json`, `os`, `typing`.

## The rollback trap (read this before touching state)

Ren'Py lets players scroll backward through dialogue. It implements this by
replacing Python's built-in containers with revertable versions — a `dict` in
the store becomes a `RevertableDict` and rolls back correctly.

**A custom class instance does not.**

If game state were a dataclass, rolling back three lines would rewind the
dialogue but *not* trust, affection, or flags. The player would undo a choice
and keep its consequences. That bug is nearly impossible to trace from the
symptom.

So state is plain dicts, lists, strings, numbers, and booleans — nothing else.
No sets, no tuples, no objects. See `engine/state.py`.

This is the single most important constraint in the codebase. It's also why
`effects_engine.py` returns new dicts rather than mutating.

## Save compatibility

Ren'Py saves the entire store, so game state persists for free. But when someone
adds a meter, **old saves won't have it** and the game crashes on load.

`engine_bridge.rpy` has an `after_load:` label that patches missing keys onto
old saves. Add to it whenever you add a field. Cheap now, miserable after a
playtest round.

## Why JSON *and* .rpy

`.rpy` is a good dialogue format but can't be validated — nothing catches a typo
in an effect name or a jump to a renamed label until someone hits it.

So chapter JSON is the source of truth for **structure** (scenes, choices,
conditions, effects) and gets validated; `tools/transpile.py` generates real
Ren'Py labels from it. Presentation (sprites, music, transitions) is
hand-written in separate overlay files the transpiler never touches.

Writers get validation. Ren'Py keeps its native features. The transpiler refuses
to run on an invalid chapter, so broken branches can't reach the game.

## What the FastAPI server is for now

Not the game. `server/` is optional dev tooling:

- chapter/NPC validation and skill-coverage reports in a browser
- **playtest telemetry** — which choices real kids actually make
- an optional cloud-save backend if you ever ship a web build

Delete the folder and the game still works. Keep the game's own dependency
count at zero.

## Data flow, end to end

```
1. Ren'Py hits `label chapter_01_lunch_002`  (generated from JSON)
2. enter_scene() applies scene-level effects
3. chapter_overlay_lunch_002 sets background/sprites  (hand-written)
4. menu shows choices; choice_available() hides gated ones
5. player picks -> apply() -> effects_engine.apply_choice()
      splits effects across the four engines, returns a NEW state dict
6. show_choice_feedback() displays the delta
7. jump to next label
```

At no point does anything touch a disk or a network.
