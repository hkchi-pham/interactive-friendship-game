#!/usr/bin/env python3
"""
=============================================================================
MEMBER 4 — HEADLESS SIMULATOR
=============================================================================
Plays a chapter with no Ren'Py, no server, no art. This is the fastest
feedback loop the team has — use it constantly.

    python tools/simulate.py                          # play chapter 1 by hand
    python tools/simulate.py --auto A,A,B,C           # scripted playthrough
    python tools/simulate.py --compare                # run the branch matrix
    python tools/simulate.py --validate               # lint everything
=============================================================================
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine import dialogue_engine as de       # noqa: E402
from engine import npc_data                     # noqa: E402
from engine import state as st                  # noqa: E402
from engine import effects_engine as fx         # noqa: E402
from engine import relationship_engine as rel_engine  # noqa: E402
from engine import growth_engine                # noqa: E402


def new_state(player_name="Alex", variant="An"):
    npcs = npc_data.load_npcs()
    state = st.new_game_state(player_name)
    for key in npcs:
        st.ensure_relationship(state, key)
    return state, npcs, {"an_lan": variant}


def play(chapter_id="chapter_01", auto=None, verbose=True):
    chapter = de.load_chapter(chapter_id)
    state, npcs, variants = new_state()
    names = npc_data.display_names(npcs, variants)
    queue = list(auto) if auto else None

    scene_id = chapter["start_scene"]
    visited = []

    while scene_id:
        scene = de.resolve_scene(chapter, scene_id, st.condition_view(state))
        if scene is None:
            break
        visited.append(scene["scene_id"])
        state["scene_id"] = scene["scene_id"]
        state = fx.apply_scene_entry(state, scene, npcs)

        speaker = scene.get("speaker", "")
        who = state["player_name"] if speaker == "player" else names.get(speaker, speaker)
        if verbose:
            print("\n[%s] %s:" % (scene["scene_id"], who))
            print("  " + de.render_text(scene["text"], state["player_name"], names))

        choices = de.get_choices(scene, st.condition_view(state))
        if not choices:
            break

        if queue is not None:
            pick = queue.pop(0) if queue else choices[0]["id"]
            chosen = next((c for c in choices if c["id"] == pick), choices[0])
            if verbose:
                print("  -> [%s/%s] %s" % (
                    chosen["id"], chosen["style"],
                    de.render_text(chosen["text"], state["player_name"], names)))
        else:
            for c in choices:
                print("   %s) [%s] %s" % (
                    c["id"], c["style"],
                    de.render_text(c["text"], state["player_name"], names)))
            raw = input("  choose: ").strip().upper()
            chosen = next((c for c in choices if c["id"] == raw), None)
            if chosen is None:
                print("  invalid")
                visited.pop()
                continue

        state = fx.apply_choice(state, chosen, npcs)
        scene_id = de.move_to_next_scene(scene, chosen["id"])

    goals = de.evaluate_goals(chapter, st.condition_view(state))
    return state, visited, goals, npcs


def report(state, visited, goals, npcs, chapter):
    print("\n" + "=" * 64)
    print("END OF CHAPTER — %d scenes" % len(visited))
    all_goals = [g["id"] for g in chapter.get("goals", [])]
    print("goals: %d/%d  %s" % (len(goals), len(all_goals), goals))

    print("\nMETERS")
    for name, value in state["meters"].items():
        print("  %-22s%6.1f  %s" % (name, value, "#" * int(value / 5)))

    print("\nSKILL XP")
    for name, xp in sorted(state["skills"].items(), key=lambda kv: -kv[1]):
        if xp:
            print("  %-26s%4d  (lvl %d)" % (name, xp, growth_engine.skill_level(xp)))

    print("\nRELATIONSHIPS")
    for key, summary in fx.relationship_summary(state, npcs).items():
        r = state["relationships"][key]
        tags = []
        if summary["toxic"]:
            tags.append("TOXIC")
        if summary["healthy"]:
            tags.append("healthy")
        if summary["needs_repair"]:
            tags.append("needs repair")
        if r["is_blocked"]:
            tags.append("BLOCKED")
        print("  %-10s aff=%5.1f trust=%5.1f tens=%5.1f  %-13s %s" % (
            key, r["affection"], r["trust"], r["tension"],
            summary["label"], ("[" + ", ".join(tags) + "]") if tags else ""))

    print("\nEMOTIONS  " + "  ".join("%s=%.0f" % (k, v) for k, v in state["emotions"].items()))
    print("FLAGS     " + (", ".join(k for k, v in state["flags"].items() if v) or "none"))


BRANCHES = {
    "conform to Felix":      "A,A,A,A,A,A,A,A,A,A,A,A,A,A,A,A,A,A",
    "hold your values":      "A,A,A,A,B,A,A,A,A,B,A,B,A,A,B,C,B,B",
    "values, then grovel":   "A,A,A,A,B,A,A,A,A,B,A,B,A,A,B,A,A,A,A",
    "skip class with Felix": "A,A,A,A,A,A,A,B,A,C,A,A,B,A,A,A,A",
}


def compare():
    chapter = de.load_chapter("chapter_01")
    rows = []
    for label, seq in BRANCHES.items():
        state, visited, goals, npcs = play(auto=seq.split(","), verbose=False)
        summary = fx.relationship_summary(state, npcs)
        rows.append({
            "label": label,
            "self_respect": state["meters"]["self_respect"],
            "reputation": state["meters"]["reputation"],
            "quality": state["meters"]["relationship_quality"],
            "xp": sum(state["skills"].values()),
            "goals": len(goals),
            "toxic": sum(1 for v in summary.values() if v["toxic"]),
            "healthy": sum(1 for v in summary.values() if v["healthy"]),
            "top": ", ".join(growth_engine.dominant_skills(state["skills"], 2)),
        })

    print("\nBRANCH COMPARISON — chapter_01")
    print("-" * 104)
    print("%-22s %7s %6s %8s %5s %6s %6s %7s  %s" % (
        "branch", "self_r", "rep", "quality", "xp", "goals", "toxic", "healthy", "top skills"))
    print("-" * 104)
    for r in rows:
        print("%-22s %7.0f %6.0f %8.1f %5d %6d %6d %7d  %s" % (
            r["label"], r["self_respect"], r["reputation"], r["quality"],
            r["xp"], r["goals"], r["toxic"], r["healthy"], r["top"]))
    print("-" * 104)
    print("\nRead this table as a design check, not a test result. The healthy")
    print("branch should win on xp/goals/healthy and LOSE on reputation. If")
    print("conforming ever wins on skill XP, the chapter is teaching the wrong")
    print("thing and the effects need rebalancing.")


def validate_all():
    problems = []
    npc_problems = npc_data.validate_npcs()
    problems += ["npcs.json: " + p for p in npc_problems]

    chapters_dir = os.path.join(ROOT, "chapters")
    for filename in sorted(os.listdir(chapters_dir)):
        if not filename.endswith(".json") or filename == "npcs.json":
            continue
        cid = filename[:-5]
        chapter = de.load_chapter(cid, use_cache=False)
        problems += ["%s: %s" % (cid, p) for p in de.validate_chapter(chapter)]

    if problems:
        print("%d problem(s):" % len(problems))
        for p in problems:
            print("  -", p)
        return 1
    print("All chapters and NPC data valid.")
    return 0


if __name__ == "__main__":
    if "--validate" in sys.argv:
        sys.exit(validate_all())
    if "--compare" in sys.argv:
        compare()
        sys.exit(0)

    auto = None
    if "--auto" in sys.argv:
        auto = sys.argv[sys.argv.index("--auto") + 1].split(",")
    chapter = de.load_chapter("chapter_01")
    s, v, g, n = play(auto=auto, verbose=(auto is None or "--quiet" not in sys.argv))
    report(s, v, g, n, chapter)
