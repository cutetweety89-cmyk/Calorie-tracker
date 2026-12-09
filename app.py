import pandas as pd
import streamlit as st
from groq import Groq

# ---------------------------------------------------------------
# Settings
# ---------------------------------------------------------------
st.set_page_config(page_title="Daily Calorie Planner", page_icon="🥗", layout="wide")

GROQ_MODEL = "llama-3.3-70b-versatile"  # free Groq model (change here if Groq retires it)

# Daily activity OUTSIDE of workouts (workouts are tracked separately below)
ACTIVITY_LEVELS = {
    "Sedentary (desk job, little walking)": 1.2,
    "Light (some walking during the day)": 1.375,
    "Moderate (on your feet most of the day)": 1.55,
    "High (physical job)": 1.725,
}

GOALS = {
    "Lose weight (-500 kcal/day)": -500,
    "Maintain weight": 0,
    "Gain weight (+300 kcal/day)": 300,
}

# (carbs %, protein %, fat %) of daily calories
MACRO_PRESETS = {
    "Balanced (50% carbs / 20% protein / 30% fat)": (50, 20, 30),
    "High protein (40% carbs / 30% protein / 30% fat)": (40, 30, 30),
    "Lower carb (30% carbs / 30% protein / 40% fat)": (30, 30, 40),
}

# MET values (energy cost of each activity)
EXERCISES = {
    "Walking": 3.5,
    "Jogging": 7.0,
    "Running": 9.8,
    "Cycling": 7.5,
    "Swimming": 6.0,
    "Yoga": 2.5,
    "Weight training": 5.0,
    "HIIT": 8.0,
    "Dancing": 5.0,
}

# Share of daily calories for each meal
MEAL_SPLIT = {"Breakfast": 0.25, "Lunch": 0.30, "Dinner": 0.30, "Snacks": 0.15}

KCAL_PER_G = {"carbs": 4, "protein": 4, "fat": 9}

# ---------------------------------------------------------------
# Session state (remembers exercise and water during the session)
# ---------------------------------------------------------------
st.session_state.setdefault("exercises", [])
st.session_state.setdefault("water_ml", 0)


# ---------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------
def age_category(age: int) -> str:
    if age < 18:
        return "Teen / Child"
    if age < 65:
        return "Adult"
    return "Senior"


def calc_bmr(gender: str, weight: float, height: float, age: int) -> float:
    """Mifflin-St Jeor equation."""
    base = 10 * weight + 6.25 * height - 5 * age
    return base + 5 if gender == "Male" else base - 161


def generate_ai_plan(prompt: str) -> str:
    client = Groq(api_key=st.secrets["GROQ_API_KEY"])
    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {
                "role": "system",
                "content": "You are a helpful nutrition assistant. Give practical, "
                "healthy meal ideas. Keep the answer clear and well organised.",
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.6,
        max_tokens=1500,
    )
    return response.choices[0].message.content


# ---------------------------------------------------------------
# Sidebar: user profile
# ---------------------------------------------------------------
with st.sidebar:
    st.header("👤 Your profile")
    gender = st.radio("Gender", ["Male", "Female"], horizontal=True)
    age = st.number_input("Age (years)", min_value=10, max_value=100, value=30)
    weight = st.number_input("Weight (kg)", min_value=30.0, max_value=250.0, value=70.0, step=0.5)
    height = st.number_input("Height (cm)", min_value=120.0, max_value=230.0, value=170.0, step=0.5)
    activity_name = st.selectbox("Daily activity (excluding workouts)", list(ACTIVITY_LEVELS))
    goal_name = st.selectbox("Goal", list(GOALS))
    macro_name = st.selectbox("Macronutrient split", list(MACRO_PRESETS))

# ---------------------------------------------------------------
# Calculations
# ---------------------------------------------------------------
category = age_category(age)
bmr = calc_bmr(gender, weight, height, age)
activity_factor = ACTIVITY_LEVELS[activity_name]
tdee = bmr * activity_factor
goal_adjust = GOALS[goal_name]

exercise_kcal = sum(e["Calories burned"] for e in st.session_state.exercises)
exercise_minutes = sum(e["Minutes"] for e in st.session_state.exercises)

