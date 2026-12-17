"""Food lookup: our small starter table first, USDA FoodData Central as a fallback."""
import json, os, re
from dotenv import load_dotenv
import requests

load_dotenv()

with open(os.path.join(os.path.dirname(__file__), "foods_data.json"), encoding="utf-8") as f:
    FOODS = {x["name"]: x for x in json.load(f)["foods"]}

_FOODS_LOWER = {k.lower(): v for k, v in FOODS.items()}

DIET_ORDER = ["vegan", "vegetarian", "eggetarian", "non_vegetarian"]
KEYS = ["kcal", "protein", "carbs", "fat", "fibre"]

_NONE_AVOID = {"", "none", "no", "nil", "na", "n/a", "no allergies", "nothing"}
_IGNORE_WORDS = {
    "allergy", "allergies", "allergic", "intolerance", "intolerant",
    "sensitivity", "sensitive", "to", "no", "free", "products", "product",
    "raw", "cooked", "boiled", "fried", "roasted", "dry", "whole", "plain", "mixed",
}
_SYNONYMS = {
    "dairy": {"dairy", "milk", "lactose", "casein", "whey"},
    "milk": {"dairy", "milk", "lactose", "casein", "whey"},
    "lactose": {"dairy", "milk", "lactose", "casein", "whey"},
    "peanut": {"peanut", "groundnut"},
    "groundnut": {"peanut", "groundnut"},
    "gluten": {"gluten", "wheat", "celiac"},
    "wheat": {"gluten", "wheat", "celiac"},
    "celiac": {"gluten", "wheat", "celiac"},
    "soy": {"soy", "soya", "soybean", "tofu"},
    "soya": {"soy", "soya", "soybean", "tofu"},
    "soybean": {"soy", "soya", "soybean", "tofu"},
    "chickpea": {"chickpea", "chole", "chana", "besan"},
    "chole": {"chickpea", "chole", "chana", "besan"},
    "chana": {"chickpea", "chole", "chana", "besan"},
    "besan": {"chickpea", "chole", "chana", "besan"},
    "curd": {"curd", "dahi", "yogurt", "yoghurt"},
    "dahi": {"curd", "dahi", "yogurt", "yoghurt"},
    "yogurt": {"curd", "dahi", "yogurt", "yoghurt"},
    "yoghurt": {"curd", "dahi", "yogurt", "yoghurt"},
}


def _singular(word: str) -> str:
    if len(word) > 4 and word.endswith("ies"): #For example, "berries" becomes "berry" and "cherries" becomes "cherry"
        return word[:-3] + "y"
    if len(word) > 4 and word.endswith("oes"):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def _tokens(text: str) -> set[str]:  #Peanuts, --> peanut, groundnut,
    out = set()
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        out.add(word)
        out.add(_singular(word))
    return out


def _expand_synonyms(tokens: set[str]) -> set[str]:
    expanded = set(tokens)
    for tok in tokens:
        expanded |= _SYNONYMS.get(tok, set())
    return expanded


def scale(per100: dict, grams: float) -> dict:
    """Nutrition for a given weight."""
    return {k: round(per100[k] * grams / 100, 1) for k in KEYS}


def usda_lookup(query: str):
    """Search USDA FoodData Central. Returns (per-100g dict, description) or None."""
    key = os.getenv("USDA_API_KEY")
    if not key:
        return None
    try:
        r = requests.get("https://api.nal.usda.gov/fdc/v1/foods/search", timeout=15, params={
            "api_key": key, "query": query, "pageSize": 1,
            "dataType": "Foundation,SR Legacy"})
        r.raise_for_status()
        foods = r.json().get("foods", [])
        if not foods:
            return None
        # Match nutrients by number (208 energy, 203 protein, 205 carbs, 204 fat, 291 fibre)
        want = {"208": "kcal", "203": "protein", "205": "carbs", "204": "fat", "291": "fibre"}
        out = {k: 0.0 for k in KEYS}
        for n in foods[0].get("foodNutrients", []):
            k = want.get(str(n.get("nutrientNumber")))
            if k and n.get("value") is not None:
                out[k] = n["value"]
        return out, foods[0].get("description", query)
    except Exception:
        return None


def canonical_name(name: str) -> str: #Chapati Cooked - 10, (chapati, cooked - 5)
    """Return the starter-table canonical name when known, else the stripped input."""
    key = name.strip()
    hit = FOODS.get(key) or _FOODS_LOWER.get(key.lower())
    return hit["name"] if hit else key


def find(name: str):
    """Returns (per-100g nutrition, source text) or (None, reason)."""
    if not isinstance(name, str) or not name.strip():
        return None, "not found"
    key = name.strip()
    hit = FOODS.get(key) or _FOODS_LOWER.get(key.lower())
    if hit:
        return hit, "NutriMate starter table (verify against IFCT)"
    usda = usda_lookup(key)
    if usda:
        return usda[0], f"USDA FoodData Central: {usda[1]}"
    return None, "not found"


def allowed_foods(profile) -> list:
    """Foods this user can eat, based on diet, allergies and dislikes."""
    diet_rank = DIET_ORDER.index(profile.diet or "non_vegetarian")
    avoid_phrases = [
        p for w in (profile.allergies + profile.dislikes)
        if isinstance(w, str) and (p := w.strip().lower()) not in _NONE_AVOID
    ]
    avoid_sets = [
        tokens for p in avoid_phrases
        if (tokens := (_tokens(p) - _IGNORE_WORDS))
    ]
    ok = []
    for f in FOODS.values():
        if DIET_ORDER.index(f["diet"]) > diet_rank:
            continue
        clean_name = re.sub(r"\(no [^)]+\)", "", f["name"], flags=re.I)
        base_name = re.split(r"[,(]", clean_name, maxsplit=1)[0]
        base_tokens = _tokens(base_name) - _IGNORE_WORDS
        food_tokens = _expand_synonyms(_tokens(clean_name) | _tokens(" ".join(f["allergens"])))
        allergen_tokens = _expand_synonyms(_tokens(" ".join(f["allergens"])))
        if any(
            a <= food_tokens
            or bool(a & allergen_tokens)
            or (bool(base_tokens) and base_tokens <= a)
            for a in avoid_sets
        ):
            continue
        ok.append(f)
    return ok


def food_menu(foods: list) -> str:
    """Text list of foods (with piece sizes) to show the AI."""
    lines = []
    for f in foods:
        extra = f" (1 {f['unit']} = {f['unit_g']} g)" if "unit" in f else ""
        lines.append(f"- {f['name']}{extra}")
    return "\n".join(lines)
