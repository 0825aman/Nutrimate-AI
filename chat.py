"""The chat brain. It decides which agent answers each message.

Stages:  collecting -> confirming -> active
  collecting : Profile Agent asks questions and saves answers
  confirming : app shows a summary and waits for the user to say yes
  active     : Router picks the right agent for every message
"""
from pydantic import ValidationError

import ai, calculator, db, foods, planner
from models import Profile

WEEK = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
EDITABLE = [f for f in Profile.model_fields if f != "confirmed"]   # the AI may not set "confirmed"

WELCOME = ("Hi! I'm NutriMate 🥗 First I'll build your profile, then I'll work out your body "
           "numbers and help with meal plans.\n\nTo start: what's your name, age, height and weight?")
NEXT_Q = ("What would you like next?\n- 🍽️ a **daily meal plan**\n- 🗓️ a **weekly meal plan** (with grocery list)\n"
          "- 🍛 analyse a meal you ate\n- ❓ ask any nutrition question\n- ✏️ update your profile")
AFTER_PLAN = ("Want to change something (e.g. *replace rice with chapati*, *make it vegan*), "
              "try the other plan type, or ask something else?")


# ---------- state ----------
def init_state(state):
    """Set up (or reset) the chat state from the saved profile."""
    p = db.load_profile()
    state["profile"], state["plan"], state["assessment"] = p, None, None
    if p.confirmed and not (p.missing_for_assessment() or p.missing_for_plan()):
        try:
            n = calculator.assess(p)
            state["assessment"] = {"numbers": n, "explanation": explain_fallback(n)}
            state["stage"] = "active"
            state["chat"] = [("assistant", f"Welcome back{', ' + p.name if p.name else ''}! 👋\n\n" + NEXT_Q,
                              "Meal Planning Agent")]
            return
        except ValueError:
            pass
    if p.confirmed:
        state["profile"] = p.model_copy(update={"confirmed": False})
        db.save_profile(state["profile"])
    state["stage"] = "collecting"
    state["chat"] = [("assistant", WELCOME, "Profile Agent")]


# ---------- text helpers (plain Python, no AI) ----------
def profile_summary(p: Profile) -> str:
    rows = [("Name", p.name), ("Age", p.age), ("Height", f"{p.height_cm} cm"),
            ("Weight", f"{p.weight_kg} kg"), ("Sex (for the formula)", p.sex_for_bmr),
            ("Goal", p.goal), ("Diet", p.diet), ("Activity", p.activity),
            ("Allergies", ", ".join(p.allergies) or "none"),
            ("Dislikes", ", ".join(p.dislikes) or "-"),
            ("Preferences", ", ".join(p.food_preferences) or "-"),
            ("Meals per day", p.meals_per_day), ("Budget", p.budget or "-")]
    return "**Here's your profile:**\n" + "\n".join(f"- {k}: {v}" for k, v in rows)


def assessment_markdown(a: dict) -> str:
    return ("**Your body assessment**\n\n| Measure | Value |\n|---|---|\n"
            f"| BMR (energy at rest) | {a['bmr']} kcal/day |\n"
            f"| TDEE (energy with activity) | {a['tdee']} kcal/day |\n"
            f"| **Daily calorie target** | **{a['calories']} kcal** |\n"
            f"| Protein | {a['protein_g']} g |\n| Carbs | {a['carbs_g']} g |\n| Fat | {a['fat_g']} g |")


def explain_fallback(a: dict) -> str:
    """Simple explanation written by Python (used if the AI explanation is unavailable)."""
    return (f"- **BMR ({a['bmr']} kcal)** is the energy your body burns just to stay alive at resthgzsgjz.\n"
            f"- **TDEE ({a['tdee']} kcal)** adds your daily activity on top of that.\n"
            f"- **Your target ({a['calories']} kcal)** is TDEE adjusted for your goal.\n"
            f"- Aim for about **{a['protein_g']} g protein**, **{a['carbs_g']} g carbs** and "
            f"**{a['fat_g']} g fat** each day.\n- {a['note']}")


def _table(rows: list, cols: list) -> str:
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(str(r[c]) for c in cols) + " |" for r in rows]
    return "\n".join(lines)