raw_target = tdee + goal_adjust + exercise_kcal
min_kcal = 1500 if gender == "Male" else 1200
target = max(raw_target, min_kcal)

carb_pct, protein_pct, fat_pct = MACRO_PRESETS[macro_name]
carbs_g = target * carb_pct / 100 / KCAL_PER_G["carbs"]
protein_g = target * protein_pct / 100 / KCAL_PER_G["protein"]
fat_g = target * fat_pct / 100 / KCAL_PER_G["fat"]

water_base_l = weight * 0.035
water_exercise_l = exercise_minutes / 30 * 0.35
water_goal_l = water_base_l + water_exercise_l

# ---------------------------------------------------------------
# Main page
# ---------------------------------------------------------------
st.title("🥗 Daily Calorie & Nutrition Planner")
st.caption(f"Profile category: **{category}** · {gender}, {age} years, {weight} kg, {height} cm")

if age < 18:
    st.warning("These formulas are designed for adults. For children and teens, please consult a doctor or dietitian.")

tab1, tab2, tab3, tab4 = st.tabs(
    ["🔥 Calories & Macros", "🍽️ Meals", "🏃 Exercise & Drinks", "🤖 AI Meal Plan"]
)

# ---------------- Tab 1: calories and macros ----------------
with tab1:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("BMR", f"{bmr:,.0f} kcal")
    c2.metric("Maintenance (TDEE)", f"{tdee:,.0f} kcal")
    c3.metric("Exercise burned", f"{exercise_kcal:,.0f} kcal")
    c4.metric("Daily target", f"{target:,.0f} kcal")

    if raw_target < min_kcal:
        st.warning(f"Target raised to the safe minimum of {min_kcal} kcal/day.")

    st.subheader("Macronutrients")
    m1, m2, m3 = st.columns(3)
    m1.metric("Carbohydrates", f"{carbs_g:,.0f} g", f"{carb_pct}% of calories")
    m2.metric("Protein", f"{protein_g:,.0f} g", f"{protein_pct}% of calories")
    m3.metric("Fat", f"{fat_g:,.0f} g", f"{fat_pct}% of calories")

    with st.expander("📐 Show the calculation", expanded=True):
        sign = "+ 5" if gender == "Male" else "- 161"
        st.markdown(
            f"""
**1. BMR (Mifflin-St Jeor)**  
`10 × {weight} + 6.25 × {height} − 5 × {age} {sign}` = **{bmr:,.0f} kcal**

**2. Maintenance calories (TDEE)**  
`{bmr:,.0f} × {activity_factor}` = **{tdee:,.0f} kcal**

**3. Goal adjustment and exercise**  
`{tdee:,.0f} {goal_adjust:+d} + {exercise_kcal:,.0f} (exercise)` = **{raw_target:,.0f} kcal**  
Daily target (not below {min_kcal} kcal) = **{target:,.0f} kcal**

**4. Macros** (carbs and protein = 4 kcal/g, fat = 9 kcal/g)  
- Carbs: `{target:,.0f} × {carb_pct}% ÷ 4` = **{carbs_g:,.0f} g**  
- Protein: `{target:,.0f} × {protein_pct}% ÷ 4` = **{protein_g:,.0f} g**  
- Fat: `{target:,.0f} × {fat_pct}% ÷ 9` = **{fat_g:,.0f} g**
"""
        )

# ---------------- Tab 2: meals ----------------
meal_rows = []
for meal, share in MEAL_SPLIT.items():
    kcal = target * share
    meal_rows.append(
        {
            "Meal": meal,
            "Share": f"{share:.0%}",
            "Calories (kcal)": round(kcal),
            "Carbs (g)": round(kcal * carb_pct / 100 / KCAL_PER_G["carbs"]),
            "Protein (g)": round(kcal * protein_pct / 100 / KCAL_PER_G["protein"]),
            "Fat (g)": round(kcal * fat_pct / 100 / KCAL_PER_G["fat"]),
        }
    )
meal_df = pd.DataFrame(meal_rows)

