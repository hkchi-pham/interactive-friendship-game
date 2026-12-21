#!/usr/bin/env python3
"""
=============================================================================
MEMBER 4 — CHAPTER TRANSPILER (JSON -> Ren'Py .rpy)
=============================================================================
    python tools/transpile.py                       # all chapters
    python tools/transpile.py chapter_01            # one chapter
    python tools/transpile.py --out ../MyGame/game  # write into a Ren'Py project

WHY A TRANSPILER INSTEAD OF PICKING ONE FORMAT:

Ren'Py's .rpy IS a dialogue format, and a good one — transitions, character
sprites, voice, translations, and the built-in menu system all come free.
Writing an interpreter that reads JSON at runtime and drives Ren'Py through
renpy.say()/renpy.display_menu() throws all of that away and fights the engine.

But hand-written .rpy can't be validated. Nothing stops a writer typing
`trust: 5` on a character who doesn't exist, or jumping to a label that was
renamed, until someone hits it in a playtest.

So: JSON stays the source of truth for STRUCTURE (scenes, choices, conditions,
effects) and gets validated. The transpiler generates .rpy for PRESENTATION.
Writers get validation; Ren'Py gets native labels.

RULE: never hand-edit the generated .rpy files. Edit the JSON and re-run.
Generated files carry a header saying so.

Presentation (sprites, backgrounds, transitions, music) lives in a separate
hand-written overlay file per chapter — see docs/MEMBER_3_GUIDE.md.
=============================================================================
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine import dialogue_engine as de  # noqa: E402
from engine import npc_data  # noqa: E402

HEADER = """\
# ============================================================
# GENERATED FILE — DO NOT EDIT BY HAND
# Source: chapters/{source}
# Regenerate: python tools/transpile.py {chapter}
# Edits here are overwritten on the next build.
# ============================================================

