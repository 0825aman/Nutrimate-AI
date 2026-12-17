# NutriMate AI — Complete Project & Line-by-Line Code Walkthrough

> **Purpose of this document:** A complete, self-contained technical guide for **NutriMate AI**, designed for preparing video scripts, speaker notes, and educational walkthroughs. It covers the problem statement, architecture, libraries, `.env` configuration, **every line of code in every project file**, and step-by-step instructions to run and verify the application.

---

## Table of Contents

1. [Problem Statement & Core Idea](#1-problem-statement--core-idea)
2. [System Architecture & Data Flow](#2-system-architecture--data-flow)
3. [Project Folder Structure](#3-project-folder-structure)
4. [Libraries & Technologies Used](#4-libraries--technologies-used)
5. [Configuration Files (`requirements.txt`, `.env`, `nutrimate.db`)](#5-configuration-files-requirementstxt-env-nutrimatedb)
6. [Line-by-Line Code Walkthrough](#6-line-by-line-code-walkthrough)
   - [6.1 `models.py` — User Profile Schema & Validation](#61-modelspy--user-profile-schema--validation)
   - [6.2 `db.py` — SQLite Persistence](#62-dbpy--sqlite-persistence)
   - [6.3 `calculator.py` — BMR, TDEE & Macro Math](#63-calculatorpy--bmr-tdee--macro-math)
   - [6.4 `foods_data.json` — Starter Nutrition Table](#64-foods_datajson--starter-nutrition-table)
   - [6.5 `foods.py` — Food Lookup, Allergen/Dislike Filtering & USDA Fallback](#65-foodspy--food-lookup-allergendislike-filtering--usda-fallback)
   - [6.6 `planner.py` — Deterministic Meal Scaling, Plan Analysis & Grocery List](#66-plannerpy--deterministic-meal-scaling-plan-analysis--grocery-list)
   - [6.7 `ai.py` — CrewAI Agents, Gemini Setup & Resilient JSON Parsing](#67-aipy--crewai-agents-gemini-setup--resilient-json-parsing)
   - [6.8 `chat.py` — 3-Stage Conversation Controller & Intent Router](#68-chatpy--3-stage-conversation-controller--intent-router)
   - [6.9 `app.py` — Streamlit Web Interface](#69-apppy--streamlit-web-interface)
   - [6.10 `tests/conftest.py` & `tests/test_nutrimate.py` — Automated Offline Tests](#610-testsconftestpy--teststest_nutrimatepy--automated-offline-tests)
7. [Running the Platform & Checking Everything Works](#7-running-the-platform--checking-everything-works)
8. [Live Video Demo Checklist & Troubleshooting](#8-live-video-demo-checklist--troubleshooting)

---

## 1. Problem Statement & Core Idea

### The Problem
Students and everyday users often want personalized nutrition guidance—understanding how many calories and macronutrients they need, estimating the nutrition in home-cooked Indian meals (like *chapati*, *toor dal*, *idli*, *dosa*, *poha*, *curd*), and generating realistic meal plans and grocery lists that respect dietary rules and food allergies.

However, asking a raw Large Language Model (LLM) directly causes four major problems:
1. **Arithmetic & nutrition hallucinations:** LLMs often invent calorie or protein numbers, miscalculate sums, or misscale portion weights.
2. **Unsafe guessing on sensitive fields:** An LLM might assume biological sex, ignore dietary restrictions, or fail to ask explicitly about allergies.
3. **Vague quantity guessing:** Terms like *"1 bowl of dal"* or *"1 plate of rice"* have no universal weight, causing wildly inaccurate estimates if an AI guesses.
4. **Inconsistent multi-step flows:** Pure chat prompts drift without a structured state machine for collecting, confirming, and recalculating user data.

### The Solution: Hybrid AI + Deterministic Python
**NutriMate AI** separates **language understanding** from **calculation and rules**:
- **What the AI (CrewAI + Google Gemini) does:**
  - Converses naturally to collect profile details and detect confirmation.
  - Routes each chat message to the right specialist agent.
  - Extracts food names and gram weights from meal descriptions (converting only standardized pieces like 1 chapati = 40 g, and returning `null` for vague units like *bowl* or *cup*).
  - Selects compliant foods and gram portions for daily or weekly meal plans.
  - Explains calculated numbers in plain, student-friendly language.
- **What deterministic Python code does:**
  - Validates all profile fields with Pydantic (`models.py`).
  - Computes BMR (Mifflin-St Jeor), TDEE, goal calorie adjustments, safety floors, and macro grams (`calculator.py`).
  - Filters out incompatible diet items, allergens, and disliked foods *before* the AI sees the menu (`foods.py`).
  - Multiplies gram weights by verified per-100 g values (`foods_data.json` or optional USDA FoodData Central fallback) and aggregates daily totals and weekly grocery quantities (`planner.py`).
  - Prevents the AI from confirming a profile on its own—only explicit user confirmation promotes the profile (`chat.py`).

---

## 2. System Architecture & Data Flow

```mermaid
flowchart TD
    U[User in Browser - Streamlit UI app.py] --> C[chat.py State Machine]
    C -->|Stage 1: collecting| P1[ai.profile_chat]
    P1 --> V[models.Profile Pydantic Validation]
    V --> DB[(db.py -> nutrimate.db SQLite)]
    C -->|Stage 2: confirming| SUM[profile_summary + Wait for 'yes']
    SUM -->|User confirms| CALC[calculator.assess + ai.explain_assessment]
    CALC -->|Stage 3: active| R[ai.route Intent Classifier]

    R -->|UPDATE_PROFILE| P2[ai.profile_chat -> recalculate & clear old plan]
    R -->|ASSESSMENT| A1[Show saved/fresh assessment]
    R -->|FOOD_ANALYSIS| FA[ai.parse_meal -> planner.analyse_items -> foods.find]
    R -->|DAILY_PLAN / WEEKLY_PLAN / MEAL_CHANGE| MP[foods.allowed_foods -> ai.make_plan -> planner.analyse_plan & grocery_list]
    R -->|NUTRITION_QUESTION| QA[ai.answer_question]
```

### Conversation Lifecycle (3 Stages)
1. **`collecting`**: `Profile Agent` gathers missing fields 2–3 at a time (`age`, `height_cm`, `weight_kg`, `sex_for_bmr`, `goal`, `activity`, `diet`, `meals_per_day`, `allergies`).
2. **`confirming`**: Once all required fields exist (and age is 18–80), Python renders an exact profile summary and waits for the user to reply `"yes"` without changing fields.
3. **`active`**: Profile is marked `confirmed = True` and persisted to `nutrimate.db`. Every subsequent message goes through `ai.route` (1 LLM call) and then the chosen specialist (1 LLM call). Updating the profile invalidates stale plans and recalculates assessment metrics.

---

## 3. Project Folder Structure

| Path | Role |
|---|---|
| `app.py` | Streamlit web interface (sidebar + 4 tabs: Chat, Body assessment, Food analysis, Meal plan) |
| `chat.py` | Conversation state machine (`collecting` → `confirming` → `active`), routing, action orchestration, Markdown formatting |
| `ai.py` | CrewAI + Google Gemini integration: `.env` hot-reloading, resilient JSON extraction, router + 5 specialist agent functions |
| `calculator.py` | Mifflin-St Jeor BMR, TDEE activity multipliers, goal calorie offsets, minimum calorie floors, macro gram calculation |
| `foods.py` | Starter JSON loading, USDA FoodData Central HTTP fallback, case-insensitive lookup, token/synonym allergen & dislike filtering |
| `foods_data.json` | 35 starter Indian & common foods with per-100 g nutrition, diet tiers, allergens, and optional piece weights |
| `planner.py` | Numeric validation, item/plan nutrition scaling, missing-data warning generation, weekly grocery list aggregation |
| `models.py` | Pydantic v2 `Profile` schema with field constraints and missing-field checks |
| `db.py` | SQLite persistence storing the `Profile` JSON in `nutrimate.db` |
| `requirements.txt` | Python package dependencies |
| `.env` | Private runtime environment configuration (`GEMINI_API_KEY`, `NUTRIMATE_MODEL`, optional `USDA_API_KEY`) |
| `nutrimate.db` | Local SQLite database created automatically at runtime |
| `tests/conftest.py` | Pytest fixtures: isolates `db.DB` to temp storage and stubs `crewai` if absent |
| `tests/test_nutrimate.py` | 9 automated offline tests covering math, food filters, planner validation, JSON parsing, and chat flow |
| `README.md` | Project documentation and setup instructions |

---

## 4. Libraries & Technologies Used

| Library / Tool | Where Used | Why It Is Used |
|---|---|---|
| **`crewai[google-genai]`** | `ai.py` | Provides `Agent`, `Task`, `Crew`, and `LLM` abstractions. The `[google-genai]` extra installs Google's native Gemini provider (`google-genai`) so CrewAI talks directly to Gemini without needing LiteLLM or OpenAI wrappers. |
| **`google-genai`** | Installed via `crewai[google-genai]` | Official Google Gen AI Python SDK used internally by CrewAI's `GeminiCompletion` provider to call `generativelanguage.googleapis.com`. |
| **`streamlit`** | `app.py` | Turns Python code directly into an interactive web app with chat widgets (`st.chat_message`, `st.chat_input`), tabs (`st.tabs`), sidebar (`st.sidebar`), metrics (`st.metric`), tables (`st.dataframe`), and session memory (`st.session_state`). |
| **`pandas`** | `app.py` | Transitive dependency of Streamlit; converts list-of-dicts nutrition rows and grocery dictionaries into `pd.DataFrame` tables for clean UI rendering. |
| **`pydantic` (>=2)** | `models.py`, `chat.py` | Enforces strict types, numeric bounds (`age` 1–120, `height_cm` > 0–250, `weight_kg` > 0–400, `meals_per_day` 1–6), `Literal` enums, and JSON serialization (`model_dump`, `model_dump_json`) on user profiles. |
| **`python-dotenv`** | `ai.py`, `foods.py` | Reads key-value configuration from `.env` into `os.environ` via `load_dotenv()`, keeping API keys out of source code. |
| **`requests`** | `foods.py` | Makes HTTP `GET` requests with a timeout to the USDA FoodData Central REST API when a food is missing from `foods_data.json`. |
| **`sqlite3`** *(stdlib)* | `db.py` | Built-in Python SQL database engine for zero-setup local persistence in `nutrimate.db`. |
| **`json`, `os`, `re`, `math`, `collections`** *(stdlib)* | `ai.py`, `foods.py`, `planner.py`, `db.py` | JSON parsing/encoding, file path & env var access, regex JSON/token extraction, finite-float validation, and dictionary accumulation (`defaultdict`). |
| **`pytest`** | `tests/` | Automated unit testing framework for verifying math, filters, JSON recovery, and chat state transitions offline. |

---

## 5. Configuration Files (`requirements.txt`, `.env`, `nutrimate.db`)

### `requirements.txt` (Lines 1–6)
- **Line 1:** `crewai[google-genai]` — Installs CrewAI plus Google Gemini native integration (`google-genai`). Plain `crewai` without `[google-genai]` fails at runtime when `LLM(model="gemini/...")` initializes.
- **Line 2:** `streamlit` — Installs the Streamlit web framework (which also brings in `pandas`).
- **Line 3:** `requests` — HTTP client for optional USDA FoodData Central API queries.
- **Line 4:** `python-dotenv` — Loads environment variables from `.env`.
- **Line 5:** `pydantic>=2` — Ensures Pydantic v2 API compatibility (`model_fields`, `model_dump`, `model_dump_json`, `model_copy`).
- **Line 6:** `pytest` — Test runner for `tests/`.

### `.env` — Purpose, Structure & Security Rules
**Why `.env` exists:**
API keys are private credentials tied to billing and rate limits. Hardcoding them inside `.py` files creates a severe security risk if code is shared or pushed to GitHub. A `.env` file keeps secrets on the local machine only, outside Python code, and `python-dotenv` loads them into process environment variables at runtime.

**Format of `.env` (with placeholders—never show real keys on screen):**
```env
GEMINI_API_KEY=<your-google-ai-studio-api-key>
# Any Gemini model name that CrewAI supports, with the "gemini/" prefix
NUTRIMATE_MODEL=gemini/gemini-flash-lite-latest
# Optional: free key from https://fdc.nal.usda.gov/api-key-signup
USDA_API_KEY=<optional-usda-fooddata-central-key>
```
- **Line 1 (`GEMINI_API_KEY=...`)**: Required API key for Google Gemini (`generativelanguage.googleapis.com`). **No spaces around `=` and no quotes** (spaces/quotes can break strict `.env` parsers or shells).
- **Line 2**: Comment documenting the `NUTRIMATE_MODEL` format.
- **Line 3 (`NUTRIMATE_MODEL=gemini/gemini-flash-lite-latest`)**: Model identifier read in `ai.py` (`L27`). The `gemini/` prefix tells CrewAI to route calls to its native Gemini provider (`GeminiCompletion`). Changing models only requires editing this line (default in code if omitted: `gemini/gemini-2.0-flash`).
- **Line 4**: Comment explaining the optional USDA key.
- **Line 5 (`USDA_API_KEY=...`)**: Optional free API key from USDA FoodData Central. If left blank, the app still works using `foods_data.json` and simply warns about unknown foods.

### `nutrimate.db`
- Binary SQLite database file created automatically by `db.py` (`L5`, `L9–10`).
- Contains a single table `profile(id INTEGER PRIMARY KEY, data TEXT)` storing the serialized `Profile` JSON at `id = 1`.
- Allows the user to close and reopen Streamlit without re-entering their onboarding profile. Deleting `nutrimate.db` (while stopped) or clicking **Reset profile** in the sidebar wipes it.

---

## 6. Line-by-Line Code Walkthrough

### 6.1 `models.py` — User Profile Schema & Validation

`models.py` defines the single source of truth for what a user profile looks like and what data is required before calculating targets or building meal plans.

- **L1:** `"""The user profile. One small Pydantic model is all we need."""` — Module docstring explaining the file's purpose.
- **L2:** `from typing import Literal, Optional` — Imports typing helpers: `Optional[T]` means `T | None`; `Literal[...]` restricts a string field to an exact set of allowed values.
- **L3:** `from pydantic import BaseModel, Field` — Imports Pydantic's `BaseModel` for automatic type coercion/validation and `Field` for numeric range constraints.
- **L4–5:** Blank spacing lines.
- **L6:** `class Profile(BaseModel):` — Defines the `Profile` data class inheriting Pydantic validation.
- **L7:** `name: Optional[str] = None` — User's display name (optional, defaults to `None`).
- **L8:** `age: Optional[int] = Field(None, ge=1, le=120)` — Integer age constrained between `1` and `120` inclusive (`ge` = greater or equal, `le` = less or equal). (Note: `calculator.assess` further enforces 18–80 for BMR/TDEE calculations.)
- **L9:** `height_cm: Optional[float] = Field(None, gt=0, le=250)` — Height in centimeters (`> 0` and `<= 250`).
- **L10:** `weight_kg: Optional[float] = Field(None, gt=0, le=400)` — Weight in kilograms (`> 0` and `<= 400`).
- **L11:** `sex_for_bmr: Optional[Literal["male", "female"]] = None` — Biological sex used exclusively for the Mifflin-St Jeor constant (`+5` vs `-161`); strictly one of `"male"` or `"female"`.
- **L12:** `goal: Optional[Literal["weight_loss", "maintenance", "weight_gain"]] = None` — Calorie goal category.
- **L13:** `diet: Optional[Literal["vegan", "vegetarian", "eggetarian", "non_vegetarian"]] = None` — Dietary category ordered from strictest to broadest.
- **L14–15:** `activity: Optional[Literal["sedentary", "lightly_active", "moderately_active", "very_active", "extra_active"]] = None` — Physical activity level mapped to TDEE multipliers in `calculator.py`.
- **L16:** `allergies: list[str] = []` — List of user allergies. In Pydantic v2, mutable defaults like `[]` are safely copied per instance.
- **L17:** `allergies_confirmed: bool = False` — Boolean flag distinguishing *"we haven't asked about allergies yet"* (`False`) from *"user explicitly confirmed they have none"* (`True`).
- **L18:** `dislikes: list[str] = []` — Foods the user dislikes.
- **L19:** `food_preferences: list[str] = []` — Cuisine or food preferences (e.g., `"South Indian"`, `"likes paneer"`).
- **L20:** `meals_per_day: Optional[int] = Field(None, ge=1, le=6)` — Number of daily meals (`1` to `6`).
- **L21:** `budget: Optional[str] = None` — Optional budget note (e.g., `"low"`, `"student budget"`).
- **L22:** `confirmed: bool = False` — Marks whether the user explicitly confirmed the profile summary. Protected in `chat.py` so the AI can never flip this field itself.
- **L23:** Blank line.
- **L24–26 (`missing_for_assessment`):**
  - **L24:** `def missing_for_assessment(self):`
  - **L25:** `need = ["age", "height_cm", "weight_kg", "sex_for_bmr", "goal", "activity"]` — The 6 fields required by `calculator.assess`.
  - **L26:** `return [f for f in need if getattr(self, f) is None]` — Returns a list of any missing assessment fields.
- **L27:** Blank line.
- **L28–33 (`missing_for_plan`):**
  - **L28:** `def missing_for_plan(self):`
  - **L29:** `need = ["diet", "meals_per_day"]` — Fields needed specifically for meal planning.
  - **L30:** `missing = [f for f in need if getattr(self, f) is None]` — Collects missing fields from `need`.
  - **L31–32:** `if not self.allergies_confirmed and not self.allergies:` — Checks that allergies were confirmed (or non-empty allergies were already supplied); if not, appends `"allergies (please say 'none' if you have none)"`.
  - **L33:** `return missing` — Returns missing meal-planning fields.

---

### 6.2 `db.py` — SQLite Persistence

`db.py` provides a tiny persistence layer so user profiles survive Streamlit restarts.

- **L1:** `"""Tiny SQLite store so the profile survives app restarts."""` — Module docstring.
- **L2:** `import json, sqlite3` — Standard library JSON and SQLite modules.
- **L3:** `from models import Profile` — Imports the `Profile` model to hydrate stored JSON back into a validated Pydantic object.
- **L4:** Blank line.
- **L5:** `DB = "nutrimate.db"` — File path of the SQLite database (overridden during tests in `tests/conftest.py`).
- **L6–7:** Blank lines.
- **L8–11 (`_conn`):**
  - **L8:** `def _conn():`
  - **L9:** `c = sqlite3.connect(DB)` — Opens (or creates) the SQLite file.
  - **L10:** `c.execute("CREATE TABLE IF NOT EXISTS profile (id INTEGER PRIMARY KEY, data TEXT)")` — Ensures the `profile` table exists on every connection.
  - **L11:** `return c` — Returns the SQLite connection.
- **L12–13:** Blank lines.
- **L14–17 (`load_profile`):**
  - **L14:** `def load_profile() -> Profile:`
  - **L15:** `with _conn() as c:` — Context manager commits/closes cleanly.
  - **L16:** `row = c.execute("SELECT data FROM profile WHERE id = 1").fetchone()` — Fetches the single stored user record (`id = 1`).
  - **L17:** `return Profile(**json.loads(row[0])) if row else Profile()` — Parses stored JSON into a validated `Profile`, or returns a fresh blank `Profile()` if nothing is saved yet.
- **L18–19:** Blank lines.
- **L20–22 (`save_profile`):**
  - **L20:** `def save_profile(p: Profile):`
  - **L21:** `with _conn() as c:`
  - **L22:** `c.execute("INSERT OR REPLACE INTO profile (id, data) VALUES (1, ?)", (p.model_dump_json(),))` — Serializes `p` via Pydantic's `model_dump_json()` and upserts row `id = 1` using a parameterized SQL query (`?`) to avoid SQL injection.

---

### 6.3 `calculator.py` — BMR, TDEE & Macro Math

`calculator.py` contains **100% of body energy and macro math**. The AI never computes these values.

- **L1:** `"""All nutrition maths lives here, in plain Python. The AI never does arithmetic."""` — Docstring stating the separation-of-concerns rule.
- **L2:** `from models import Profile` — Imports `Profile` for type hinting.
- **L3:** Blank line.
- **L4–5:** `ACTIVITY = {"sedentary": 1.2, "lightly_active": 1.375, "moderately_active": 1.55, "very_active": 1.725, "extra_active": 1.9}` — Standard PAL (Physical Activity Level) multipliers applied to BMR to obtain TDEE.
- **L6:** `GOAL_KCAL = {"weight_loss": -300, "maintenance": 0, "weight_gain": 250}` — Caloric deficit/surplus offsets per goal.
- **L7:** `MACRO_SPLIT = {"protein": 0.25, "carbs": 0.45, "fat": 0.30}` — Target calorie percentages (25% protein, 45% carbs, 30% fat; must sum to 1.0).
- **L8:** `MIN_KCAL = {"male": 1500, "female": 1200}` — Safety minimum calorie floors so weight-loss offsets never push targets dangerously low.
- **L9–10:** Blank lines.
- **L11–32 (`assess`):**
  - **L11:** `def assess(p: Profile) -> dict:`
  - **L12–14:** Checks `missing = p.missing_for_assessment()`; if non-empty, raises `ValueError("Missing: ...")`.
  - **L15–16:** `if not 18 <= p.age <= 80: raise ValueError(...)` — Enforces adult-only scope (18–80) because Mifflin-St Jeor is intended for adults, directing minors/seniors to a doctor or dietitian.
  - **L17:** `assert abs(sum(MACRO_SPLIT.values()) - 1) < 1e-9, "Macro split must total 100%"` — Sanity check preventing misconfigured splits if someone edits line 7.
  - **L18:** Blank line.
  - **L19–21 (Mifflin-St Jeor BMR formula):**
    - **L19:** `# Mifflin-St Jeor`
    - **L20:** `bmr = 10 * p.weight_kg + 6.25 * p.height_cm - 5 * p.age`
    - **L21:** `bmr += 5 if p.sex_for_bmr == "male" else -161`
  - **L22:** `tdee = bmr * ACTIVITY[p.activity]` — Total Daily Energy Expenditure.
  - **L23:** `target = max(tdee + GOAL_KCAL[p.goal], MIN_KCAL[p.sex_for_bmr])` — Adds goal adjustment and clamps to the safety floor.
  - **L24:** Blank line.
  - **L25–32:** Returns rounded integer metrics:
    - **L26:** `"bmr"`, `"tdee"`, `"calories"` rounded to nearest integer.
    - **L27:** `"protein_g": round(target * MACRO_SPLIT["protein"] / 4)` (4 kcal per gram of protein).
    - **L28:** `"carbs_g": round(target * MACRO_SPLIT["carbs"] / 4)` (4 kcal per gram of carbs).
    - **L29:** `"fat_g": round(target * MACRO_SPLIT["fat"] / 9)` (9 kcal per gram of fat).
    - **L30–31:** `"note"` — Educational non-medical disclaimer.

---

### 6.4 `foods_data.json` — Starter Nutrition Table

`foods_data.json` is the curated local food database (all values **per 100 g**).

- **L1:** `{` — Root JSON object opening.
- **L2:** `"_about": "..."` — Metadata note explaining that values are rounded per-100 g approximations (verify against IFCT 2017), defining `diet` (strictest compatible tier) and optional `unit`/`unit_g` fields.
- **L3:** `"foods": [` — Array of 35 food objects:
  - **L4–11 (Grains, Breakfasts & Flours):** `rice, cooked`, `chapati (roti)` (1 chapati = 40 g, allergens `gluten`, `wheat`), `wheat flour (atta), raw`, `poha, raw (flattened rice)`, `oats, raw`, `idli` (1 idli = 40 g), `dosa, plain` (1 dosa = 80 g), `besan (gram flour), raw`.
  - **L12–19 (Legumes & Plant Protein):** `toor dal, cooked`, `moong dal, cooked`, `masoor dal, cooked`, `rajma, cooked`, `chickpeas (chole), cooked`, `roasted chana`, `moong sprouts, raw`, `soya chunks, dry` (allergen `soy`).
  - **L20–25 (Dairy & Fats):** `paneer`, `milk, whole`, `curd (dahi), plain`, `buttermilk`, `ghee` (all tagged `vegetarian` and allergens `dairy`, `milk`, `lactose`), plus `cooking oil` (`vegan`).
  - **L26–27 (Animal Protein):** `egg, boiled` (`eggetarian`, allergen `egg`, 1 egg = 50 g), `chicken breast, cooked` (`non_vegetarian`).
  - **L28–33 (Vegetables):** `potato, boiled`, `mixed vegetables, cooked (no oil)`, `spinach, raw`, `cauliflower, raw`, `tomato, raw`, `onion, raw`.
  - **L34–38 (Fruits, Nuts & Sweeteners):** `banana` (1 banana = 120 g), `apple` (1 apple = 180 g), `peanuts, raw` (allergens `nuts`, `peanut`), `almonds` (allergen `nuts`), `sugar`.
- **L39–40:** `]` and `}` — Closing array and root object.

---

### 6.5 `foods.py` — Food Lookup, Allergen/Dislike Filtering & USDA Fallback

`foods.py` loads `foods_data.json`, resolves foods locally or via USDA FoodData Central, scales nutrients by gram weight, and filters menus safely per user profile.

- **L1:** `"""Food lookup: our small starter table first, USDA FoodData Central as a fallback."""`
- **L2–4:** Imports `json`, `os`, `re`, `load_dotenv` from `dotenv`, and `requests`.
- **L5–6:** `load_dotenv()` — Loads `.env` at import time so `USDA_API_KEY` is available even if `foods` is imported without `ai`.
- **L7:** Blank line.
- **L8–9:** Opens `foods_data.json` relative to `foods.py` using `encoding="utf-8"` (important on Windows so UTF-8 characters never fail with `cp1252`), and builds `FOODS`, a dictionary keyed by food `"name"`.
- **L10:** Blank line.
- **L11:** `_FOODS_LOWER = {k.lower(): v for k, v in FOODS.items()}` — Lowercase index enabling case-insensitive lookup.
- **L12:** Blank line.
- **L13:** `DIET_ORDER = ["vegan", "vegetarian", "eggetarian", "non_vegetarian"]` — Diet hierarchy from index `0` (strictest) to `3` (broadest). A user's rank allows any food with `index <= user_rank`.
- **L14:** `KEYS = ["kcal", "protein", "carbs", "fat", "fibre"]` — Nutrient keys tracked across the app.
- **L15:** Blank line.
- **L16:** `_NONE_AVOID` — Sentinel strings (`"none"`, `"no"`, `"no allergies"`, `"n/a"`, etc.) that should never exclude real foods.
- **L17–21:** `_IGNORE_WORDS` — Modifiers stripped from allergy/dislike phrases (like `"allergy"`, `"intolerance"`, `"raw"`, `"cooked"`, `"plain"`) so `"peanut allergy"` reduces cleanly to `{"peanut"}`.
- **L22–42:** `_SYNONYMS` — Equivalence groups mapping common terms and Indian/English names (`dairy`/`milk`/`lactose`/`casein`/`whey`, `peanut`/`groundnut`, `gluten`/`wheat`/`celiac`, `soy`/`soya`/`soybean`/`tofu`, `chickpea`/`chole`/`chana`/`besan`, `curd`/`dahi`/`yogurt`/`yoghurt`).
- **L43–44:** Blank lines.
- **L45–52 (`_singular`):** Lightweight plural normalizer (`berries` → `berry`, `potatoes` → `potato`, `peanuts` → `peanut`, while keeping short words or `ss` endings intact).
- **L53–54:** Blank lines.
- **L55–60 (`_tokens`):** Extracts alphanumeric lowercase word tokens via `re.findall(r"[a-z0-9]+", ...)` and adds both raw and singular forms to a `set[str]`.
- **L61–62:** Blank lines.
- **L63–67 (`_expand_synonyms`):** Expands a token set using `_SYNONYMS`.
- **L68–69:** Blank lines.
- **L70–72 (`scale`):** Multiplies each per-100 g nutrient in `per100` by `grams / 100`, rounding to 1 decimal place.
- **L73–74:** Blank lines.
- **L75–97 (`usda_lookup`):**
  - **L77–79:** Reads `USDA_API_KEY`; returns `None` immediately if not configured.
  - **L80–87:** Queries `https://api.nal.usda.gov/fdc/v1/foods/search` (`Foundation,SR Legacy`, `pageSize=1`, 15 s timeout). Returns `None` if no food matches.
  - **L88–95:** Maps USDA nutrient numbers (`208` kcal, `203` protein, `205` carbs, `204` fat, `291` fibre) into a dict and returns `(out, description)`.
  - **L96–97:** Catches network/HTTP/JSON errors and returns `None` gracefully instead of crashing.
- **L98–99:** Blank lines.
- **L100–104 (`canonical_name`):** Strips whitespace and returns the canonical starter-table name if found (case-insensitively), or the stripped input otherwise.
- **L105–106:** Blank lines.
- **L107–118 (`find`):**
  - **L109–110:** Rejects non-string or blank names with `(None, "not found")`.
  - **L111–114:** Checks `FOODS` then `_FOODS_LOWER`; returns `(hit, "NutriMate starter table (verify against IFCT)")`.
  - **L115–117:** Falls back to `usda_lookup(key)`; returns `(usda[0], "USDA FoodData Central: ...")` if found.
  - **L118:** Returns `(None, "not found")` when neither source has it.
- **L119–120:** Blank lines.
- **L121–149 (`allowed_foods`):**
  - **L123:** Computes `diet_rank` from `profile.diet` (defaults to `"non_vegetarian"` if unset).
  - **L124–131:** Builds `avoid_sets` from `profile.allergies + profile.dislikes`, ignoring `_NONE_AVOID` sentinels and stripping `_IGNORE_WORDS`.
  - **L132–149:** Loops over every food `f` in `FOODS.values()`:
    - **L134–135:** Skips foods whose diet rank exceeds the user's `diet_rank` (e.g., a vegan skips vegetarian dairy, eggs, and meat).
    - **L136:** Strips `(no ...)` tags like `(no oil)` before tokenizing so disliking `"oil"` doesn't exclude `"mixed vegetables, cooked (no oil)"`.
    - **L137–138:** Extracts the dish's base name tokens (before commas or parentheses), e.g., `"idli"`, `"paneer"`, `"rice"`.
    - **L139–140:** Builds expanded `food_tokens` (name + allergens) and expanded `allergen_tokens`.
    - **L141–147:** Excludes `f` if any avoid set `a` satisfies: (1) `a <= food_tokens` (all meaningful avoid words match the food), (2) `a & allergen_tokens` (any allergen or synonym matches), or (3) `base_tokens <= a` (e.g., disliking `"rava idli"` excludes `"idli"`).
    - **L148–149:** Returns the compliant food list.
- **L150–151:** Blank lines.
- **L152–158 (`food_menu`):** Formats a bullet list of foods (`- chapati (roti) (1 chapati = 40 g)`) passed into AI prompts so Gemini knows exact item names and piece weights.

---

### 6.6 `planner.py` — Deterministic Meal Scaling, Plan Analysis & Grocery List

`planner.py` turns AI-produced food/gram JSON into verified tables, daily summaries, warnings, and shopping totals.

- **L1:** `"""Turns AI output (food + grams) into real numbers, tables and a grocery list."""`
- **L2–4:** Imports `defaultdict`, `math`, and `foods`.
- **L5–6:** Blank lines.
- **L7–15 (`_num`):**
  - **L9–10:** Rejects `None` and `bool` (`True`/`False` are subclasses of `int` in Python and would otherwise turn into `1.0`/`0.0`).
  - **L11–15:** Converts to `float` and verifies `math.isfinite(val)` (rejecting `NaN` and `inf`), returning `None` on invalid inputs.
- **L16–17:** Blank lines.
- **L18–50 (`analyse_items`):**
  - **L20–21:** Initializes `rows`, `problems`, and zeroed `total` dictionary.
  - **L22–23:** Guards against non-list AI output.
  - **L24–38:** For each entry `it`: skips non-dicts with a warning (`L25–27`); validates non-empty string food name (`L28–32`); requires numeric `grams` (`L33–35`, flagging missing weight for vague quantities like `"bowl"`); rejects `<= 0` weights (`L36–38`).
  - **L39–42:** Looks up per-100 g values via `foods.find(name)`; if missing, appends a problem warning (`not found in any database - not counted`) and never guesses.
  - **L43–49:** Uses canonical `display_name`, scales nutrition via `foods.scale(per100, grams)`, accumulates into `total`, and appends a formatted row dict with `"Source"`.
  - **L50:** Returns `{"rows": rows, "total": {rounded to 1 decimal}, "problems": problems}`.
- **L51–52:** Blank lines.
- **L53–71 (`analyse_plan`):**
  - **L55–57:** Returns `[]` if `plan` is not a dict, initializes `out`.
  - **L58–71:** Iterates over `plan.get("days", [])` and each day's `"meals"`, running `analyse_items` on each meal's `"items"`, summing meal totals into `day_total` (rounded to integers for display), and returning the structured list of analyzed days.
- **L72–73:** Blank lines.
- **L74–91 (`grocery_list`):**
  - **L76–78:** Guards against non-dict plans and creates `defaultdict(float)`.
  - **L79–90:** Loops across all days, meals, and items; checks valid string `name` and finite positive `grams`; sums totals keyed by `foods.canonical_name(name)` so `"Rice, cooked"` and `"rice, cooked"` combine cleanly.
  - **L91:** Returns `{item: rounded_grams}` sorted alphabetically.

---

### 6.7 `ai.py` — CrewAI Agents, Gemini Setup & Resilient JSON Parsing

`ai.py` encapsulates all interactions with CrewAI and Google Gemini. Each helper creates one `Agent`, one `Task`, and one single-agent `Crew`.

- **L1:** `"""All CrewAI / Gemini calls live here. Each helper = one agent + one task."""`
- **L2–4:** Imports `json`, `os`, `re`, CrewAI classes (`Agent`, `Task`, `Crew`, `LLM`), and `load_dotenv`.
- **L5:** Blank line.
- **L6–18 (Environment loading & live reload):**
  - **L6:** `load_dotenv()` loads `.env` on module import.
  - **L7–8:** Stores `_ENV_PATH` (the project's `.env` path) and its initial modification timestamp `_ENV_MTIME`.
  - **L11–18 (`_refresh_env`):** Checks if `.env`'s modification timestamp changed since last load; if edited while Streamlit is running, calls `load_dotenv(_ENV_PATH, override=True)` and updates `_ENV_MTIME`. This lets users fix or rotate keys in `.env` without restarting Streamlit, while avoiding overwriting environment overrides in tests.
- **L19–20:** Blank lines.
- **L21–22:** `INTENTS` — The 7 supported chat routing intents: `UPDATE_PROFILE`, `ASSESSMENT`, `FOOD_ANALYSIS`, `DAILY_PLAN`, `WEEKLY_PLAN`, `MEAL_CHANGE`, `NUTRITION_QUESTION`.
- **L23–24:** Blank lines.
- **L25–28 (`_llm`):** Calls `_refresh_env()` and constructs CrewAI's `LLM` using `NUTRIMATE_MODEL` (default `"gemini/gemini-2.0-flash"`), `GEMINI_API_KEY`, and `temperature=0.3` for consistent, low-randomness structured outputs.
- **L29–30:** Blank lines.
- **L31–35 (`run_agent`):** Creates a single `Agent` (with `verbose=False`), wraps the prompt in a `Task`, executes `Crew(agents=[agent], tasks=[task]).kickoff()`, and returns `.raw` text.
- **L36–37:** Blank lines.
- **L38–58 (`run_json`):** Calls `run_agent` and parses JSON resiliently in 3 stages:
  - **L40–45:** Extracts the inner payload if a markdown fenced block (```` ```json ... ``` ````) appears anywhere—even with surrounding prose.
  - **L46–48:** Strips line-boundary fences and tries direct `json.loads`.
  - **L49–58:** Falls back to `json.JSONDecoder().raw_decode` scanning from `{` or `[` if unfenced prose precedes/follows JSON; re-raises `JSONDecodeError` if no valid JSON exists.
- **L59–60:** Blank lines.
- **L61–83 (`route` — Chat Router):**
  - **L63–77:** Prompts Gemini with all 7 `INTENTS`, the assistant's previous message (for context on short replies like `"daily"` or `"weekly"`), and the user's newest message, requesting `{"intent": ..., "request": ...}`.
  - **L78–83:** Validates that the output is a dict and that `intent` is in `INTENTS`, defaulting to `"NUTRITION_QUESTION"` if not.
- **L84–85:** Blank lines.
- **L86–120 (`profile_chat` — Agent 1: Profile Assistant):**
  - **L88:** Formats the last 8 chat messages into conversation context.
  - **L89–118:** Passes current `profile.model_dump_json()`, recent chat, new message, and `awaiting_confirmation`. Instructs the model to return JSON with:
    1. `"updates"` containing only explicitly stated fields (never guessing sex or allergies),
    2. `"user_confirms"` (`True` only when confirming a displayed summary without edits), and
    3. `"reply"` asking for 2–3 missing fields at a time from `profile.missing_for_assessment()` / `profile.missing_for_plan()`.
  - **L119–120:** Parses JSON and guarantees a dict return shape.
- **L121–122:** Blank lines.
- **L123–136 (`explain_assessment` — Agent 2: Assessment Explainer):** Passes exact calculated BMR, TDEE, calorie target, and macro grams from `calculator.py`, instructing the AI not to recalculate any numbers and to end with a non-medical-advice line.
- **L137–138:** Blank lines.
- **L139–158 (`parse_meal` — Agent 3: Food Parser):**
  - **L141–152:** Provides the full starter menu (with piece sizes) and user meal description; instructs the AI to return `[{"food", "grams", "note"}]`, convert standard pieces only, and leave `grams` as `null` for vague vessels (`bowl`, `plate`, `cup`).
  - **L153–158:** Unwraps `{"items": [...]}` if wrapped by the LLM and asserts the result is a `list`.
- **L159–160:** Blank lines.
- **L161–196 (`make_plan` — Agent 4: Meal Planner):**
  - **L164–170:** Reads `meals_per_day` (default 4) and, if `previous` is provided (for `MEAL_CHANGE`), embeds the previous JSON plan and asks to apply only the requested changes.
  - **L171–190:** Sends user diet, goal, preferences, dislikes, allergies, budget, daily macro/calorie targets, suggested meal calorie split (25% / 35% / 10% / 30%), and the pre-filtered `menu`. Requires exact menu names, gram quantities, separate oil/ghee items, and forbids inventing calorie totals.
  - **L191–196:** Normalizes list outputs into `{"days": ...}` and validates a dict return.
- **L197–198:** Blank lines.
- **L199–205 (`answer_question` — Agent 5: Nutrition Q&A):** Answers general nutrition questions or greetings briefly using `context` without giving medical advice.

---

### 6.8 `chat.py` — 3-Stage Conversation Controller & Intent Router

`chat.py` ties together `models`, `db`, `calculator`, `foods`, `planner`, and `ai` into a clean state machine.

- **L1–7:** Module docstring explaining the 3 stages: `collecting` → `confirming` → `active`.
- **L8–11:** Imports `ValidationError` from `pydantic`, internal modules (`ai`, `calculator`, `db`, `foods`, `planner`), and `Profile`.
- **L12:** Blank line.
- **L13:** `WEEK = ["Monday", ..., "Sunday"]` — Used for 7-day weekly plans.
- **L14:** `EDITABLE = [f for f in Profile.model_fields if f != "confirmed"]` — Whitelist blocking the AI from ever setting `confirmed`.
- **L15:** Blank line.
- **L16–21:** Constants `WELCOME`, `NEXT_Q`, and `AFTER_PLAN` for consistent onboarding and post-action prompts.
- **L22–24:** Blank lines.
- **L25–43 (`init_state`):**
  - **L27–28:** Loads `Profile` from `db.load_profile()` and resets `plan` and `assessment` to `None`.
  - **L29–38:** If `p.confirmed` is `True` and no required fields are missing, runs `calculator.assess(p)` (with Python fallback explanation), sets `stage = "active"`, and greets the returning user.
  - **L39–43:** Otherwise (or if `assess` raised `ValueError`), ensures `confirmed=False` is saved back to SQLite, sets `stage = "collecting"`, and starts with `WELCOME`.
- **L44–46:** Blank lines.
- **L47–55 (`profile_summary`):** Pure-Python bullet summary of all profile fields shown during `confirming`.
- **L56–57:** Blank lines.
- **L58–63 (`assessment_markdown`):** Formats BMR, TDEE, daily calories, and macros as a Markdown table.
- **L64–65:** Blank lines.
- **L66–72 (`explain_fallback`):** Plain-Python explanation used on initial session reload or if `ai.explain_assessment` raises an exception.
- **L73–74:** Blank lines.
- **L75–78 (`_table`):** Helper converting rows + column headers into a Markdown table.
- **L79–80:** Blank lines.
- **L81–91 (`food_markdown`):** Renders analyzed food rows plus a bold **Total** row, deduplicated `Sources`, and `⚠️` problem warnings.
- **L92–93:** Blank lines.
- **L94–111 (`plan_markdown`):** Calls `planner.analyse_plan(raw)` and formats each day, meal, calorie/macro summary vs. targets, warnings, and—if `plan["kind"] == "weekly"`—a `🛒 Grocery list` from `planner.grocery_list(raw)`.
- **L112–114:** Blank lines.
- **L115–123 (`make_assessment`):** Computes numbers via `calculator.assess(state["profile"])`, gets an AI explanation (falling back to `explain_fallback` on error), caches both in `state["assessment"]`, and returns combined Markdown.
- **L124–125:** Blank lines.
- **L126–135 (`generate_plan`):** Computes targets (`calculator.assess`), filters allowed menu (`foods.allowed_foods` → `foods.food_menu`), calls `ai.make_plan` for `["Monday"]` or `WEEK`, validates non-empty `"days"`, and stores `state["plan"]`.
- **L136–138:** Blank lines + `_NONE_ALLERGIES` set.
- **L141–156 (`_apply_updates`):**
  - **L143–146:** Ignores non-dicts; filters keys through `EDITABLE` and drops `None` values.
  - **L147–152:** Strips sentinel strings (`"none"`, `"no allergies"`, etc.) from `allergies` list updates and marks `allergies_confirmed = True`.
  - **L153–156:** Re-instantiates `Profile(**{**old.model_dump(), **clean})` (raising `ValidationError` on invalid bounds), saves to `state["profile"]` and `db.save_profile`, and returns the list of changed field names.
- **L157–159:** Blank lines.
- **L160–188 (`_collect`):**
  - **L161–164:** Calls `ai.profile_chat` and applies extracted updates.
  - **L165–167:** If assessment or meal-plan fields are still missing, stays in `collecting` and returns the AI's next prompt.
  - **L169–172:** Checks `18 <= p.age <= 80` before entering confirmation so underage/over-80 ages don't loop through `confirming`.
  - **L174–183:** If already in `confirming`, nothing changed this turn, and `user_confirms` is `True`: runs `make_assessment`, sets `confirmed = True`, saves to SQLite, moves to `active`, and returns two messages (`Assessment Agent` + `Meal Planning Agent`).
  - **L185–188:** Otherwise enters `confirming` and displays `profile_summary(p)`.
- **L189–190:** Blank lines.
- **L191–245 (`_active`):**
  - **L193–198:** Finds the last assistant message, calls `ai.route` (defaulting to `NUTRITION_QUESTION` on error), and extracts `intent` and `request`.
  - **L200–218 (`UPDATE_PROFILE`):** Runs `ai.profile_chat`, applies changes, clears `state["plan"] = None` (invalidating outdated plans), and recalculates `make_assessment`. If `assess` fails (e.g., age updated to `< 18` or `> 80`), clears `state["assessment"]`, saves `confirmed = False` to SQLite, and returns to `collecting`.
  - **L220–225 (`ASSESSMENT`):** Displays `state["assessment"]` (or calls `make_assessment` if `None`).
  - **L227–229 (`FOOD_ANALYSIS`):** Calls `ai.parse_meal` against the full starter food menu, calculates via `planner.analyse_items`, and formats with `food_markdown`.
  - **L231–234 (`DAILY_PLAN`, `WEEKLY_PLAN`):** Calls `generate_plan` and returns `plan_markdown(plan) + AFTER_PLAN`.
  - **L236–242 (`MEAL_CHANGE`):** If no plan exists yet, asks whether they want daily or weekly; otherwise updates `state["plan"]` by passing `previous=old["raw"]` into `generate_plan`.
  - **L244–245 (`NUTRITION_QUESTION` fallback):** Calls `ai.answer_question(msg, context)`.
- **L246–247:** Blank lines.
- **L248–256 (`handle_message`):** Public entry point called by `app.py`. Dispatches to `_active` or `_collect`, catching Pydantic `ValidationError` cleanly (`Profile Agent` prompt) and any unexpected exception cleanly (`System` error message).

---

### 6.9 `app.py` — Streamlit Web Interface

`app.py` contains only UI rendering and calls into `chat`, `ai`, `foods`, `planner`, and `db`.

- **L1:** `"""NutriMate AI - simple Streamlit app. Run:  streamlit run app.py"""`
- **L2–3:** Imports `pandas as pd` and `streamlit as st`.
- **L5–6:** Imports internal modules (`ai`, `chat`, `db`, `foods`, `planner`) and `Profile`.
- **L7:** Blank line.
- **L8:** `st.set_page_config(page_title="NutriMate AI", page_icon="🥗", layout="wide")` — Configures browser tab title, emoji icon, and wide layout.
- **L9:** Blank line.
- **L10–13:** Initializes `st.session_state` on the user's first page load via `chat.init_state(st.session_state)` and creates shorthand aliases `state` and `profile`.
- **L14–15:** Blank lines.
- **L16–18 (`show_table`):** Renders non-empty list-of-dict rows as a full-width Streamlit dataframe without an index column.
- **L19–20:** Blank lines.
- **L21–25 (`show_totals`):** Displays 5 side-by-side `st.metric` cards (`Calories`, `Protein g`, `Carbs g`, `Fat g`, `Fibre g`).
- **L26–28:** Blank lines.
- **L29–35 (Sidebar):**
  - **L30–31:** Shows `"Your profile"` and non-empty profile fields via `st.json(...)`.
  - **L32–35:** `"Reset profile"` button overwrites SQLite with an empty `Profile()`, resets `st.session_state` via `chat.init_state`, and calls `st.rerun()`.
- **L36:** Blank line.
- **L37–38:** Creates the 4 tabs: `💬 Chat`, `📊 Body assessment`, `🍛 Food analysis`, `🗓️ Meal plan`.
- **L39–52 (Tab 1 — Chat):**
  - **L42–46:** Replays `(role, msg, agent)` history from `state["chat"]`, showing an agent caption (`🤖 ...`) above assistant bubbles.
  - **L47–52:** Reads `st.chat_input("Type here...")`, calls `chat.handle_message(state, user_msg)` inside a spinner, appends user and assistant messages to `state["chat"]`, and forces `st.rerun()` so the updated chat and sidebar render immediately.
- **L53–70 (Tab 2 — Body assessment):**
  - **L56–58:** Shows an info message until `state["assessment"]` exists.
  - **L59–70:** Displays two rows of 3 metric cards (BMR, TDEE, Daily calorie target; Protein, Carbs, Fat) plus the `"In simple words"` markdown explanation.
- **L71–89 (Tab 3 — Food analysis):**
  - **L74–76:** Provides a text area for meal descriptions.
  - **L77–89:** On **Analyse**, calls `ai.parse_meal` + `planner.analyse_items`, displays the food table, totals metrics, any `st.warning` problems (missing grams / unknown food), and a disclaimer caption (catching errors in `st.error`).
- **L90–124 (Tab 4 — Meal plan):**
  - **L93–94:** Requires `profile.confirmed` first.
  - **L96–104:** Radio selector (`Daily` / `Weekly`), optional special request input, and **Generate plan** button calling `chat.generate_plan(state, kind.lower(), request)`.
  - **L106–119:** If `state["plan"]` exists (whether created in Chat or in this tab), renders each day, each meal's dish name, food table, warnings, and a green `st.success` bar comparing day totals against targets.
  - **L120–124:** For `"weekly"` plans, renders `🛒 Grocery list` using `planner.grocery_list(plan["raw"])`.

---

### 6.10 `tests/conftest.py` & `tests/test_nutrimate.py` — Automated Offline Tests

#### `tests/conftest.py` (Lines 1–26)
- **L1:** Module docstring.
- **L2–5:** Imports `os`, `sys`, `types`, `pytest`.
- **L6:** Blank line.
- **L7–9:** Adds project root to `sys.path` so `pytest` can import project modules from any working directory.
- **L10:** Blank line.
- **L11–17:** Tries `import crewai`; if `crewai` is missing in the active Python environment, registers a lightweight stub in `sys.modules` for `Agent`, `Task`, `Crew`, `LLM`. When running inside `venv` (where `crewai` is installed), the real package is imported.
- **L18:** Blank line.
- **L19:** Imports `db`.
- **L20–21:** Blank lines.
- **L22–26 (`isolated_db` fixture, `autouse=True`):** Redirects `db.DB` to `tmp_path / "test_nutrimate.db"` and clears `USDA_API_KEY` for every test so tests never touch the user's real `nutrimate.db` or make external network calls.

#### `tests/test_nutrimate.py` (Lines 1–255)
- **L1–11:** Imports test dependencies and project modules (`ai`, `calculator`, `chat`, `db`, `foods`, `planner`, `Profile`).
- **L12–13:** Blank lines.
- **L14–31 (`_full_profile`):** Helper building a complete valid adult vegetarian profile with keyword overrides.
- **L32–34:** Blank lines + section comment.
- **L35–42 (`test_calculator_assess_and_safety_floor`):** Verifies female weight-loss floor (`>= 1200`), BMR/TDEE ordering, and `ValueError` for `age=16`.
- **L43–45:** Blank lines + section comment.
- **L46–54 (`test_foods_find_case_and_whitespace_insensitive`):** Verifies `"  Rice, Cooked  "` resolves to `"rice, cooked"` locally and unknown foods return `(None, "not found")`.
- **L55–56:** Blank lines.
- **L57–93 (`test_allowed_foods_phrased_allergies`):** Verifies phrased allergies (`"peanut allergy"` keeps almonds, `"groundnut"`, `"tree nuts"`, `"dairy allergy"`, `"milk allergy"`, `"lactose intolerance"`, `"gluten intolerance"`, `"wheat allergy"`, `"celiac"`, `"soybean"`, `"chickpea"` excluding `besan`).
- **L94–95:** Blank lines.
- **L96–118 (`test_allowed_foods_dislikes_and_false_positives`):** Verifies `"rava idli"` excludes `idli`, `"butter paneer"` excludes `paneer`, `"green peas"` keeps `peanuts, raw`, `"butter"` keeps `buttermilk`, `"coconut oil"` keeps `cooking oil`, `"oil"` keeps `mixed vegetables, cooked (no oil)`, and `"none"` sentinel excludes nothing.
- **L119–121:** Blank lines + section comment.
- **L122–136 (`test_planner_analyse_items_validation_and_totals`):** Verifies valid scaling alongside rejection of negative grams, zero grams, `None`, `bool` (`True`), `"nan"`, `food=None`, and unknown food.
- **L137–138:** Blank lines.
- **L139–161 (`test_planner_grocery_list_combines_case_and_skips_malformed`):** Verifies `"Rice, cooked"` + `"rice, cooked"` merge to `250`, and missing `"food"` / `None` / `-20` entries are safely skipped.
- **L162–164:** Blank lines + section comment.
- **L165–181 (`test_ai_run_json_resilient`):** Monkeypatches `ai.run_agent` to test fenced JSON with prose, unfenced JSON with prose, `{"items": [...]}` unwrapping in `parse_meal`, and `JSONDecodeError` on garbage text.
- **L182–184:** Blank lines + section comment.
- **L185–187 (`test_missing_for_plan_with_non_empty_allergies`):** Verifies non-empty `allergies` fulfills the allergy check even if `allergies_confirmed=False`.
- **L188–189:** Blank lines.
- **L190–255 (`test_chat_lifecycle_and_invalid_age_update`):** Simulates a full 4-turn conversation (`collecting` with out-of-range age `16` + `"none"` allergy cleanup → correcting age to `22` → `confirming` with `"yes"` → `active` → updating age to `15` clears stale assessment, unconfirms profile in SQLite, returns to `collecting`, and stays `collecting` after reload).

---

## 7. Running the Platform & Checking Everything Works

### Prerequisites
- **Python 3.10 to 3.13** (this project uses **Python 3.12.11** in `venv/`, because `crewai[google-genai]` targets 3.10–3.13).
- A valid **`GEMINI_API_KEY`** from Google AI Studio (`https://aistudio.google.com/apikey`) in `.env`.

### Step 1: Create & Activate Virtual Environment and Install Packages
From inside the `Nutrimate AI` folder in PowerShell:
```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```
*(Or using `uv` with Python 3.12: `uv venv venv --python 3.12` followed by `uv pip install --python venv\Scripts\python.exe -r requirements.txt`.)*

### Step 2: Configure `.env`
Ensure `.env` has no spaces around `=` and no quotes:
```env
GEMINI_API_KEY=<your-google-ai-studio-api-key>
NUTRIMATE_MODEL=gemini/gemini-flash-lite-latest
USDA_API_KEY=
```

### Step 3: Run Automated Tests (No API Key / Internet Required)
```powershell
venv\Scripts\pytest.exe -v
```
Expected result: `9 passed`.

### Step 4: Verify Live Gemini Connection (Optional Quick Smoke Check)
```powershell
venv\Scripts\python.exe -c "import ai; print(ai.route('What would you like next?', 'daily meal plan'))"
```
Expected output: `{'intent': 'DAILY_PLAN', 'request': 'daily meal plan'}` (confirms `.env`, `NUTRIMATE_MODEL`, `GEMINI_API_KEY`, and CrewAI all work together).

### Step 5: Launch the Streamlit Web App
```powershell
venv\Scripts\activate
streamlit run app.py
```
Open **http://localhost:8501** in your browser (Streamlit usually opens it automatically). Press `Ctrl + C` in the terminal to stop the server.

---

## 8. Live Video Demo Checklist & Troubleshooting

### Suggested Video Walkthrough Flow
1. **Intro & Problem Statement:** Show why asking a raw LLM for calories fails vs. NutriMate's *"AI parses text, Python does math"* design.
2. **Project & `.env` Tour:** Show folder layout (`models.py` → `calculator.py` → `foods_data.json` → `foods.py` → `planner.py` → `ai.py` → `chat.py` → `app.py`) and explain `.env` (keeping your key blurred/hidden on screen!).
3. **Run `pytest -v` in Terminal:** Show all 9 offline unit tests passing.
4. **Launch `streamlit run app.py`:** Show http://localhost:8501 opening.
5. **Demo Stage 1 (`collecting`):** Type `"Hi, I'm Asha, 22, 160 cm, 55 kg, female"`; watch the sidebar JSON update live and the Profile Agent ask for the remaining fields (goal, activity, diet, meals/day, allergies).
6. **Demo Stage 2 (`confirming`):** Finish fields (e.g., `"moderate activity, maintain weight, vegetarian, 4 meals, peanut allergy"`), show the summary check, then reply `"yes"`.
7. **Demo Stage 3 (`active`) & Tabs:**
   - Show the **Assessment Agent** reply in Chat and switch to the **📊 Body assessment** tab.
   - Test **Food analysis** in Chat (`"2 chapati, 150 g toor dal, 1 bowl curd"`) to demonstrate exact piece conversion (`2 x 40 g`) AND the safety warning refusing to guess `"1 bowl"`! Also show the **🍛 Food analysis** tab.
   - Ask for a **`weekly plan`** (or use **🗓️ Meal plan** tab) and show that peanuts are excluded, day totals appear beside targets, and the **🛒 Grocery list** aggregates grams across all 7 days.
   - Ask `"replace rice with chapati"` (`MEAL_CHANGE`) and `"what is BMR?"` (`NUTRITION_QUESTION`).
   - Update weight (`"I now weigh 58 kg"`): show `UPDATE_PROFILE` recalculating targets and clearing the outdated plan.
   - Refresh the browser page to show `nutrimate.db` persistence, and demonstrate **Reset profile** in the sidebar.

### Quick Troubleshooting Reference
| Error / Symptom | Cause & Fix |
|---|---|
| `ModuleNotFoundError: No module named 'crewai'` | Running system Python instead of `venv`. Activate `venv\Scripts\activate` or install `crewai[google-genai]`. |
| `400 INVALID_ARGUMENT / API_KEY_INVALID` | Invalid key in `.env` or spaces/quotes. Paste a valid Google AI Studio key into `.env` (`ai.py` auto-reloads `.env` on next request). |
| `429` / Quota / Rate limit error | Gemini free-tier rate limit hit (weekly plans use large prompts). Wait ~60 s or adjust `NUTRIMATE_MODEL` in `.env`. |
| `Need a weight in grams` warning | Used `"bowl"`, `"cup"`, or `"plate"`. Specify grams instead (e.g., `150 g curd`). |
| `not found in any database` warning | Food isn't in `foods_data.json` and `USDA_API_KEY` is blank. Add the item to `foods_data.json` or set `USDA_API_KEY`. |
| Profile stuck or wrong data | Click **Reset profile** in the sidebar or stop the app and delete `nutrimate.db`. |

---

## 9. Key Concepts Glossary (For Video Slides & Narration)

- **Deterministic vs. Probabilistic Computing:** LLMs are probabilistic (great at reading messy human sentences and generating meal ideas); Python math and Pydantic schemas are deterministic (exact formulas, strict bounds, zero arithmetic mistakes).
- **Environment Variables & `.env`:** Key-value configuration stored outside source code (`GEMINI_API_KEY`, `NUTRIMATE_MODEL`, `USDA_API_KEY`) and loaded via `python-dotenv` so credentials stay private and models can be swapped without code changes.
- **Pydantic Data Validation:** Runtime schema checking (`Profile` in `models.py`) that validates data types and numeric bounds (`age`, `height_cm`, `weight_kg`, `meals_per_day`) and raises `ValidationError` on invalid values.
- **BMR & TDEE (Mifflin-St Jeor):** BMR measures resting energy expenditure from age, height, weight, and biological sex; TDEE multiplies BMR by an activity factor (`1.2`–`1.9`), then adjusts for weight loss/maintenance/gain while enforcing safe minimum calorie floors (`1500` male / `1200` female).
- **CrewAI Single-Agent Pattern (`ai.py`):** Each helper creates one `Agent`, one `Task`, and one `Crew`, keeping prompts focused and easy to test while Python (`chat.py`) controls routing and multi-stage state transitions.
- **Intent Routing (`ai.route`):** Two-step pattern in the `active` stage where a router LLM call classifies the user's message into one of 7 intents before invoking the matching Python logic or specialist agent.
- **Prompt Constraining & Pre-Filtering (`foods.py`):** Filtering diet compatibility, allergies, and dislikes in Python *before* sending the food list to the LLM so forbidden foods never appear in the menu prompt.
- **Resilient JSON Extraction (`run_json`):** Recovering valid JSON even if an LLM wraps its response in markdown code fences or explanatory prose.
- **Local Persistence (`db.py` & `st.session_state`):** `st.session_state` preserves chat, assessment, and meal plans during a Streamlit session, while SQLite (`nutrimate.db`) persists the confirmed `Profile` across server restarts.
- **Offline Testing (`pytest` & `monkeypatch`):** Replacing LLM calls with predictable Python functions and redirecting SQLite to a temporary folder (`tests/conftest.py`) so logic and state transitions can be tested rapidly without API keys or internet access.
