"""Automated offline tests for NutriMate AI."""
import json
import pytest

import ai
import calculator
import chat
import db
import foods
import planner
from models import Profile


def _full_profile(**overrides):
    data = dict(
        name="Asha",
        age=22,
        height_cm=160.0,
        weight_kg=55.0,
        sex_for_bmr="female",
        goal="maintenance",
        diet="vegetarian",
        activity="moderately_active",
        allergies=[],
        allergies_confirmed=True,
        dislikes=[],
        food_preferences=[],
        meals_per_day=4,
    )
    data.update(overrides)
    return Profile(**data)


# ---------- calculator ----------
def test_calculator_assess_and_safety_floor():
    p = _full_profile(sex_for_bmr="female", goal="weight_loss", activity="sedentary")
    res = calculator.assess(p)
    assert res["calories"] >= calculator.MIN_KCAL["female"]
    assert res["bmr"] > 0 and res["tdee"] >= res["bmr"]

    with pytest.raises(ValueError, match="18-80"):
        calculator.assess(_full_profile(age=16))


# ---------- foods: lookup & filtering ----------
def test_foods_find_case_and_whitespace_insensitive():
    item, src = foods.find("  Rice, Cooked  ")
    assert item is not None
    assert item["name"] == "rice, cooked"
    assert "NutriMate" in src

    missing, reason = foods.find("nonexistent_dish_xyz")
    assert missing is None
    assert reason == "not found"


def test_allowed_foods_phrased_allergies():
    # Peanut allergy must exclude peanuts, but keep almonds
    p_peanut = _full_profile(allergies=["peanut allergy"])
    names_peanut = {f["name"] for f in foods.allowed_foods(p_peanut)}
    assert "peanuts, raw" not in names_peanut
    assert "almonds" in names_peanut

    # Groundnut alias excludes peanuts
    p_groundnut = _full_profile(allergies=["groundnut"])
    assert "peanuts, raw" not in {f["name"] for f in foods.allowed_foods(p_groundnut)}

    # Tree nuts excludes almonds
    p_treenuts = _full_profile(allergies=["tree nuts"])
    assert "almonds" not in {f["name"] for f in foods.allowed_foods(p_treenuts)}

    # Dairy / lactose phrases exclude all dairy items
    for phrase in ("dairy allergy", "milk allergy", "lactose intolerance"):
        p_dairy = _full_profile(allergies=[phrase])
        names = {f["name"] for f in foods.allowed_foods(p_dairy)}
        for dairy_food in ("paneer", "milk, whole", "curd (dahi), plain", "buttermilk", "ghee"):
            assert dairy_food not in names, f"{dairy_food} leaked for {phrase}"

    # Gluten / wheat / celiac phrases exclude gluten grains
    for phrase in ("gluten intolerance", "wheat allergy", "celiac"):
        p_gluten = _full_profile(allergies=[phrase])
        names = {f["name"] for f in foods.allowed_foods(p_gluten)}
        for g_food in ("chapati (roti)", "wheat flour (atta), raw", "oats, raw"):
            assert g_food not in names, f"{g_food} leaked for {phrase}"

    # Soy / chickpea aliases
    p_soy = _full_profile(allergies=["soybean"])
    assert "soya chunks, dry" not in {f["name"] for f in foods.allowed_foods(p_soy)}

    p_chickpea = _full_profile(allergies=["chickpea"])
    names_cp = {f["name"] for f in foods.allowed_foods(p_chickpea)}
    assert "chickpeas (chole), cooked" not in names_cp
    assert "besan (gram flour), raw" not in names_cp


def test_allowed_foods_dislikes_and_false_positives():
    # Specific dish dislikes match base food (fixed trailing-space bug on idli)
    p1 = _full_profile(dislikes=["rava idli", "butter paneer"])
    names1 = {f["name"] for f in foods.allowed_foods(p1)}
    assert "idli" not in names1
    assert "paneer" not in names1

    # Substring false positives avoided
    p2 = _full_profile(dislikes=["green peas", "butter", "coconut oil"])
    names2 = {f["name"] for f in foods.allowed_foods(p2)}
    assert "peanuts, raw" in names2
    assert "buttermilk" in names2
    assert "cooking oil" in names2

    # Disliking oil should NOT exclude "(no oil)" veggies
    p3 = _full_profile(dislikes=["oil"])
    names3 = {f["name"] for f in foods.allowed_foods(p3)}
    assert "cooking oil" not in names3
    assert "mixed vegetables, cooked (no oil)" in names3

    # "none" sentinel in allergies shouldn't exclude anything
    p4 = _full_profile(allergies=["none"])
    assert len(foods.allowed_foods(p4)) == len(foods.allowed_foods(_full_profile()))