"""


def esc_renpy(text):
    """
    Escape for a literal Ren'Py say-string. Ren'Py treats [ as variable
    interpolation and { as a text tag, so both must be doubled.
    """
    return (text.replace("\\", "\\\\").replace('"', '\\"')
                .replace("[", "[[").replace("{", "{{"))


def esc_py(text):
    """Escape for a Python string literal inside a `$` line. No Ren'Py doubling."""
    return text.replace("\\", "\\\\").replace('"', '\\"')


def has_placeholder(text):
    return "{" in text and "}" in text


def emit_line(text, speaker_expr, out, indent="    "):
    """
    Emit one line of dialogue.

    Text containing {player} or {an_lan} must be resolved by say_text() at
    runtime BEFORE Ren'Py sees it — otherwise Ren'Py reads the braces as text
    tags and either crashes or prints them literally. Resolved text is then
    interpolated with [_line].
    """
    if has_placeholder(text):
        out.append('%s$ _line = say_text("%s")' % (indent, esc_py(text)))
        body = "[_line]"
    else:
        body = esc_renpy(text)
    out.append("%s%s \"%s\"" % (indent, speaker_expr, body))


def label_name(chapter_id, scene_id):
    return "%s_%s" % (chapter_id, scene_id)


def emit_scene(chapter_id, scene, out):
    sid = scene["scene_id"]
    stype = scene.get("type", "dialogue")
    speaker = scene.get("speaker", "")

    out.append("label %s:" % label_name(chapter_id, sid))

    if scene.get("dev_note"):
        out.append("    # NOTE: %s" % scene["dev_note"].replace("\n", " "))

    # Conditional scenes redirect to their fallback.
    if scene.get("conditions"):
        target = scene.get("fallback_scene")
        if target and target != "END":
            out.append('    if not scene_available("%s", "%s"):' % (chapter_id, sid))
            out.append("        jump %s" % label_name(chapter_id, target))
        else:
            out.append('    if not scene_available("%s", "%s"):' % (chapter_id, sid))
            out.append("        return")

    out.append('    $ enter_scene("%s", "%s")' % (chapter_id, sid))
    out.append('    call chapter_overlay_%s from _cw_%s' % (sid, sid.replace("-", "_")))

    # The dialogue line itself.
    text = scene["text"]
    if speaker == "player":
        emit_line(text, "pc", out)
    elif speaker == "system":
        emit_line(text, "", out)
    elif stype == "inner_thought":
        emit_line(text, "pc_thought", out)
    else:
        out.append('    $ _spk = npc_name("%s")' % speaker)
        emit_line(text, "_spk", out)

    # Minigames hand off to a Ren'Py label the team writes by hand.
    if stype == "minigame":
        game = scene.get("minigame", "unknown")
        out.append("    # minigame: %s — implement label minigame_%s" % (game, game))
        out.append("    call minigame_%s from _mg_%s" % (game, sid.replace("-", "_")))
        out.append('    $ minigame_result("%s", "%s", _return)' % (chapter_id, sid))

    choices = scene.get("choices", [])
    if not choices:
        out.append("    return")
        out.append("")
        return

    # Single choice = no menu, just continue.
    if len(choices) == 1 and not choices[0].get("conditions"):
        choice = choices[0]
        out.append('    $ _delta = apply("%s", "%s", "%s")' % (chapter_id, sid, choice["id"]))
        nxt = choice.get("next_scene")
        if nxt and nxt != "END":
            out.append("    jump %s" % label_name(chapter_id, nxt))
        else:
            out.append("    jump %s_complete" % chapter_id)
        out.append("")
        return

    out.append("    menu:")
    for choice in choices:
        cond = ""
        if choice.get("conditions"):
            cond = ' if choice_available("%s", "%s", "%s")' % (chapter_id, sid, choice["id"])
        ctext = choice["text"]
        if has_placeholder(ctext):
            out.append('        $ _c_%s = say_text("%s")' % (choice["id"], esc_py(ctext)))
            out.append('        "[_c_%s]"%s:' % (choice["id"], cond))
        else:
            out.append('        "%s"%s:' % (esc_renpy(ctext), cond))
        if choice.get("dev_note"):
            out.append("            # NOTE: %s" % choice["dev_note"].replace("\n", " "))
        cost = choice.get("stamina_cost", 0)
        if cost:
            out.append("            # stamina cost: %d" % cost)
        out.append('            $ _delta = apply("%s", "%s", "%s")' % (chapter_id, sid, choice["id"]))
        out.append("            call show_choice_feedback(_delta) from _fb_%s_%s"
                   % (sid.replace("-", "_"), choice["id"]))
        nxt = choice.get("next_scene")
        if nxt and nxt != "END":
            out.append("            jump %s" % label_name(chapter_id, nxt))
        else:
            out.append("            jump %s_complete" % chapter_id)
    out.append("")


def transpile(chapter_id, chapters_dir, out_dir):
    chapter = de.load_chapter(chapter_id, use_cache=False)

    problems = de.validate_chapter(chapter)
    if problems:
        print("REFUSING to transpile %s — %d validation problem(s):" % (chapter_id, len(problems)))
        for problem in problems:
            print("   -", problem)
        return False

    out = [HEADER.format(source="%s.json" % chapter_id, chapter=chapter_id)]
    out.append("# %s — %s" % (chapter.get("title", chapter_id), chapter.get("focus", "")))
    out.append("")
    out.append("label %s:" % chapter_id)
    out.append("    jump %s" % label_name(chapter_id, chapter["start_scene"]))
    out.append("")

    for scene in chapter["scenes"]:
        emit_scene(chapter_id, scene, out)

    # Chapter end: report goals.
    out.append("label %s_complete:" % chapter_id)
    out.append('    $ _goals = chapter_goals("%s")' % chapter_id)
    out.append("    call chapter_summary(_goals) from _cs_%s" % chapter_id)
    out.append("    $ end_day()")
    out.append("    return")
    out.append("")

    # Stub overlay labels so the generated file runs before art exists.
    out.append("")
    out.append("# ---- presentation hooks ----")
    out.append("# These are stubs. Override them in chapters/%s_overlay.rpy" % chapter_id)
    out.append("# with backgrounds, sprites, transitions and music.")
    existing = set()
    overlays_dir = os.path.join(ROOT, "renpy_game", "overlays")
    if os.path.isdir(overlays_dir):
        for filename in os.listdir(overlays_dir):
            if filename.endswith(".rpy"):
                with open(os.path.join(overlays_dir, filename), encoding="utf-8") as overlay:
                    for line in overlay:
                        line = line.strip()
                        if line.startswith("label chapter_overlay_"):
                            existing.add(line[len("label "):].split(":")[0].strip())
    for scene in chapter["scenes"]:
        label = "chapter_overlay_%s" % scene["scene_id"]
        if label in existing:
            continue
        out.append("label %s:" % label)
        out.append("    return")
    out.append("")

    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "%s.rpy" % chapter_id)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(out))

    scenes = len(chapter["scenes"])
    choices = sum(len(s.get("choices", [])) for s in chapter["scenes"])
    print("  %s -> %s  (%d scenes, %d choices)" % (chapter_id, path, scenes, choices))
    return True


def main():
    argv = sys.argv[1:]
    out_dir = os.path.join(ROOT, "renpy_game", "generated")
    if "--out" in argv:
        idx = argv.index("--out")
        out_dir = argv[idx + 1]
        # Drop the flag AND its value, or the path is mistaken for a chapter id.
        argv = argv[:idx] + argv[idx + 2:]
    args = [a for a in argv if not a.startswith("--")]

    chapters_dir = os.path.join(ROOT, "chapters")
    if args:
        ids = args
    else:
        ids = sorted(
            f[:-5] for f in os.listdir(chapters_dir)
            if f.endswith(".json") and f != "npcs.json"
        )

    print("Transpiling %d chapter(s) -> %s" % (len(ids), out_dir))
    npc_problems = npc_data.validate_npcs()
    if npc_problems:
        print("NPC data problems:")
        for problem in npc_problems:
            print("   -", problem)
        return 1

    ok = all(transpile(cid, chapters_dir, out_dir) for cid in ids)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