def food_markdown(res: dict) -> str:
    out = []
    if res["rows"]:
        cols = ["Food", "Grams", "kcal", "Protein g", "Carbs g", "Fat g", "Fibre g"]
        rows = res["rows"] + [{"Food": "**Total**", "Grams": "", "kcal": res["total"]["kcal"],
                               "Protein g": res["total"]["protein"], "Carbs g": res["total"]["carbs"],
                               "Fat g": res["total"]["fat"], "Fibre g": res["total"]["fibre"]}]
        out.append(_table(rows, cols))
        out.append("Sources: " + "; ".join(sorted({r["Source"] for r in res["rows"]})))
    out += [f"⚠️ {p}" for p in res["problems"]]
    return "\n\n".join(out) or "I couldn't find any foods in that message."


def plan_markdown(plan: dict) -> str:
    raw, targets = plan["raw"], plan["targets"]
    out = []
    for day in planner.analyse_plan(raw):
        out.append(f"### {day['day']}")
        for m in day["meals"]:
            items = ", ".join(f"{r['Food']} {r['Grams']:g} g" for r in m["rows"]) or "-"
            t = m["total"]
            out.append(f"- **{m['meal']}** ({m['dish']}): {items} → **{t['kcal']} kcal**, "
                       f"P {t['protein']} g, C {t['carbs']} g, F {t['fat']} g")
            out += [f"  - ⚠️ {p}" for p in m["problems"]]
        t = day["total"]
        out.append(f"\n**Day total: {t['kcal']} kcal** (target {targets['calories']}), protein "
                   f"{t['protein']} g (target {targets['protein_g']}), carbs {t['carbs']} g, fat {t['fat']} g\n")
    if plan["kind"] == "weekly":
        out.append("### 🛒 Grocery list")
        out += [f"- {k}: {v} g" for k, v in planner.grocery_list(raw).items()]
    return "\n".join(out)


# ---------- actions ----------
def make_assessment(state) -> str:
    """Calculate (Python) + explain (AI). Saves both in state and returns chat text."""
    n = calculator.assess(state["profile"])
    try:
        explanation = ai.explain_assessment(state["profile"], n)
    except Exception:
        explanation = explain_fallback(n)
    state["assessment"] = {"numbers": n, "explanation": explanation}
    return assessment_markdown(n) + "\n\n" + explanation


def generate_plan(state, kind: str, request: str = "", previous: dict = None) -> dict:
    """kind = 'daily' or 'weekly'. Used by the chat and by the Meal plan tab."""
    p = state["profile"]
    targets = calculator.assess(p)
    menu = foods.food_menu(foods.allowed_foods(p))
    raw = ai.make_plan(p, targets, ["Monday"] if kind == "daily" else WEEK, menu, request, previous)
    if not isinstance(raw, dict) or not raw.get("days"):
        raise ValueError("The AI returned an empty plan. Please try again.")
    state["plan"] = {"raw": raw, "targets": targets, "kind": kind}
    return state["plan"]


_NONE_ALLERGIES = {"", "none", "no", "nil", "na", "n/a", "no allergies", "nothing"}


def _apply_updates(state, updates: dict) -> list:
    """Validate and save profile changes. Returns the names of fields that changed."""
    if not isinstance(updates, dict):
        return []
    old = state["profile"]
    clean = {k: v for k, v in updates.items() if k in EDITABLE and v is not None}
    if "allergies" in clean and isinstance(clean["allergies"], list):
        clean["allergies"] = [
            a.strip() for a in clean["allergies"]
            if isinstance(a, str) and a.strip().lower() not in _NONE_ALLERGIES
        ]
        clean.setdefault("allergies_confirmed", True)
    new = Profile(**{**old.model_dump(), **clean})          # raises ValidationError if invalid
    state["profile"] = new
    db.save_profile(new)
    return [k for k in clean if getattr(new, k) != getattr(old, k)]


