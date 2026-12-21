# Design gaps found while implementing Chapter 1

Things that came up encoding the script into a real data structure. Most are
writing/design calls, not code — bring them to the next team meeting.

## 1. The chapter currently rewards conformity emotionally

Playthrough results, same chapter, two branches:

| | Conform to Felix | Hold your values |
|---|---|---|
| self_respect | 41 | 100 |
| reputation | 54 | 17 |
| total skill XP | 26 | 93 |
| goals met | 1 of 3 | 3 of 3 |
| sadness / loneliness | 58 / 55 | 70 / 65 |

The skills and goals reward the healthy path, which is right. But the *emotions*
punish it — standing up for An/Lan leaves the player lonelier and sadder than
conforming does. That's honest to real life, and arguably the point. Still,
if the chapter ends there, an 11-year-old's takeaway is "being brave felt worse."

**Recommendation:** the reflection scene needs to explicitly name the trade
("you lost something today, and you kept something too"), and Chapter 2 must
pay off the An/Lan relationship. Otherwise the emotional math teaches the
opposite of the intended lesson. This is a writing fix, not a code fix.

## 2. self_respect hits the 100 ceiling in one chapter

The values branch maxes it out on day one, so there's no headroom for 10 more
chapters. Either scale all self_respect deltas down by ~60%, or make the meter
harder to raise as it climbs (diminishing returns). Member 1's call.

## 3. Three of the eleven skills have no scenes

`digital_etiquette`, `help_seeking`, and `conflict_resolution` barely appear in
Chapter 1. I added one help-seeking branch (going to Ms. Lenna after the water
incident) marked `dev_note: ADDED BY BACKEND` — that's a placeholder, not a
writing decision. Someone should own it properly.

Suggested coverage plan so no skill is orphaned:

| Skill | Chapter that should train it |
|---|---|
| self_identity, boundary_setting | 1 (done) |
| digital_etiquette, critical_thinking | 2 — group chat misunderstanding |
| conflict_resolution, empathy | 3 — apology repair minigame with An/Lan |
| help_seeking, resilience | 4 — cyberbullying escalation |
| social_networking | 5 — clubs |

## 4. Felix's compatibility numbers encode a trap — on purpose

In `npcs.json`, Felix has `apology: 1.3` but `boundary: 0.3`. Apologising to
him works; standing up to him doesn't. That's a correct model of a manipulative
friend, and it's what makes him a "Frenemy" rather than just a bully.

The risk: the affection number goes up when the player debases themselves. If
the UI shows affection as a visible progress bar, the game is literally showing
a reward for self-abandonment. **Suggestion: don't show Felix's affection bar.**
Show the relationship as a descriptive label instead, and let self_respect be
the visible number. Worth a team decision before UI work starts.

## 5. The "retry" mechanic contradicts the design doc

The script says: if Felix blocks you, "give them an option to retry." The design
doc says the repair minigame exists specifically to prevent "reload save to
avoid consequences."

Implemented compromise: one retry per chapter, `used_retry` flag is set and
persists, and refusing the retry awards resilience XP. So retrying is allowed
but not free, and the game notices. Change it if the team disagrees.

## 6. Unresolved writing questions

- **An/Lan's name.** Modelled as `name_variants: ["An", "Lan"]` on one NPC.
  Is this one character whose gender the player picks, or two different
  characters? Affects pronouns in every line they appear in — decide now, it
  gets expensive later.
- **Hana calls Minh "disgusting" in period 3** and nothing happens. That's a
  ready-made bystander scenario (join in / stay silent / intervene) and it's
  free content — the scene already exists.
- **Felix's backstory with An/Lan** is marked "elaborated later." Gate it on
  `min_affection: {felix: 60}`, which the format already supports.
- **Chapter 1 has no club scene**, though clubs are one of the five core
  mechanics. An/Lan mentions them in dialogue — good hook for chapter 2.
- **Teachers have no affection system** (`is_adult: true`). Trust and respect
  only. Make sure the UI doesn't render friendship levels for them.


## 7. Added after the Ren'Py switch

- **Relationship depth is unreachable in one chapter.** No relationship in
  Chapter 1 reaches `is_healthy` (affection >= 45, trust >= 40). An/Lan peaks
  around 33. Either the gains are too small or friendship should take longer
  than a day — probably the latter, but Chapter 2 must then pay it off.
- **`relationship_quality` barely moves between branches** (12.7 to 14.1 across
  all four playthroughs). It isn't discriminating yet, for the same reason.
  Recheck once Chapter 2 exists rather than tuning it against one chapter.
- **Retry vs. Ren'Py rollback.** Ren'Py lets players scroll back and change any
  choice for free, which makes the scripted `retry_point` almost redundant and
  undermines the doc's "no reload-save to avoid consequences" principle.
  Options: disable rollback entirely (`config.rollback_enabled = False`), allow
  rollback but not past a choice, or accept it. This is a team decision and it
  affects the whole design — decide before playtesting.
