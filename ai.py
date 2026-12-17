"""All CrewAI / Gemini calls live here. Each helper = one agent + one task."""
import json, os, re
from crewai import Agent, Task, Crew, LLM
from dotenv import load_dotenv

load_dotenv()
_ENV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
_ENV_MTIME = os.path.getmtime(_ENV_PATH) if os.path.exists(_ENV_PATH) else None


def _refresh_env():
    """Reload .env if the file was modified while the app is running."""
    global _ENV_MTIME
    if os.path.exists(_ENV_PATH):
        mtime = os.path.getmtime(_ENV_PATH)
        if mtime != _ENV_MTIME:
            load_dotenv(_ENV_PATH, override=True)
            _ENV_MTIME = mtime


INTENTS = ["UPDATE_PROFILE", "ASSESSMENT", "FOOD_ANALYSIS", "DAILY_PLAN",
           "WEEKLY_PLAN", "MEAL_CHANGE", "NUTRITION_QUESTION"]


def _llm():
    _refresh_env()
    return LLM(model=os.getenv("NUTRIMATE_MODEL", "gemini/gemini-2.0-flash"),
               api_key=os.getenv("GEMINI_API_KEY"), temperature=0.3)


def run_agent(role: str, goal: str, prompt: str, expected: str) -> str:
    agent = Agent(role=role, goal=goal, backstory="You help Indian students eat well.",
                  llm=_llm(), verbose=False)
    task = Task(description=prompt, expected_output=expected, agent=agent)
    return Crew(agents=[agent], tasks=[task]).kickoff().raw


def run_json(role, goal, prompt, expected="Valid JSON only, no extra text."):
    text = run_agent(role, goal, prompt, expected).strip()
    fenced = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
    if fenced:
        try:
            return json.loads(fenced.group(1).strip())
        except json.JSONDecodeError:
            pass
    cleaned = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        decoder = json.JSONDecoder()
        for idx, ch in enumerate(text):
            if ch in "{[":
                try:
                    obj, _ = decoder.raw_decode(text, idx)
                    return obj
                except json.JSONDecodeError:
                    continue
        raise


# ---- Router: decides which specialist handles each chat message ----
def route(last_assistant_msg: str, user_msg: str) -> dict:
    prompt = f"""You are the router of a nutrition chat app. Decide which specialist should handle
the user's newest message. Choose exactly one intent:
- UPDATE_PROFILE: the user gives or changes personal info (weight, goal, diet, allergies, activity...)
- ASSESSMENT: asks to see or explain their calories, BMR, TDEE or macro targets
- FOOD_ANALYSIS: wants the nutrition of a food or meal they describe (calories/protein in X)
- DAILY_PLAN: wants a one-day meal plan (also if they just answer "daily" to a question about plan type)
- WEEKLY_PLAN: wants a 7-day meal plan or a grocery list (also if they answer "weekly")
- MEAL_CHANGE: wants to modify the existing meal plan (replace, swap, make vegan, more protein...)
- NUTRITION_QUESTION: general nutrition question, greeting, thanks, or anything else

The assistant's last message was: {last_assistant_msg}
The user's newest message: {user_msg}

Return JSON: {{"intent": "<one of the intents>", "request": "<for plans and changes: the user's
special wishes in a short phrase, otherwise empty>"}}"""
    out = run_json("Chat router", "Pick the right specialist for each message", prompt)
    if not isinstance(out, dict):
        out = {}
    if out.get("intent") not in INTENTS:
        out["intent"] = "NUTRITION_QUESTION"
    return out


# ---- Agent 1: profile extractor (asks questions AND extracts data in one step) ----
def profile_chat(profile, history: list, user_msg: str, awaiting_confirmation=False) -> dict:
    chat = "\n".join(f"{h[0]}: {h[1]}" for h in history[-8:])
    prompt = f"""You are collecting a nutrition profile through friendly conversation.

Current saved profile (JSON): {profile.model_dump_json()}
Recent chat:
{chat}
User's new message: {user_msg}
The app just asked the user to confirm a profile summary: {awaiting_confirmation}

Do three things:
1. "updates": a JSON object with ONLY fields the user explicitly stated or changed in the new
   message. Allowed fields and values:
   name (text), age (int), height_cm (number), weight_kg (number),
   sex_for_bmr ("male"/"female", only if the user said it), goal ("weight_loss"/"maintenance"/"weight_gain"),
   diet ("vegan"/"vegetarian"/"eggetarian"/"non_vegetarian"),
   activity ("sedentary"/"lightly_active"/"moderately_active"/"very_active"/"extra_active"),
   allergies (the COMPLETE updated list of text), allergies_confirmed (true if the user named allergies
   OR said they have none), dislikes (COMPLETE updated list), food_preferences (COMPLETE updated list),
   meals_per_day (int), budget (text).
   Never guess. Never invent values. If the user answered a different question, leave it out.
2. "user_confirms": true ONLY if a profile summary was just shown for confirmation AND the user
   clearly agreed (yes, correct, looks good...) without changing anything. Otherwise false.
3. "reply": a short friendly message.
   - If things are missing, briefly acknowledge what was saved, then ask for the next 2-3 missing
     things (not everything at once). Missing for assessment: {profile.missing_for_assessment()}.
     Missing for meal plans: {profile.missing_for_plan()}.
   - Ask sex explicitly ("male or female, for the calorie formula") - never assume it.
   - If the user asks a nutrition question instead, answer it briefly, then continue.
   - If nothing is missing, reply with ONE short sentence only (the app shows the summary itself).

Return JSON: {{"updates": {{...}}, "user_confirms": false, "reply": "..."}}"""
    out = run_json("Nutrition profile assistant", "Collect an accurate profile", prompt)
    return out if isinstance(out, dict) else {"updates": {}, "user_confirms": False, "reply": str(out)}


