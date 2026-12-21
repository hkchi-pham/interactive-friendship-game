# Dev server (optional)

**Ren'Py does not need this to run.** The game imports `engine/` directly as
Python; there is no HTTP call anywhere in the shipped game.

This server exists for three things the team needs during development:

1. **Authoring tools** — validate chapters, browse NPC compatibility, and view
   the branch-comparison table in a browser instead of a terminal.
2. **Playtest telemetry** — when you run sessions with real kids, the Ren'Py
   build can POST anonymised choice logs here so you can see which branches
   people actually take and where the balance is off.
3. **A save backend if you ever ship to web.** Ren'Py's web build has weak
   local storage; if that becomes a problem, the SQLAlchemy models are here.

If you never need those three things, you can delete this whole folder and the
game still works. Keep the dependency list in the game itself at zero.

## Run

```bash
pip install -r server/requirements.txt
uvicorn server.main:app --reload
```

http://127.0.0.1:8000/docs
