"""Member 2's engine. Run: python -m pytest tests/ -q"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine import relationship_engine as re
from engine import state as st
from engine import npc_data

FELIX = {"forgiveness": 20, "manipulation": 75, "conflict_sensitivity": 30, "guardedness": 55,
         "style_affinity": {"aggressive": 1.4, "boundary": 0.3}}
AN_LAN = {"forgiveness": 70, "manipulation": 5, "conflict_sensitivity": 65, "guardedness": 60,
          "style_affinity": {"empathy": 1.5, "aggressive": 0.3}}


def test_guarded_npcs_give_trust_slowly():
    open_npc = {"guardedness": 0}
    assert re.increase_trust(20, 10, open_npc) > re.increase_trust(20, 10, {"guardedness": 100})


def test_forgiving_npcs_lose_trust_slowly():
    assert re.decrease_trust(50, 20, {"forgiveness": 90}) > re.decrease_trust(50, 20, {"forgiveness": 0})


def test_felix_is_asymmetric():
    """The Frenemy: hard to gain trust with, easy to lose it. That's the trap."""
    gained = re.increase_trust(50, 10, FELIX) - 50
    lost = 50 - re.decrease_trust(50, 10, FELIX)
    assert lost > gained


def test_compatibility_scales_both_directions():
    """An NPC who loves humour is also hurt more by cruel humour — no free wins."""
    assert re.apply_compatibility(10, FELIX, "aggressive") == 14.0
    assert re.apply_compatibility(-10, FELIX, "aggressive") == -14.0
    assert re.apply_compatibility(10, FELIX, "boundary") == 3.0


def test_tension_suppresses_affection():
    calm = re.calculate_affection(80, 80, 80, 0)
    tense = re.calculate_affection(80, 80, 80, 60)
    assert tense < calm - 20


def test_charm_alone_cannot_buy_depth():
    """High comfort + low trust must not reach Close Friend. Depth, not popularity."""
    affection = re.calculate_affection(trust=20, respect=40, comfort=100, tension=0)
    assert affection >= 60
    assert re.calculate_friendship_level(affection, trust=20, tension=0) <= 2


def test_best_friend_requires_low_tension():
    aff = re.calculate_affection(90, 90, 90, 0)
    assert re.calculate_friendship_level(aff, trust=90, tension=10) == 4
    assert re.calculate_friendship_level(aff, trust=90, tension=50) < 4


def test_hard_set_bypasses_personality():
    """Scripted story beats land exactly as written."""
    rel = st.new_relationship()
    rel["trust"] = 80
    out = re.apply_deltas(rel, {"trust": {"set": 0}}, FELIX, "boundary")
    assert out["trust"] == 0


def test_apology_needs_responsibility():
    good = re.score_apology(["acknowledge", "validate", "responsibility", "repair", "commit"])
    dodged = re.score_apology(["acknowledge", "validate", "repair", "commit"])
    assert good[0] > 0.9
    assert dodged[0] <= 0.45


def test_apology_order_matters():
    right = re.score_apology(["acknowledge", "validate", "responsibility", "repair", "commit"])[0]
    scrambled = re.score_apology(["commit", "repair", "responsibility", "validate", "acknowledge"])[0]
    assert right > scrambled


def test_repair_has_diminishing_returns():
    """Stops the player from spamming apologies to erase consequences."""
    rel = st.new_relationship(); rel["tension"] = 80; rel["trust"] = 10
    first, _ = re.apply_repair(rel, AN_LAN, 0.9)
    second, _ = re.apply_repair(first, AN_LAN, 0.9)
    gain1 = first["trust"] - rel["trust"]
    gain2 = second["trust"] - first["trust"]
    assert gain2 < gain1


def test_bad_apology_makes_it_worse():
    rel = st.new_relationship(); rel["tension"] = 50
    out, outcome = re.apply_repair(rel, FELIX, 0.2)
    assert outcome == "rejected"
    assert out["tension"] > rel["tension"]


def test_unforgiving_npc_repairs_less():
    rel = st.new_relationship(); rel["tension"] = 70
    felix_fixed, _ = re.apply_repair(rel, FELIX, 0.9)
    anlan_fixed, _ = re.apply_repair(rel, AN_LAN, 0.9)
    assert anlan_fixed["tension"] < felix_fixed["tension"]


def test_toxic_detection_catches_frenemy():
    """High affection + low trust + manipulative NPC = the pattern to teach."""
    rel = st.new_relationship()
    rel.update({"trust": 20, "respect": 50, "comfort": 90, "tension": 10, "has_met": True})
    re.recalculate(rel)
    assert re.is_toxic(rel, FELIX)
    assert not re.is_toxic(rel, AN_LAN)   # same numbers, non-manipulative NPC


def test_toxic_relationships_score_zero_quality():
    rel = st.new_relationship()
    rel.update({"trust": 20, "respect": 50, "comfort": 95, "tension": 10, "has_met": True})
    re.recalculate(rel)
    npcs = {"felix": dict(FELIX, key="felix"), "an_lan": dict(AN_LAN, key="an_lan")}
    assert re.relationship_quality_score({"felix": rel}, npcs) == 0.0


def test_quality_rewards_depth_over_breadth():
    """One real friend must beat five shallow acquaintances."""
    def make(trust, comfort):
        r = st.new_relationship()
        r.update({"trust": trust, "respect": trust, "comfort": comfort, "has_met": True})
        return re.recalculate(r)

    deep = {"an_lan": make(85, 85)}
    shallow = {"n%d" % i: make(25, 35) for i in range(5)}
    npcs = {k: dict(AN_LAN) for k in list(deep) + list(shallow)}
    assert re.relationship_quality_score(deep, npcs) > re.relationship_quality_score(shallow, npcs)


def test_adults_excluded_from_quality():
    r = st.new_relationship()
    r.update({"trust": 90, "respect": 90, "comfort": 90, "has_met": True})
    re.recalculate(r)
    assert re.relationship_quality_score({"ms_lenna": r}, {"ms_lenna": {"is_adult": True}}) == 0.0


def test_real_npc_data_is_valid():
    assert npc_data.validate_npcs() == []


def test_felix_and_anlan_are_mirrors():
    """The roster must actually differentiate, or compatibility is decoration."""
    npcs = npc_data.load_npcs()
    f = npc_data.compatibility_report("felix", npcs)
    a = npc_data.compatibility_report("an_lan", npcs)
    assert f["is_frenemy_risk"] and not a["is_frenemy_risk"]
    assert "boundary" in f["responds_badly_to"]
    assert "boundary" in a["responds_well_to"]