# ---------- planner ----------
def test_planner_analyse_items_validation_and_totals():
    res = planner.analyse_items([
        {"food": "Rice, Cooked", "grams": 100},
        {"food": "idli", "grams": -40},
        {"food": "banana", "grams": 0},
        {"food": "toor dal, cooked", "grams": None},
        {"food": "apple", "grams": True},
        {"food": "chapati (roti)", "grams": "nan"},
        {"food": None, "grams": 50},
        {"food": "mystery food", "grams": 50},
    ])
    assert len(res["rows"]) == 1
    assert res["rows"][0]["Food"] == "rice, cooked"
    assert res["total"]["kcal"] == 130.0
    assert len(res["problems"]) == 7


def test_planner_grocery_list_combines_case_and_skips_malformed():
    plan = {
        "days": [
            {
                "day": "Monday",
                "meals": [
                    {
                        "meal": "Lunch",
                        "dish": "Dal Rice",
                        "items": [
                            {"food": "Rice, cooked", "grams": 150},
                            {"food": "rice, cooked", "grams": 100},
                            {"grams": 50},
                            {"food": None, "grams": 50},
                            {"food": "idli", "grams": -20},
                            {"food": "toor dal, cooked", "grams": 120},
                        ],
                    }
                ],
            }
        ]
    }
    assert planner.grocery_list(plan) == {"rice, cooked": 250, "toor dal, cooked": 120}


# ---------- ai JSON parsing ----------
def test_ai_run_json_resilient(monkeypatch):
    monkeypatch.setattr(
        ai,
        "run_agent",
        lambda *a, **kw: 'Sure! Here is the JSON:\n```json\n{"intent": "DAILY_PLAN", "request": ""}\n```\nHope that helps!',
    )
    assert ai.route("hi", "daily") == {"intent": "DAILY_PLAN", "request": ""}

    monkeypatch.setattr(ai, "run_agent", lambda *a, **kw: 'Result: [{"food": "idli", "grams": 80}] done.')
    assert ai.parse_meal("2 idli", "") == [{"food": "idli", "grams": 80}]

    monkeypatch.setattr(ai, "run_agent", lambda *a, **kw: '{"items": [{"food": "idli", "grams": 80}]}')
    assert ai.parse_meal("2 idli", "") == [{"food": "idli", "grams": 80}]

    monkeypatch.setattr(ai, "run_agent", lambda *a, **kw: "not json at all")
    with pytest.raises(json.JSONDecodeError):
        ai.run_json("r", "g", "p")


# ---------- models & chat state flow ----------
def test_missing_for_plan_with_non_empty_allergies():
    p = _full_profile(allergies=["peanuts"], allergies_confirmed=False)
    assert p.missing_for_plan() == []


def test_chat_lifecycle_and_invalid_age_update(monkeypatch):
    state = {}
    chat.init_state(state)
    assert state["stage"] == "collecting"

    # Turn 1: provide all fields except valid age (out-of-range age 16)
    monkeypatch.setattr(
        ai,
        "profile_chat",
        lambda *a, **kw: {
            "updates": {
                "name": "Asha", "age": 16, "height_cm": 160, "weight_kg": 55,
                "sex_for_bmr": "female", "goal": "maintenance", "diet": "vegetarian",
                "activity": "moderately_active", "allergies": ["none"], "meals_per_day": 4,
            },
            "user_confirms": False,
            "reply": "Got it!",
        },
    )
    replies = chat.handle_message(state, "all info age 16")
    assert state["stage"] == "collecting"
    assert "18-80" in replies[0][0]
    assert state["profile"].allergies == []
    assert state["profile"].allergies_confirmed is True

    # Turn 2: correct age to 22 -> moves to confirming
    monkeypatch.setattr(
        ai,
        "profile_chat",
        lambda *a, **kw: {"updates": {"age": 22}, "user_confirms": False, "reply": "Updated age."},
    )
    replies = chat.handle_message(state, "actually 22")
    assert state["stage"] == "confirming"
    assert "Is everything correct?" in replies[0][0]

    # Turn 3: confirm -> active
    monkeypatch.setattr(
        ai,
        "profile_chat",
        lambda *a, **kw: {"updates": {}, "user_confirms": True, "reply": "Confirmed!"},
    )
    monkeypatch.setattr(ai, "explain_assessment", lambda p, a: "Simple explanation.")
    replies = chat.handle_message(state, "yes")
    assert state["stage"] == "active"
    assert state["profile"].confirmed is True
    assert state["assessment"] is not None

    # Turn 4: update age to 15 in active stage -> must clear stale assessment & unconfirm
    monkeypatch.setattr(ai, "route", lambda *a, **kw: {"intent": "UPDATE_PROFILE", "request": ""})
    monkeypatch.setattr(
        ai,
        "profile_chat",
        lambda *a, **kw: {"updates": {"age": 15}, "user_confirms": False, "reply": ""},
    )
    replies = chat.handle_message(state, "actually I am 15")
    assert "18-80" in replies[0][0]
    assert state["assessment"] is None
    assert state["profile"].confirmed is False
    assert db.load_profile().confirmed is False
    assert state["stage"] == "collecting"

    # Reload from DB should stay in collecting, not active
    reloaded = {}
    chat.init_state(reloaded)
    assert reloaded["stage"] == "collecting"
    assert reloaded["profile"].confirmed is False
