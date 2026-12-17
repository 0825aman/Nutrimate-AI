"""The user profile. One small Pydantic model is all we need."""
from typing import Literal, Optional
from pydantic import BaseModel, Field


class Profile(BaseModel):
    name: Optional[str] = None
    age: Optional[int] = Field(None, ge=1, le=120)
    height_cm: Optional[float] = Field(None, gt=0, le=250)
    weight_kg: Optional[float] = Field(None, gt=0, le=400)
    sex_for_bmr: Optional[Literal["male", "female"]] = None  # always asked, never guessed
    goal: Optional[Literal["weight_loss", "maintenance", "weight_gain"]] = None
    diet: Optional[Literal["vegan", "vegetarian", "eggetarian", "non_vegetarian"]] = None
    activity: Optional[Literal["sedentary", "lightly_active", "moderately_active",
                               "very_active", "extra_active"]] = None
    allergies: list[str] = []
    allergies_confirmed: bool = False   # True even when the user says "no allergies"
    dislikes: list[str] = []
    food_preferences: list[str] = []    # e.g. "South Indian", "likes paneer"
    meals_per_day: Optional[int] = Field(None, ge=1, le=6)
    budget: Optional[str] = None
    confirmed: bool = False             # True once the user confirms the profile summary

    def missing_for_assessment(self):
        need = ["age", "height_cm", "weight_kg", "sex_for_bmr", "goal", "activity"]
        return [f for f in need if getattr(self, f) is None]

    def missing_for_plan(self):
        need = ["diet", "meals_per_day"]
        missing = [f for f in need if getattr(self, f) is None]
        if not self.allergies_confirmed and not self.allergies:
            missing.append("allergies (please say 'none' if you have none)")
        return missing
