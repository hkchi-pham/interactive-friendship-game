# Member 1 — Guide

**You own:** Social Stamina, Growth Meters, Emotional State, Skill XP, Reflection.

**Your files** (nobody else edits these):
```
engine/stamina_engine.py
engine/growth_engine.py
engine/emotion_engine.py
```

They already contain **working baseline code** so the game runs today. Your job
is to replace the placeholder numbers with designed ones and finish the TODOs.
Nothing is precious — change any number you want.

---

## Start here (15 minutes)

```bash
cd friendship-game
python3 tools/simulate.py --auto A,A,A,A,B,A,A,A,A,B,A,B,A,A,B,C,B,B
```

That plays all of Chapter 1 and prints every meter, skill, and emotion at the
end. Now open `engine/stamina_engine.py`, change a number, and run it again.
That loop — edit, run, read the numbers — is your whole workflow. You never
need Ren'Py, and you never need to wait for anyone else.

Then run the branch comparison:

```bash
python3 tools/simulate.py --compare
```

This is your balance dashboard. It plays four different paths through Chapter 1
and shows what each one does to the meters.

---

## The one rule

**Your functions are pure. Values in, values out.**

```python
def spend_stamina(current, cost):
    return _clamp(current - abs(cost))
```

No database. No file reading. No `import renpy`. No reaching into the game
state dict. You get numbers, you return numbers.

Why: it means you can test any function in one line, the engine can be copied
into Ren'Py with no dependencies, and you will never have a merge conflict with
Members 2, 3, or 4.

If you find yourself needing to read something you weren't passed — say, the
player's flags — don't reach for it. Ask Member 4 to pass it in as an argument.

---

## The contract (do not change these signatures)

`engine/effects_engine.py` calls these by name. Renaming one breaks the game.

**stamina_engine.py**
```python
spend_stamina(current, cost)      -> float
recover_stamina(current, amount)  -> float
sleep(current)                    -> float
can_afford(current, cost)         -> bool
exhaustion_level(current)         -> "ok" | "tired" | "drained" | "empty"
```

**growth_engine.py**
```python
update_meter(current, delta, low, high)  -> float
gain_skill_xp(current_xp, amount)        -> int
skill_level(xp)                          -> int
decay_meters(meters_dict)                -> dict
reflection_rewards(prompt_id, choice_id, game_state) -> effects dict
```

**emotion_engine.py**
```python
apply_emotional_effects(state, effects)  -> dict
decay_emotional_state(state, rate)       -> dict
dominant_emotion(state)                  -> str
emotional_modifiers(state)               -> dict
```

You can add as many new functions as you like. Just don't rename or remove
these, and don't change what they return.

---

## Where meter names live

`engine/constants.py` — one table, five columns:

```python
PLAYER_METERS = {
    # name              (min, max, visible, decay_per_day, starting_value)
    "social_stamina":   (0, 100, True,  0,   100.0),
    "self_respect":     (0, 100, False, 0,    50.0),
    ...
}
```

**Adding a meter:** add the row here first, then use it. The chapter validator
reads this table and will reject any chapter JSON that references a meter you
haven't declared — that's deliberate, it catches typos before playtesting.

Same for `SKILLS` (the 11 psychological skills) and `EMOTIONS`.

Tell the team when you add one, because Member 4 has to add a matching line to
the `after_load` block in `renpy_game/engine_bridge.rpy` or old saves crash.

---

## Your five real tasks

### 1. Fill in the design table

It's in the docstring at the top of `growth_engine.py`, half-empty:

```
  Meter              Changes on              Min Max Visible Decay  Gameplay effect
  self_respect       assertive & boundary     0  100  no      no     ??? TODO
  reputation         public choices           0  100  yes     -0.5   ??? TODO
```

The "Gameplay effect" column is the important one and it's the one that's
blank. A meter that doesn't change what the player can *do* is just a number on
a screen. For each meter, answer: what does a low value stop the player from
doing, and what does a high value unlock?

Keep the table in the docstring rather than a separate document. Design docs
drift from code; docstrings get read when someone edits the function.

### 2. Fix the self_respect ceiling

Run `python3 tools/simulate.py --compare`. The "hold your values" branch ends
Chapter 1 with self_respect at **100 — the maximum, on day one.** There are ten
more chapters and no headroom left.

Two ways to fix it, your call:
- Scale every self_respect delta in the chapter JSON down (needs Member 3)
- Make the meter resist change as it climbs — diminishing returns inside
  `update_meter`. This is self-contained in your file, so probably better.

### 3. Finish `reflection_rewards()`

This is the most important function you own and it currently returns `{}`.

The design doc's whole loop is *experience → choice → consequence → reflection
→ growth*. Right now the reflection rewards are hardcoded in the chapter JSON,
which means the game gives the same XP no matter what the player actually did.

You get `game_state`, which includes:
- `game_state["history"]` — the last 50 choices with their styles
- `game_state["flags"]` — every story flag set

So you can check whether the player's reflection *matches their behaviour*.
Someone who bullied An/Lan all day and then picks "I stood up for what I
believe" should not get the same reward as someone who actually did.

Suggested principle: **reward honest self-assessment more than flattering
self-assessment.** That's the psychological skill the reflection phase exists
to train.

### 4. Make low stamina actually matter

The design doc is specific: at zero stamina the player should be *more likely
to respond passively or aggressively* and should *misread messages more
negatively*.

`exhaustion_level()` already returns a state. Nothing consumes it yet. Decide
what it does — the honest options are:

- **Hide** healthy choices when exhausted. Simple, but frustrating and it hides
  content from players.
- **Show them greyed out** with a reason: *"You're too drained to say this
  calmly right now."* More work, but it teaches the actual lesson — that
  regulation comes before communication — instead of just punishing.

I'd push for the second. Talk to Member 3, since it changes how choices render.

### 5. Same for emotions

`emotional_modifiers()` returns `{"locked_styles": []}` and nothing fills it.
When anger is above 75, should "assertive" be available? Probably not — that's
the point of impulse control. Decide the thresholds.

---

## Testing your work

Add tests to `tests/test_growth_engine.py`. Copy the style from
`tests/test_relationship_engine.py` — Member 2's engine has 19 tests, and they
test *design intent*, not just arithmetic:

```python
def test_charm_alone_cannot_buy_depth():
    """High comfort + low trust must not reach Close Friend."""
```

That's the kind of test worth writing. Not `assert 2 + 2 == 4`, but "the game
must not teach the wrong lesson." For you that might be:

```python
def test_exhaustion_makes_healthy_choices_harder_not_impossible():
def test_self_respect_cannot_max_out_in_one_chapter():
def test_dishonest_reflection_pays_less_than_honest_one():
```

Run everything with:
```bash
python3 -m pytest tests/ -q
```

---

## What you should not do

- Don't edit `chapters/*.json` — that's Member 3's. If a chapter's numbers are
  wrong, tell them what to change.
- Don't edit `engine/effects_engine.py` — that's Member 4's integration layer.
  If you need it to call something new, ask.
- Don't import anything outside the standard library. The engine package is
  copied into Ren'Py and can't pip-install.
- Don't store state in module-level variables. Two functions sharing a global
  will break Ren'Py's rollback in ways that take days to find.

## Before you push

```bash
python3 -m pytest tests/ -q
python3 tools/simulate.py --validate
python3 tools/simulate.py --compare     # eyeball the numbers
```
