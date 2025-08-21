
import streamlit as st
import pandas as pd
import numpy as np
import math
import datetime as dt

st.set_page_config(page_title="FitMind AI", page_icon="🏋️", layout="wide")

# ------------------- Utilities -------------------
@st.cache_data
def load_exercises():
    return pd.read_csv("data/exercises.csv")

def calc_bmr(sex, weight_kg, height_cm, age):
    # Mifflin-St Jeor
    s = 5 if sex == "Male" else -161
    return 10*weight_kg + 6.25*height_cm - 5*age + s

def tdee_from_activity(bmr, activity):
    factors = {
        "Sedentary": 1.2, "Lightly Active": 1.375, "Moderately Active": 1.55,
        "Very Active": 1.725, "Athlete": 1.9
    }
    return bmr * factors.get(activity, 1.2)

def target_calories(goal, tdee):
    if goal == "Fat Loss":
        return max(tdee - 400, 1200)
    elif goal == "Muscle Gain":
        return tdee + 300
    else:
        return tdee

def macros(goal, weight_kg, calories):
    protein_g = round(max(1.6, 2.2 if goal=="Muscle Gain" else 2.0 if goal=="Fat Loss" else 1.8) * weight_kg)
    fat_g = round(0.8 * weight_kg)
    remaining_cal = calories - (protein_g*4 + fat_g*9)
    carbs_g = max(0, round(remaining_cal/4))
    return protein_g, carbs_g, fat_g

def split_days(days_per_week, goal):
    if days_per_week <= 3:
        return ["Full Body"]*days_per_week
    elif days_per_week == 4:
        return ["Upper", "Lower", "Upper", "Lower"]
    elif days_per_week == 5:
        return ["Push","Pull","Legs","Upper","Lower"]
    else:
        return ["Push","Pull","Legs","Upper","Lower","Full Body"][:days_per_week]

def pick_exercises(df, day_type, equipment_pref):
    # Simple rules
    groups_map = {
        "Full Body": ["Legs","Chest","Back","Shoulders","Core"],
        "Upper": ["Chest","Back","Shoulders","Biceps","Triceps","Core"],
        "Lower": ["Legs","Hamstrings","Glutes","Calves","Core"],
        "Push": ["Chest","Shoulders","Triceps","Core"],
        "Pull": ["Back","Rear Delts","Biceps","Core"],
        "Legs": ["Legs","Hamstrings","Glutes","Calves","Core"],
    }
    selected = []
    groups = groups_map.get(day_type, ["Full Body"])
    for g in groups:
        # prefer equipment_pref if possible
        subset = df[df["muscle_group"].str.contains(g, case=False)]
        if equipment_pref!="Any":
            pref = subset[subset["equipment"].str.contains(equipment_pref, case=False)]
            if len(pref)>0: subset = pref
        # pick one (or two for big groups)
        if len(subset)>0:
            selected.append(subset.sample(1, random_state=np.random.randint(0, 9999)).iloc[0])
    # add one cardio for fat loss direction
    return pd.DataFrame(selected)

def make_session_plan(df, split, goal):
    days = []
    for i, day_type in enumerate(split, start=1):
        day_df = pick_exercises(df, day_type, st.session_state.get("equipment","Any"))
        # set sets/reps based on goal
        if goal=="Muscle Gain":
            rep_range = "8–12 reps"
            sets = 3
            rest = "60–90s"
        elif goal=="Fat Loss":
            rep_range = "12–15 reps"
            sets = 3
            rest = "45–75s + finish with 10 min cardio"
        else:
            rep_range = "6–10 reps"
            sets = 4
            rest = "90–120s"
        day_df = day_df.copy()
        day_df["sets"] = sets
        day_df["reps"] = rep_range
        day_df["rest"] = rest
        day_df["day"] = f"Day {i} – {day_type}"
        days.append(day_df)
    return pd.concat(days, ignore_index=True)

def meal_plan(goal, calories, protein_g, carbs_g, fat_g):
    # very simple template-based meal plan
    meals = [
        ("Breakfast", "Greek yogurt + oats + berries + honey"),
        ("Snack", "Protein shake + banana"),
        ("Lunch", "Chicken breast + rice + mixed veggies"),
        ("Snack", "Handful of nuts + fruit"),
        ("Dinner", "Eggs/tofu + potatoes/quinoa + salad"),
    ]
    tips = "Drink 2–3L water/day. Adjust portions to hit macros."
    return meals, tips

def init_state():
    for k,v in {
        "name":"Athlete", "sex":"Male", "age":25, "height_cm":175, "weight_kg":70.0,
        "activity":"Moderately Active", "goal":"Muscle Gain", "days_per_week":4, "equipment":"Any"
    }.items():
        st.session_state.setdefault(k, v)

init_state()
ex_df = load_exercises()

