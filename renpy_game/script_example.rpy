# Example of wiring the game together. Adapt into your real script.rpy.

define pc = Character("[player_name]", color="#c8ffc8")
define pc_thought = Character(None, what_italic=True)

label start:
    python:
        player_name = renpy.input("What's your name?", length=16).strip() or "Alex"
    menu:
        "Who is your desk partner?"
        "An (he/him)":
            $ start_new_game(player_name, an_lan_variant="An")
        "Lan (she/her)":
            $ start_new_game(player_name, an_lan_variant="Lan")

    call chapter_01
    return


# Called after every choice — shows the player what changed.
# Member 1 and 3 should decide together how much to reveal. Showing raw
# affection numbers for a manipulative NPC teaches the wrong thing
# (see docs/DESIGN_GAPS.md), so this deliberately shows meters only.
label show_choice_feedback(delta):
    if delta and delta.get("meters"):
        python:
            _bits = []
            for _k, _v in delta["meters"].items():
                if _k in ("self_respect", "reputation", "academics"):
                    _bits.append("%s %+.0f" % (_k.replace("_", " "), _v))
            _msg = "   ".join(_bits)
        if _msg:
            centered "{size=-6}[_msg]{/size}"
    return


label chapter_summary(goals):
    python:
        _lines = []
        for _g in goals:
            _lines.append(("[X] " if _g["met"] else "[ ] ") + _g["description"])
        _summary = "\n".join(_lines)
    centered "{b}End of chapter{/b}\n\n[_summary]"
    return


# Minigame stubs — replace with real implementations.
# Must set _return to True (success) or False (failure).
label minigame_hall_navigation:
    "[Minigame placeholder: navigate the hallway]"
    return True

label minigame_word_unscramble:
    "[Minigame placeholder: unscramble the word]"
    return True