# ---------- stages ----------
def _collect(state, msg):
    confirming = state["stage"] == "confirming"
    res = ai.profile_chat(state["profile"], state["chat"], msg, awaiting_confirmation=confirming)
    changed = _apply_updates(state, res.get("updates", {}))
    p = state["profile"]
    if p.missing_for_assessment() + p.missing_for_plan():
        state["stage"] = "collecting"
        return [(res.get("reply") or "Thanks! Anything else?", "Profile Agent")]

    if p.age is not None and not 18 <= p.age <= 80:
        state["stage"] = "collecting"
        return [("I can't make an assessment: This tool is for ages 18-80. Please talk to a doctor or dietitian. "
                 "(If that was a typo, please tell me an age between 18 and 80.)", "Assessment Agent")]

    if confirming and not changed and res.get("user_confirms"):
        try:
            text = make_assessment(state)
        except ValueError as e:                              # e.g. age outside 18-80
            state["stage"] = "collecting"
            return [(f"I can't make an assessment: {e}", "Assessment Agent")]
        state["profile"] = p.model_copy(update={"confirmed": True})
        db.save_profile(state["profile"])
        state["stage"] = "active"
        return [(text, "Assessment Agent"), (NEXT_Q, "Meal Planning Agent")]

    state["stage"] = "confirming"
    intro = (res.get("reply") or "") + "\n\n"
    return [(intro + profile_summary(p) + "\n\nIs everything correct? Say **yes** to confirm, "
             "or tell me what to change.", "Profile Agent")]


def _active(state, msg):
    p = state["profile"]
    last = next((m[1] for m in reversed(state["chat"]) if m[0] == "assistant"), "")
    try:
        route = ai.route(last, msg)
    except Exception:
        route = {"intent": "NUTRITION_QUESTION", "request": ""}
    intent, request = route["intent"], route.get("request") or ""

    if intent == "UPDATE_PROFILE":
        res = ai.profile_chat(p, state["chat"], msg)
        changed = _apply_updates(state, res.get("updates", {}))
        if not changed:
            return [(res.get("reply") or "I didn't catch a change. What would you like to update?",
                     "Profile Agent")]
        state["plan"] = None                                  # old plan no longer matches
        try:
            text = make_assessment(state)
        except ValueError as e:
            state["assessment"] = None
            state["profile"] = state["profile"].model_copy(update={"confirmed": False})
            db.save_profile(state["profile"])
            state["stage"] = "collecting"
            return [(f"Saved, but I can't make an assessment: {e}", "Assessment Agent")]
        return [("Updated: " + ", ".join(changed) + " ✅", "Profile Agent"),
                (text, "Assessment Agent"),
                ("Your profile changed, so earlier plans are out of date. "
                 "Want a new **daily** or **weekly** meal plan?", "Meal Planning Agent")]

    if intent == "ASSESSMENT":
        a = state.get("assessment")
        if not a:
            return [(make_assessment(state), "Assessment Agent")]
        text = assessment_markdown(a["numbers"]) + "\n\n" + a["explanation"]
        return [(text, "Assessment Agent")]

    if intent == "FOOD_ANALYSIS":
        items = ai.parse_meal(msg, foods.food_menu(list(foods.FOODS.values())))
        return [(food_markdown(planner.analyse_items(items)), "Food Analysis Agent")]

    if intent in ("DAILY_PLAN", "WEEKLY_PLAN"):
        kind = "daily" if intent == "DAILY_PLAN" else "weekly"
        plan = generate_plan(state, kind, request)
        return [(plan_markdown(plan) + "\n\n" + AFTER_PLAN, "Meal Planning Agent")]

    if intent == "MEAL_CHANGE":
        if not state.get("plan"):
            return [("You don't have a meal plan yet. Would you like a **daily** or a **weekly** plan?",
                     "Meal Planning Agent")]
        old = state["plan"]
        plan = generate_plan(state, old["kind"], request or msg, previous=old["raw"])
        return [(plan_markdown(plan) + "\n\n" + AFTER_PLAN, "Meal Planning Agent")]

    context = f"{p.age} years, goal {p.goal}, diet {p.diet}, allergies {p.allergies}"
    return [(ai.answer_question(msg, context), "Nutrition Q&A Agent")]


def handle_message(state, msg: str) -> list:
    """Returns a list of (reply_text, agent_name). The caller stores them in state['chat']."""
    try:
        return _active(state, msg) if state["stage"] == "active" else _collect(state, msg)
    except ValidationError:
        return [("One of those values looks invalid (for example age, height or weight). "
                 "Could you re-check it?", "Profile Agent")]
    except Exception as e:
        return [(f"Sorry, something went wrong: {e}", "System")]