# ------------------- Sidebar -------------------
with st.sidebar:
    st.title("FitMind AI")
    st.caption("Your personal AI fitness trainer")
    st.header("Profile")
    st.text_input("Name", key="name")
    st.selectbox("Sex", ["Male","Female"], key="sex")
    colA, colB = st.columns(2)
    with colA:
        st.number_input("Age", 12, 80, key="age")
        st.number_input("Height (cm)", 120, 230, key="height_cm")
    with colB:
        st.number_input("Weight (kg)", 35.0, 200.0, key="weight_kg", step=0.5)
        st.selectbox("Activity", ["Sedentary","Lightly Active","Moderately Active","Very Active","Athlete"], key="activity")

    st.header("Goal & Schedule")
    st.selectbox("Goal", ["Muscle Gain","Fat Loss","Recomposition/Maintenance"], key="goal")
    st.slider("Days per week", 2, 6, key="days_per_week")
    st.selectbox("Equipment", ["Any","Barbell","Dumbbells","Machine","Cable","Bodyweight","Bar"], key="equipment")

# ------------------- Main Tabs -------------------
tab1, tab2, tab3, tab4, tab5 = st.tabs(["Dashboard", "Workout Plan", "Workout Previews", "Nutrition", "Knowledge Hub"])

with tab1:
    st.subheader(f"Welcome, {st.session_state['name']}!")
    bmr = calc_bmr(st.session_state["sex"], st.session_state["weight_kg"], st.session_state["height_cm"], st.session_state["age"])
    tdee = tdee_from_activity(bmr, st.session_state["activity"])
    calories = target_calories(st.session_state["goal"].replace("Recomposition/Maintenance","Maintenance"), tdee)
    P, C, F = macros(
        "Muscle Gain" if st.session_state["goal"]=="Muscle Gain" else "Fat Loss" if st.session_state["goal"]=="Fat Loss" else "Maintenance",
        st.session_state["weight_kg"], calories
    )
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("BMR", f"{int(bmr)} kcal")
    c2.metric("TDEE", f"{int(tdee)} kcal")
    c3.metric("Target Calories", f"{int(calories)} kcal")
    c4.metric("Target Macros (P/C/F)", f"{P}/{C}/{F} g")
    st.success("Tip: Recalculate if you change your profile, activity, or goal.")

with tab2:
    st.subheader("Your Weekly Workout Plan")
    split = split_days(st.session_state["days_per_week"], st.session_state["goal"])
    plan_df = make_session_plan(ex_df, split, st.session_state["goal"])
    for day in plan_df["day"].unique():
        st.markdown(f"### {day}")
        day_df = plan_df[plan_df["day"]==day][["name","muscle_group","sets","reps","rest"]]
        st.dataframe(day_df, use_container_width=True)
    st.download_button("⬇️ Download Plan (CSV)", plan_df.to_csv(index=False), file_name="fitmind_workout_plan.csv", mime="text/csv")
    st.info("Your plan adapts as your profile or goal changes.")

with tab3:
    st.subheader("Workout Previews")
    # filters
    col1, col2, col3 = st.columns(3)
    with col1:
        mg = st.selectbox("Muscle group", ["All"] + sorted(ex_df["muscle_group"].unique().tolist()))
    with col2:
        eq = st.selectbox("Equipment", ["All"] + sorted(ex_df["equipment"].unique().tolist()))
    with col3:
        diff = st.selectbox("Difficulty", ["All"] + sorted(ex_df["difficulty"].unique().tolist()))
    df = ex_df.copy()
    if mg!="All": df = df[df["muscle_group"]==mg]
    if eq!="All": df = df[df["equipment"]==eq]
    if diff!="All": df = df[df["difficulty"]==diff]
    for _, row in df.iterrows():
        with st.expander(f"{row['name']} • {row['muscle_group']} • {row['equipment']}"):
            st.markdown(f"**Difficulty:** {row['difficulty']}  \n**Instructions:** Keep a neutral spine, control tempo, and avoid pain.")
            st.image(row["demo_url"], caption=f"Demo: {row['name']}")

with tab4:
    st.subheader("Nutrition Planner")
    goal = st.session_state["goal"]
    bmr = calc_bmr(st.session_state["sex"], st.session_state["weight_kg"], st.session_state["height_cm"], st.session_state["age"])
    tdee = tdee_from_activity(bmr, st.session_state["activity"])
    calories = target_calories(goal.replace('Recomposition/Maintenance','Maintenance'), tdee)
    P,C,F = macros(
        "Muscle Gain" if goal=="Muscle Gain" else "Fat Loss" if goal=="Fat Loss" else "Maintenance",
        st.session_state["weight_kg"], calories
    )
    st.write(f"**Daily Target:** {int(calories)} kcal • **Protein:** {P} g • **Carbs:** {C} g • **Fat:** {F} g")
    meals, tips = meal_plan(goal, calories, P, C, F)
    for name, idea in meals:
        st.markdown(f"- **{name}:** {idea}")
    st.info(tips)
    st.download_button("⬇️ Download Meal Plan (TXT)",
                       "\n".join([f"{n}: {i}" for n,i in meals])+f"\n\nTargets: {int(calories)} kcal | P{P}/C{C}/F{F}g",
                       file_name="fitmind_meal_plan.txt")

with tab5:
    st.subheader("Fitness Knowledge Hub")
    with open("data/knowledge.md","r",encoding="utf-8") as f:
        st.markdown(f.read())

st.caption("⚠️ Always consult a qualified professional before starting a new fitness program. This app provides educational guidance and is not a substitute for medical advice.")
