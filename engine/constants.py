"""
Single source of truth for names used across the whole project.

WHY THIS FILE EXISTS: the design doc lists 11 psychological skills, 8 dialogue
styles, and a pile of meters. If Member 1 spells it "emotional_regulation",
Member 2 spells it "emotionalRegulation", and Member 3 writes "emo_reg" in a
chapter JSON, everything silently breaks. Everyone imports from here.

If you need a new skill / style / flag, add it HERE first, then use it.
"""

# ---------------------------------------------------------------------------
# The 11 psychological skills from Game_objectives_and_psychological_skills.md
# Each has its own XP pool. This replaces the single generic "xp" number —
# the whole point of the game is tracking WHICH skill the child is growing.
# ---------------------------------------------------------------------------
SKILLS = (
    "self_identity",            # Kỹ năng Định vị Giá trị bản thân
    "social_networking",        # Tìm kiếm bạn bè tiềm năng, giới thiệu bản thân
    "assertive_communication",  # Giao tiếp quyết đoán
    "boundary_setting",         # Thiết lập và duy trì ranh giới
    "empathy",                  # Thấu cảm và phân tích bối cảnh
    "conflict_resolution",      # Giải quyết xung đột hợp tác
    "emotional_regulation",     # Kiểm soát xung động và điều tiết cảm xúc
    "critical_thinking",        # Tư duy phản biện trong xã hội
    "resilience",               # Phục hồi sau tổn thương
    "digital_etiquette",        # Sử dụng mạng xã hội thông minh
    "help_seeking",             # Tìm kiếm sự trợ giúp
)

# ---------------------------------------------------------------------------
# Dialogue styles. The design doc's core loop is Passive / Aggressive /
# Assertive; the extended set below covers the rest of member 3's list.
# Every choice in a chapter JSON MUST be tagged with one of these.
# ---------------------------------------------------------------------------
STYLES = (
    "assertive",
    "passive",
    "aggressive",
    "boundary",
    "empathy",
    "apology",
    "humour",
    "ignore",
    "neutral",   # for non-social choices (e.g. "do the work")
)

# Styles the game treats as psychologically healthy. Used for auto-awarding
# skill XP so writers don't have to hand-specify XP on every single choice.
HEALTHY_STYLES = ("assertive", "boundary", "empathy", "apology")

# Automatic skill XP granted by style, on top of whatever the choice's
# explicit `effects` block says. Tune these during playtesting.
STYLE_SKILL_XP = {
    "assertive": {"assertive_communication": 3, "self_identity": 1},
    "boundary":  {"boundary_setting": 3, "self_identity": 2},
    "empathy":   {"empathy": 3},
    "apology":   {"conflict_resolution": 2, "emotional_regulation": 1},
    "passive":   {"self_identity": -1},
    "aggressive": {"emotional_regulation": -2},
    "ignore":    {},
    "humour":    {},
    "neutral":   {},
}

# ---------------------------------------------------------------------------
# Player meters (0-100 unless noted). "visible" = shown in the game UI.
# ---------------------------------------------------------------------------
PLAYER_METERS = {
    # name:                (min, max, visible, decay_per_day, starting_value)
    "social_stamina":      (0, 100, True,  0,   100.0),  # refills on sleep, no decay
    "self_respect":        (0, 100, False, 0,    50.0),  # doc's Self-Respect Meter
    "reputation":          (0, 100, True,  0.5,  50.0),  # script awards/deducts these
    "academics":           (0, 100, True,  0,    50.0),  # script's "intelligence points"
    "resilience_index":    (0, 100, False, 0,    50.0),
    "relationship_quality": (0, 100, False, 0,    0.0),  # depth, not popularity
}

# ---------------------------------------------------------------------------
# Emotional state dimensions (0-100, baseline 50).
# ---------------------------------------------------------------------------
EMOTIONS = ("joy", "anxiety", "anger", "sadness", "loneliness")

# ---------------------------------------------------------------------------
# Daily loop phases, from the design doc's "Daily Gameplay Loop".
# ---------------------------------------------------------------------------
PHASES = ("morning", "school", "after_school", "reflection")

# ---------------------------------------------------------------------------
# Clubs (Friendship Matching Engine)
# ---------------------------------------------------------------------------
CLUBS = ("art", "debate", "sports", "coding", "music", "volunteering", "theatre")

# ---------------------------------------------------------------------------
# Relationship variables owned by Member 2.
# ---------------------------------------------------------------------------
RELATIONSHIP_VARS = ("trust", "respect", "comfort", "tension", "affection")


def is_skill(name: str) -> bool:
    return name in SKILLS


def is_player_meter(name: str) -> bool:
    return name in PLAYER_METERS


def is_emotion(name: str) -> bool:
    return name in EMOTIONS


def is_relationship_var(name: str) -> bool:
    return name in RELATIONSHIP_VARS
