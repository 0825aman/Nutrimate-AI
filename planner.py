"""Turns AI output (food + grams) into real numbers, tables and a grocery list."""
from collections import defaultdict
import math
import foods


def _num(x):
    """Turn AI output like 60 or "60" into a finite float, or None if it is not a number."""
    if x is None or isinstance(x, bool):
        return None
    try:
        val = float(x)
        return val if math.isfinite(val) else None
    except (TypeError, ValueError):
        return None


def analyse_items(items: list) -> dict:
    """items: [{'food', 'grams', 'note'}] -> rows + totals. Never invents missing data."""
    rows, problems = [], []
    total = {k: 0.0 for k in foods.KEYS}
    if not isinstance(items, list):
        return {"rows": rows, "total": total, "problems": ["Could not read food items from AI response."]}
    for it in items:
        if not isinstance(it, dict):
            problems.append("Skipped an invalid food entry.")
            continue
        raw_name, grams = it.get("food"), _num(it.get("grams"))
        if not isinstance(raw_name, str) or not raw_name.strip():
            problems.append("Missing food name for an item - not counted.")
            continue
        name = raw_name.strip()
        if grams is None:
            problems.append(f"Need a weight in grams for '{name}'.")
            continue
        if grams <= 0:
            problems.append(f"Need a positive weight in grams for '{name}'.")
            continue
        per100, source = foods.find(name)
        if per100 is None:
            problems.append(f"'{name}' was not found in any database - not counted.")
            continue
        display_name = per100.get("name", name)
        n = foods.scale(per100, grams)
        for k in total:
            total[k] += n[k]
        rows.append({"Food": display_name, "Grams": grams, "kcal": n["kcal"], "Protein g": n["protein"],
                     "Carbs g": n["carbs"], "Fat g": n["fat"], "Fibre g": n["fibre"],
                     "Source": source})
    return {"rows": rows, "total": {k: round(v, 1) for k, v in total.items()}, "problems": problems}


def analyse_plan(plan: dict) -> list:
    """Adds real nutrition to every meal and day of an AI plan."""
    if not isinstance(plan, dict):
        return []
    out = []
    for day in plan.get("days", []):
        if not isinstance(day, dict):
            continue
        meals, day_total = [], {k: 0.0 for k in foods.KEYS}
        for m in day.get("meals", []):
            if not isinstance(m, dict):
                continue
            res = analyse_items(m.get("items", []))
            for k in day_total:
                day_total[k] += res["total"][k]
            meals.append({"meal": m.get("meal"), "dish": m.get("dish"), **res})
        out.append({"day": day.get("day"), "meals": meals,
                    "total": {k: round(v) for k, v in day_total.items()}})
    return out


def grocery_list(plan: dict) -> dict:
    """Adds up grams per food across the plan."""
    if not isinstance(plan, dict):
        return {}
    total = defaultdict(float)
    for day in plan.get("days", []):
        if not isinstance(day, dict):
            continue
        for m in day.get("meals", []):
            if not isinstance(m, dict):
                continue
            for it in m.get("items", []):
                if not isinstance(it, dict):
                    continue
                name, grams = it.get("food"), _num(it.get("grams"))
                if isinstance(name, str) and name.strip() and grams is not None and grams > 0:
                    total[foods.canonical_name(name)] += grams
    return {k: round(v) for k, v in sorted(total.items())}