# ---- Agent 2: assessment explainer (Python did the maths; AI explains it simply) ----
def explain_assessment(profile, a: dict) -> str:
    prompt = f"""Explain this person's body assessment in very simple language for a student.
Person: age {profile.age}, {profile.weight_kg} kg, {profile.height_cm} cm, goal {profile.goal},
activity {profile.activity}.
Numbers (already calculated, do NOT recalculate or change them):
BMR {a['bmr']} kcal, TDEE {a['tdee']} kcal, daily calorie target {a['calories']} kcal,
protein {a['protein_g']} g, carbs {a['carbs_g']} g, fat {a['fat_g']} g.

Write 6-9 short lines (bullets are fine): what BMR means, what TDEE means, what the daily target
means for their goal, what the protein/carbs/fat grams mean, and one practical tip.
End with one short line saying this is an educational estimate, not medical advice."""
    return run_agent("Friendly nutrition explainer", "Explain numbers simply and correctly",
                     prompt, "A short plain-language explanation using the exact numbers given.")


# ---- Agent 3: food analysis (AI only reads the text; Python does the maths) ----
def parse_meal(text: str, menu: str) -> list:
    prompt = f"""Read the user's meal description and list each food item.

Known foods (use these exact names when one fits; the piece size is given in brackets):
{menu}

User text: {text}

For each item return: "food" (exact name from the list, or the plain food name if none fits),
"grams" (number, or null if the quantity is unclear), "note" (short, e.g. "converted 2 chapati x 40 g").
Rules: convert pieces only using the piece sizes above. Do NOT invent weights for 'bowl', 'plate'
or 'cup' - use null for grams. Keep raw vs cooked as the user said.
Return a JSON list."""
    out = run_json("Food parser", "Turn meal text into food items and grams", prompt)
    if isinstance(out, dict) and isinstance(out.get("items"), list):
        return out["items"]
    if not isinstance(out, list):
        raise ValueError("Could not parse meal items into a list.")
    return out


# ---- Agent 4: meal planner (AI chooses foods + grams; Python does the maths) ----
def make_plan(profile, targets: dict, days: list, menu: str, request: str = "",
              previous: dict = None) -> dict:
    n = profile.meals_per_day or 4
    change = ""
    if previous:
        change = f"""
There is already a plan (JSON): {json.dumps(previous)}
Apply the user's request to it and return the FULL updated plan in the same format.
Keep everything the user did not ask to change."""
    prompt = f"""Create an Indian meal plan for these days: {days}.

User: diet={profile.diet}, goal={profile.goal}, preferences={profile.food_preferences},
dislikes={profile.dislikes}, allergies={profile.allergies}, budget={profile.budget}, meals per day={n}.
Daily targets: {targets['calories']} kcal, {targets['protein_g']} g protein,
{targets['carbs_g']} g carbs, {targets['fat_g']} g fat.
Suggested calorie split for 4 meals: breakfast 25%, lunch 35%, snack 10%, dinner 30%
(adapt if meals per day is different).
Extra request from user (may be empty): {request}
{change}
STRICT RULES:
- Use ONLY foods from this list, with the exact names:
{menu}
- Give each item in grams (cooked foods are cooked weight, raw foods are raw weight).
- Add cooking oil/ghee as separate items if a dish needs it.
- Vary meals across days and reuse ingredients to keep groceries cheap.
- Do not write calorie numbers; they will be calculated separately.

Return JSON: {{"days": [{{"day": "Monday", "meals": [{{"meal": "Breakfast",
"dish": "Poha with peanuts", "items": [{{"food": "poha, raw (flattened rice)", "grams": 60}}]}}]}}]}}"""
    out = run_json("Indian meal planner", "Plan practical, balanced Indian meals", prompt)
    if isinstance(out, list):
        out = {"days": out}
    if not isinstance(out, dict):
        raise ValueError("Could not parse meal plan.")
    return out


# ---- Agent 5: general nutrition questions ----
def answer_question(q: str, context: str = "") -> str:
    return run_agent("Friendly nutrition educator", "Answer clearly and honestly",
                     f"About the user: {context}\nAnswer briefly in simple language. "
                     f"Do not give medical advice. If it is a greeting, greet back and say you can "
                     f"make meal plans, analyse food and answer nutrition questions.\nUser: {q}",
                     "A short helpful answer.")
