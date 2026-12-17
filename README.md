<div align="center">

<img src="./assets/project-hero.svg" width="100%" alt="Nutrimate-AI project banner">

</div>

# 🥗 NutriMate AI

A simple, student-friendly nutrition assistant built with **CrewAI**, **Google Gemini** and **Streamlit**.

It can:

1. Chat with you to build and confirm your **profile** (age, height, weight, goal, diet, allergies...).
2. Calculate your **BMR, TDEE, daily calories and macros** and explain them in simple language.
3. **Analyse food** you describe, e.g. "2 chapati, 150 g rice, 100 g curd".
4. Generate a **daily or weekly Indian meal plan**, with calories and macros per meal, and change it on request.
5. Create a **grocery list** for the weekly plan.
6. Pick the right agent automatically for each chat message.

> **Key idea:** the AI only *reads text and picks foods and gram amounts*. Every number
> (calories, protein, totals, grocery quantities) is calculated by normal Python code from a
> food table. This stops the AI from making up nutrition values.

---

## Table of contents

1. [What you need](#1-what-you-need)
2. [Setup, step by step](#2-setup-step-by-step)
3. [Get your API keys](#3-get-your-api-keys)
4. [Run the app](#4-run-the-app)
5. [How to use the app](#5-how-to-use-the-app)
6. [Project structure](#6-project-structure)
7. [How it works inside](#7-how-it-works-inside)
8. [Add or fix foods](#8-add-or-fix-foods)
9. [Change the calculation settings](#9-change-the-calculation-settings)
10. [Run the tests](#10-run-the-tests)
11. [Troubleshooting](#11-troubleshooting)
12. [Limitations and disclaimer](#12-limitations-and-disclaimer)

---

## 1. What you need

| Requirement | Details |
|---|---|
| Python | 3.10 to 3.13 (check with `python --version`). Use a version your installed CrewAI supports. |
| Gemini API key | **Required.** Free from Google AI Studio (see step 3). |
| USDA API key | *Optional.* Only used when a food is not in our starter table. |
| Internet | Needed to install packages and to call Gemini. |

---

## 2. Setup, step by step

### Step 1: Open the project folder

Unzip/extract the project and open a terminal inside the `nutrimate` folder. You should see
`app.py`, `ai.py`, `requirements.txt` and the other files there.

### Step 2: Create a virtual environment

A virtual environment keeps this project's packages separate from the rest of your computer.

**Windows (PowerShell or Command Prompt)**
```
python -m venv venv
venv\Scripts\activate
```

**macOS / Linux**
```
python3 -m venv venv
source venv/bin/activate
```

When it works, you will see `(venv)` at the start of your terminal line.

### Step 3: Install the packages

```
pip install -r requirements.txt
```

This can take a few minutes because CrewAI is a large package. Note that `requirements.txt`
uses `crewai[google-genai]` (not plain `crewai`). The `[google-genai]` part is what lets
CrewAI talk to Gemini.

### Step 4: Create your `.env` file

Copy the example file:

**Windows**
```
copy .env.example .env
```

**macOS / Linux**
```
cp .env.example .env
```

Then open `.env` in any text editor and fill it in (see the next section for the keys):

```
GEMINI_API_KEY=paste_your_key_here
NUTRIMATE_MODEL=gemini/gemini-2.0-flash
USDA_API_KEY=
```

Rules for the `.env` file:
- No spaces around the `=` sign and no quotes around the values.
- Never share this file or upload it to GitHub. It contains your private keys.

---

## 3. Get your API keys

### Gemini API key (required)

1. Go to **https://aistudio.google.com/apikey** and sign in with a Google account.
2. Click **Create API key**.
3. Copy the key and paste it after `GEMINI_API_KEY=` in your `.env` file.

### Choosing the model (`NUTRIMATE_MODEL`)

- The value must start with `gemini/`, for example `gemini/gemini-2.0-flash`.
- Model names change over time. If you get a "model not found" error, check the current model
  names in Google AI Studio and update this one line. No code changes are needed.

### USDA API key (optional)

Only needed if you want foods outside our starter table to be looked up online.

1. Sign up for a free key at **https://fdc.nal.usda.gov/api-key-signup**.
2. Paste it after `USDA_API_KEY=` in `.env`.

If you leave it blank, the app still works. Unknown foods will simply show a warning instead
of a result.

---

## 4. Run the app

Make sure your virtual environment is active (you see `(venv)`), then run:

```
streamlit run app.py
```

Your browser opens automatically at **http://localhost:8501**. If it does not, open that
address yourself. To stop the app, press `Ctrl + C` in the terminal.

Next time you want to use it, you only need to repeat: *activate the venv, then run the
streamlit command*.

---

## 5. How to use the app

The app has a **sidebar** (your saved profile) and **four tabs**. Almost everything happens in
the **Chat** tab. The other tabs show the same results in a nicer layout.

### How the chat works (the 3 stages)

```
1. COLLECTING  ->  Profile Agent asks questions, 2-3 at a time, and saves your answers
2. CONFIRMING  ->  the app shows a summary of your profile and asks "Is everything correct?"
3. ACTIVE      ->  after you say "yes": Assessment Agent shows your numbers, then the
                   Meal Planning Agent asks what you want next. From now on a Router
                   picks the right agent for every message you type.
```

Each reply in the chat shows a small label such as **🤖 Food Analysis Agent**, so you can see
which agent answered.

### Stage 1: Build your profile (Profile Agent)

Just talk normally. Example:

> **You:** Hi, I'm Asha, 21 years old, 160 cm and 55 kg.
> **Profile Agent:** Nice to meet you, Asha! Are you male or female (for the calorie formula), and is your goal to lose, maintain or gain weight?

The profile needs these things:

| For the body assessment | For meal plans (also needs everything on the left) |
|---|---|
| age, height, weight | diet type (vegan / vegetarian / eggetarian / non-vegetarian) |
| male or female (for the formula) | meals per day |
| goal (lose / maintain / gain) | allergies (say **"none"** if you have none) |
| activity level | |

Optional extras it remembers: dislikes, food preferences (e.g. "South Indian"), budget.

It never guesses your sex, allergies or diet. It always asks.

### Stage 2: Confirm your profile

When nothing is missing, the app lists your whole profile. Reply **yes** to confirm, or tell it
what to change (e.g. "my weight is 58 kg") and it will show the updated summary again.

### Stage 3: Assessment, then anything you like

After you confirm, the **Assessment Agent** shows your BMR, TDEE, daily calorie target and
macro targets **in the chat**, with a short explanation in simple language. The same result,
with the same explanation, is saved in the **📊 Body assessment** tab.

Then the **Meal Planning Agent** asks what you want next. Type anything natural. The Router
chooses the agent:

| You type... | Agent used |
|---|---|
| "daily", "make me a one day plan" | Meal Planning Agent (daily plan) |
| "weekly plan", "I need a grocery list" | Meal Planning Agent (weekly plan + grocery list) |
| "replace rice with chapati", "make it vegan" | Meal Planning Agent (changes your current plan) |
| "calories in 2 chapati and 150 g dal" | Food Analysis Agent |
| "show my calorie target again" | Assessment Agent |
| "I now weigh 58 kg", "I'm allergic to nuts" | Profile Agent, then a fresh assessment |
| "Is dal good for protein?", "hi", "thanks" | Nutrition Q&A Agent |

If you update your profile, the assessment is recalculated automatically and old meal plans
are cleared (they no longer match your numbers).

> Each message after confirmation uses two AI calls (router + specialist), so replies can take
> a few seconds. Weekly plans take the longest.

### The other tabs

- **📊 Body assessment:** your numbers as big metrics, plus the "In simple words" explanation.
  Empty until you confirm your profile.
- **🍛 Food analysis:** a form version of food analysis. Type a meal and press **Analyse** to get
  a table and totals. (You can do the same in the chat.)
- **🗓️ Meal plan:** shows the latest plan as tables, whether it was created in the chat or here.
  You can also choose Daily/Weekly, add a special request and press **Generate plan**.
  Weekly plans end with a grocery list.

Food analysis tips:
- Pieces like chapati, idli, egg and banana use standard sizes from the food table.
- For **bowl, cup, plate or spoon** the app does **not guess**. It asks for grams instead.
- Raw and cooked foods are separate entries (for example "rice, cooked" and "poha, raw").
- If oil or ghee was used, add it, for example `5 g cooking oil`.

Meal plans only use foods that fit your diet, allergies and dislikes.

Other things to know:
- Your profile is saved in a local file (`nutrimate.db`). If you come back later, the app
  remembers you and skips straight to stage 3.
- The sidebar **Reset profile** button clears everything and starts again.

---

## 6. Project structure

```
nutrimate/
├── app.py             # The Streamlit screens (UI only)
├── chat.py            # The chat brain: stages, routing, which agent answers
├── ai.py              # The CrewAI agents + Gemini setup
├── calculator.py      # BMR, TDEE, calorie and macro maths
├── planner.py         # Turns AI output into numbers, tables, grocery list
├── foods.py           # Food lookup + diet/allergy filtering
├── foods_data.json    # Starter food table (per 100 g), edit freely
├── models.py          # The Profile data model
├── db.py              # Saves the profile in SQLite
├── tests/             # Automated tests (no API key needed)
├── requirements.txt   # Python packages
├── .env.example       # Template for your keys
└── README.md          # This file
```

**Suggested reading order for learning the code:**
`models.py` -> `calculator.py` -> `foods_data.json` -> `foods.py` -> `planner.py` -> `ai.py` -> `chat.py` -> `app.py`

---

## 7. How it works inside

### The CrewAI agents (`ai.py`)

Each helper function creates one **Agent** + one **Task** + one **Crew**. That is the simplest
way to use CrewAI.

| Function | Agent | Job |
|---|---|---|
| `route` | Chat router | Reads your message and picks the intent (plan, food, question...) |
| `profile_chat` | Profile Agent | Extracts profile facts, asks the next questions, detects "yes, confirmed" |
| `explain_assessment` | Assessment Agent | Explains your calculated numbers in simple language |
| `parse_meal` | Food Analysis Agent | Turns "2 chapati and dal" into `[{food, grams}]` |
| `make_plan` | Meal Planning Agent | Chooses foods and grams for each meal and day, and applies change requests |
| `answer_question` | Nutrition Q&A Agent | Answers general nutrition questions and greetings |

### Data flow

```
Chat message
   |
   |-- not confirmed yet --> profile_chat (AI) --> validated Profile --> saved in SQLite
   |                              |
   |                       you say "yes"
   |                              v
   |            calculator.assess() (Python maths) + explain_assessment (AI words)
   |
   |-- confirmed --> route (AI) picks an intent
                        |-- FOOD_ANALYSIS --> parse_meal (AI) --> planner.analyse_items (Python)
                        |-- DAILY/WEEKLY_PLAN, MEAL_CHANGE --> make_plan (AI) --> planner (Python)
                        |-- UPDATE_PROFILE --> profile_chat (AI) --> new assessment
                        |-- ASSESSMENT / NUTRITION_QUESTION --> saved result / answer_question (AI)
```

### Why numbers can be trusted more

- The AI never writes calories. It returns only food names and grams.
- Python multiplies grams by the per-100 g values from `foods_data.json`.
- A missing quantity or unknown food gives a warning, **never an invented value**.
- The profile is validated by Pydantic. A bad age or height is rejected.
- The AI cannot mark your profile as confirmed. Only your "yes" can.
- The assessment explanation is written by the AI, but the numbers come from `calculator.py`.
  If the AI is unavailable, a simple Python-written explanation is used instead.

### Lookup order for a food

1. Our starter table (`foods_data.json`).
2. USDA FoodData Central (only if `USDA_API_KEY` is set).
3. Not found, so a warning is shown and the food is not counted.

---

## 8. Add or fix foods

Open `foods_data.json`. Each food is one line. Example:

```json
{"name":"upma, cooked","kcal":120,"protein":3.0,"carbs":19,"fat":3.5,"fibre":1.5,
 "diet":"vegan","allergens":[]}
```

| Field | Meaning |
|---|---|
| `name` | Name shown in the app. Say "cooked" or "raw" in it. |
| `kcal`, `protein`, `carbs`, `fat`, `fibre` | Values **per 100 g** |
| `diet` | The *strictest* diet that can eat it: `vegan`, `vegetarian`, `eggetarian` or `non_vegetarian` |
| `allergens` | Words like `"dairy"`, `"milk"`, `"nuts"`, `"gluten"`, `"soy"`, `"egg"`. Used for allergy filtering. |
| `unit`, `unit_g` | *Optional.* A typical piece and its weight, e.g. `"unit":"idli","unit_g":40` |

Tips:
- Keep the JSON valid. Every line except the last ends with a comma. Use a JSON validator if the app fails to start.
- Take values from a trustworthy source such as the **Indian Food Composition Tables (IFCT 2017)** or **USDA FoodData Central**, and keep raw and cooked separate.
- Restart the app after editing the file.

---

## 9. Change the calculation settings

Everything is at the top of `calculator.py`:

```python
ACTIVITY   = {...}   # activity multipliers (1.2 to 1.9)
GOAL_KCAL  = {"weight_loss": -300, "maintenance": 0, "weight_gain": 250}
MACRO_SPLIT = {"protein": 0.25, "carbs": 0.45, "fat": 0.30}   # must total 1.0
MIN_KCAL   = {"male": 1500, "female": 1200}                   # safety floor
```

- BMR uses the **Mifflin-St Jeor** equation.
- `TDEE = BMR × activity multiplier`, and the target is `TDEE + goal adjustment`.
- Protein and carbs use 4 kcal per gram; fat uses 9 kcal per gram.
- If you change `MACRO_SPLIT`, make sure the three numbers add up to exactly 1.0.
- The app only supports ages 18 to 80.

---

## 10. Run the tests

```
pytest
```

The tests check the calculator, food scaling, diet and allergy filters, missing-data handling,
the grocery list, and the whole chat flow (collecting, confirming, assessment, routing to each agent). They need **no API key and no internet**.

---

## 11. Troubleshooting

| Problem | What to do |
|---|---|
| `ImportError: Google Gen AI native provider not available` | You installed plain `crewai`. Run `pip install "crewai[google-genai]"` (or reinstall with `requirements.txt`). |
| `streamlit: command not found` | Activate your virtual environment first (Step 2), then try again. |
| "API key not valid" or authentication errors | Re-check `GEMINI_API_KEY` in `.env`: no spaces, no quotes. Restart the app after editing `.env`. |
| "Model not found" | Update `NUTRIMATE_MODEL` in `.env` to a current Gemini model, keeping the `gemini/` prefix. |
| `429` / quota / rate limit errors | You hit the free-tier limit. Wait a minute and try again, or use a different model. Weekly plans use the most requests. |
| "Could not make the plan" with a JSON error | The AI sometimes returns badly formatted text. Press **Generate plan** again. |
| A food shows "not found in any database" | Add it to `foods_data.json` (Section 8), or set `USDA_API_KEY`. |
| A warning asks for grams | You used bowl, cup or plate. Type the weight in grams instead. |
| Body assessment or Meal plan tab says to finish your profile | Complete and confirm your profile in the Chat tab. For allergies, say "none" if you have none. |
| The chat keeps asking me to confirm | Reply with a clear "yes". If you also change something in the same message, it shows the updated summary and asks again. |
| The chat picked the wrong agent | Rephrase more directly, e.g. "calories in 100 g rice" or "give me a weekly plan". |
| Profile seems stuck with old or wrong info | Click **Reset profile** in the sidebar, or delete the `nutrimate.db` file while the app is stopped. |
| Port 8501 already in use | Run `streamlit run app.py --server.port 8502`. |
| Changes to code do not appear | Stop the app (`Ctrl + C`) and run it again, or press **R** in the browser to rerun. |

---

## 12. Limitations and disclaimer

- **Starter food values are approximate.** `foods_data.json` is a small starter table with rounded
  values. Verify them against IFCT 2017 or USDA before using the app for anything serious.
- **Homemade food varies.** Real dishes change with oil, recipe and portion size. Treat the numbers as estimates.
- **Plans are close to targets, not exact.** The AI picks the portions, so each day shows its total next to your target.
- **Not medical advice.** NutriMate is an educational project. It does not diagnose, treat or replace a doctor or registered dietitian.
  If you have a health condition, are pregnant, are under 18, or have an eating disorder, please talk to a professional.
- **Privacy.** Your profile is stored only on your computer (`nutrimate.db`). Your chat messages are sent to Google Gemini to generate replies.

---

### Ideas for future improvements

- A bigger food table, using the full IFCT dataset (check its licence first).
- A form to add your own foods inside the app.
- A "regenerate day" button that fixes plans that miss the calorie target.
- Saving past meal plans and tracking progress.
