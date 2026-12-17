"""All nutrition maths lives here, in plain Python. The AI never does arithmetic."""
from models import Profile

ACTIVITY = {"sedentary": 1.2, "lightly_active": 1.375, "moderately_active": 1.55,
            "very_active": 1.725, "extra_active": 1.9}
GOAL_KCAL = {"weight_loss": -300, "maintenance": 0, "weight_gain": 250}  # illustrative
MACRO_SPLIT = {"protein": 0.25, "carbs": 0.45, "fat": 0.30}              # must total 1.0
MIN_KCAL = {"male": 1500, "female": 1200}                                # safety floor


def assess(p: Profile) -> dict:
    missing = p.missing_for_assessment()
    if missing:
        raise ValueError("Missing: " + ", ".join(missing))
    if not 18 <= p.age <= 80:
        raise ValueError("This tool is for ages 18-80. Please talk to a doctor or dietitian.")
    assert abs(sum(MACRO_SPLIT.values()) - 1) < 1e-9, "Macro split must total 100%"

    # Mifflin-St Jeor
    bmr = 10 * p.weight_kg + 6.25 * p.height_cm - 5 * p.age
    bmr += 5 if p.sex_for_bmr == "male" else -161
    tdee = bmr * ACTIVITY[p.activity]
    target = max(tdee + GOAL_KCAL[p.goal], MIN_KCAL[p.sex_for_bmr])

    return {
        "bmr": round(bmr), "tdee": round(tdee), "calories": round(target),
        "protein_g": round(target * MACRO_SPLIT["protein"] / 4),
        "carbs_g": round(target * MACRO_SPLIT["carbs"] / 4),
        "fat_g": round(target * MACRO_SPLIT["fat"] / 9),
        "note": "Educational estimate (Mifflin-St Jeor), not medical advice. "
                "If you have a health condition, please consult a doctor or dietitian.",
    }