with tab2:
    st.subheader("Your day: 3 main meals + snacks")
    st.dataframe(meal_df, hide_index=True, use_container_width=True)
    st.bar_chart(meal_df.set_index("Meal")["Calories (kcal)"])
    st.caption("Split: Breakfast 25% · Lunch 30% · Dinner 30% · Snacks 15% (e.g. two snacks of 7.5%).")

# ---------------- Tab 3: exercise and drinks ----------------
with tab3:
    left, right = st.columns(2)

    with left:
        st.subheader("🏃 Exercise tracker")
        ex_name = st.selectbox("Activity", list(EXERCISES))
        ex_minutes = st.number_input("Minutes", min_value=5, max_value=300, value=30, step=5)
        met = EXERCISES[ex_name]
        burned = met * weight * ex_minutes / 60
        st.markdown(f"`{met} (MET) × {weight} kg × {ex_minutes / 60:.2f} h` = **{burned:,.0f} kcal**")

        b1, b2 = st.columns(2)
        if b1.button("➕ Add exercise", use_container_width=True):
            st.session_state.exercises.append(
                {"Activity": ex_name, "Minutes": ex_minutes, "Calories burned": round(burned)}
            )
            st.rerun()
        if b2.button("🗑️ Clear all", use_container_width=True):
            st.session_state.exercises = []
            st.rerun()

        if st.session_state.exercises:
            st.dataframe(pd.DataFrame(st.session_state.exercises), hide_index=True, use_container_width=True)
            st.success(f"Total today: {exercise_minutes} min · {exercise_kcal:,.0f} kcal burned")
        else:
            st.info("No exercise added yet.")

    with right:
        st.subheader("💧 Drink tracker")
        st.markdown(
            f"""
**Water goal**  
`{weight} kg × 0.035 L` = {water_base_l:.2f} L  
`{exercise_minutes} min ÷ 30 × 0.35 L` = {water_exercise_l:.2f} L  
**Total = {water_goal_l:.2f} L per day**
"""
        )
        d1, d2, d3 = st.columns(3)
        if d1.button("🥛 +250 ml", use_container_width=True):
            st.session_state.water_ml += 250
            st.rerun()
        if d2.button("🍶 +500 ml", use_container_width=True):
            st.session_state.water_ml += 500
            st.rerun()
        if d3.button("↩️ Reset", use_container_width=True):
            st.session_state.water_ml = 0
            st.rerun()

        drunk_l = st.session_state.water_ml / 1000
        st.progress(min(drunk_l / water_goal_l, 1.0))
        st.metric("Water so far", f"{drunk_l:.2f} L", f"{max(water_goal_l - drunk_l, 0):.2f} L remaining")

# ---------------- Tab 4: AI meal plan ----------------
with tab4:
    st.subheader("🤖 Generate a meal plan with Groq AI")
    diet = st.text_input("Food preferences / allergies (optional)", placeholder="e.g. vegetarian, no nuts")

    if st.button("Generate meal plan", type="primary"):
        prompt = (
            f"Create a one-day meal plan for a {age}-year-old {gender.lower()} "
            f"({weight} kg, {height} cm). Goal: {goal_name}.\n"
            f"Daily target: {target:,.0f} kcal, {carbs_g:,.0f} g carbs, "
            f"{protein_g:,.0f} g protein, {fat_g:,.0f} g fat.\n"
            f"Meal targets:\n{meal_df.to_string(index=False)}\n"
            f"Preferences/allergies: {diet or 'none'}.\n"
            "For Breakfast, Lunch, Dinner and Snacks give specific foods with portions "
            "and approximate calories, carbs, protein and fat. Use simple, affordable foods."
        )
        with st.spinner("Creating your plan..."):
            try:
                st.markdown(generate_ai_plan(prompt))
            except KeyError:
                st.error("GROQ_API_KEY is missing. Add it in Streamlit Secrets (see the guide).")
            except Exception as e:
                st.error(f"Could not generate the plan: {e}")

st.divider()
st.caption(
    "⚠️ For general information only. This is not medical advice. "
    "Consult a doctor or registered dietitian before changing your diet."
)
