"""NutriMate AI - simple Streamlit app. Run:  streamlit run app.py"""
import pandas as pd
import streamlit as st

import ai, chat, db, foods, planner
from models import Profile

st.set_page_config(page_title="NutriMate AI", page_icon="🥗", layout="wide")

if "profile" not in st.session_state:
    chat.init_state(st.session_state)
state = st.session_state
profile: Profile = state["profile"]


def show_table(rows):
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)


def show_totals(t: dict):
    c = st.columns(5)
    for col, (label, key) in zip(c, [("Calories", "kcal"), ("Protein g", "protein"),
                                     ("Carbs g", "carbs"), ("Fat g", "fat"), ("Fibre g", "fibre")]):
        col.metric(label, t[key])


# ---- sidebar: profile summary ----
with st.sidebar:
    st.header("Your profile")
    st.json({k: v for k, v in profile.model_dump().items() if v not in (None, [], False)})
    if st.button("Reset profile"):
        db.save_profile(Profile())
        chat.init_state(st.session_state)
        st.rerun()

tab_chat, tab_body, tab_food, tab_plan = st.tabs(
    ["💬 Chat", "📊 Body assessment", "🍛 Food analysis", "🗓️ Meal plan"])

# ---- Chat tab: one conversation, the app picks the right agent ----
with tab_chat:
    for role, msg, agent in state["chat"]:
        with st.chat_message(role):
            if agent:
                st.caption(f"🤖 {agent}")
            st.markdown(msg)
    if user_msg := st.chat_input("Type here..."):
        with st.spinner("Thinking..."):
            replies = chat.handle_message(state, user_msg)
        state["chat"].append(("user", user_msg, None))
        state["chat"] += [("assistant", text, agent) for text, agent in replies]
        st.rerun()

# ---- Body assessment tab ----
with tab_body:
    a = state.get("assessment")
    if not a:
        st.info("Finish and confirm your profile in the Chat tab to see your body assessment here.")
    else:
        n = a["numbers"]
        c = st.columns(3)
        c[0].metric("BMR (energy at rest)", f"{n['bmr']} kcal")
        c[1].metric("TDEE (with activity)", f"{n['tdee']} kcal")
        c[2].metric("Daily calorie target", f"{n['calories']} kcal")
        c = st.columns(3)
        c[0].metric("Protein", f"{n['protein_g']} g")
        c[1].metric("Carbs", f"{n['carbs_g']} g")
        c[2].metric("Fat", f"{n['fat_g']} g")
        st.subheader("In simple words")
        st.markdown(a["explanation"])

# ---- Food analysis tab ----
with tab_food:
    st.write("Describe what you ate, e.g. *2 chapati, 150 g cooked rice, 100 g curd and 150 g toor dal*. "
             "(You can also just ask in the Chat tab.)")
    text = st.text_area("Your meal")
    if st.button("Analyse") and text.strip():
        try:
            with st.spinner("Analysing..."):
                items = ai.parse_meal(text, foods.food_menu(list(foods.FOODS.values())))
                res = planner.analyse_items(items)
            show_table(res["rows"])
            if res["rows"]:
                show_totals(res["total"])
            for p in res["problems"]:
                st.warning(p)
            st.caption("Values are per the listed source; homemade food varies. Starter table values are approximate.")
        except Exception as e:
            st.error(f"Could not analyse: {e}")

# ---- Meal plan tab (shows the latest plan, whether made here or in the chat) ----
with tab_plan:
    if not profile.confirmed:
        st.info("Finish and confirm your profile in the Chat tab first.")
    else:
        kind = st.radio("Plan type", ["Daily", "Weekly"], horizontal=True)
        request = st.text_input("Any special request? (optional)",
                                placeholder="e.g. more protein, no rice at dinner")
        if st.button("Generate plan"):
            try:
                with st.spinner("Planning meals (weekly plans take a minute)..."):
                    chat.generate_plan(state, kind.lower(), request)
            except Exception as e:
                st.error(f"Could not make the plan: {e}")

        if state.get("plan"):
            plan = state["plan"]
            targets = plan["targets"]
            for day in planner.analyse_plan(plan["raw"]):
                st.subheader(day["day"])
                for m in day["meals"]:
                    st.markdown(f"**{m['meal']}** - {m['dish']}")
                    show_table(m["rows"])
                    for p in m["problems"]:
                        st.warning(p)
                t = day["total"]
                st.success(f"Day total: {t['kcal']} kcal (target {targets['calories']}), "
                           f"protein {t['protein']} g (target {targets['protein_g']}), "
                           f"carbs {t['carbs']} g, fat {t['fat']} g")
            if plan["kind"] == "weekly":
                st.subheader("🛒 Grocery list")
                groceries = planner.grocery_list(plan["raw"])
                st.dataframe(pd.DataFrame(groceries.items(), columns=["Item", "Total grams"]),
                             hide_index=True, use_container_width=True)
