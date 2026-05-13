"""
calculator.py — Βελτιωμένος υπολογιστής BMR/TDEE/Macros.
- 3 formulas: Mifflin-St Jeor, Harris-Benedict, Katch-McArdle
- Macros σε g + g/kg + % ταυτόχρονα
- Water target
- Preset goals (Keto, Mediterranean, High-protein, Balanced)
- "📉 Adjust based on last week" για follow-up επισκέψεις
"""

import streamlit as st


# ═══════════════════════════════════════════════════════════
# BMR FORMULAS
# ═══════════════════════════════════════════════════════════

def bmr_mifflin(weight: float, height: float, age: int, gender: str) -> float:
    """Mifflin-St Jeor — most accurate for general population."""
    base = 10 * weight + 6.25 * height - 5 * age
    return base + (5 if gender == "Άνδρας" else -161)


def bmr_harris_benedict(weight: float, height: float, age: int, gender: str) -> float:
    """Harris-Benedict (revised 1984) — older standard."""
    if gender == "Άνδρας":
        return 88.362 + (13.397 * weight) + (4.799 * height) - (5.677 * age)
    else:
        return 447.593 + (9.247 * weight) + (3.098 * height) - (4.330 * age)


def bmr_katch_mcardle(weight: float, body_fat_pct: float) -> float:
    """Katch-McArdle — most accurate for athletes (requires BF%)."""
    lean_mass = weight * (1 - body_fat_pct / 100)
    return 370 + (21.6 * lean_mass)


def calculate_bmr(formula: str, weight: float, height: float, age: int,
                  gender: str, body_fat_pct: float = None) -> float:
    if formula == "Mifflin-St Jeor":
        return bmr_mifflin(weight, height, age, gender)
    elif formula == "Harris-Benedict":
        return bmr_harris_benedict(weight, height, age, gender)
    elif formula == "Katch-McArdle":
        if body_fat_pct is None or body_fat_pct <= 0:
            return bmr_mifflin(weight, height, age, gender)  # fallback
        return bmr_katch_mcardle(weight, body_fat_pct)
    return bmr_mifflin(weight, height, age, gender)


# ═══════════════════════════════════════════════════════════
# WATER TARGET
# ═══════════════════════════════════════════════════════════

def calculate_water_target(weight: float, activity_multiplier: float) -> float:
    """Water in liters: 35ml/kg base + 500ml per 0.2 above sedentary multiplier."""
    base_ml = weight * 35
    activity_bonus = max(0, (activity_multiplier - 1.2) * 2500)
    return round((base_ml + activity_bonus) / 1000, 1)


# ═══════════════════════════════════════════════════════════
# MACRO PRESETS
# ═══════════════════════════════════════════════════════════

MACRO_PRESETS = {
    "Ισορροπημένη": {
        "protein_g_kg": 1.6, "fat_pct": 30,
        "desc": "Γενικός πληθυσμός, 30% λίπος, μέτρια πρωτεΐνη"
    },
    "Υψηλή Πρωτεΐνη": {
        "protein_g_kg": 2.2, "fat_pct": 25,
        "desc": "Bodybuilders, αθλητές δύναμης, απώλεια λίπους"
    },
    "Μεσογειακή": {
        "protein_g_kg": 1.4, "fat_pct": 35,
        "desc": "Υγιή λιπαρά (ελαιόλαδο), μέτρια πρωτεΐνη"
    },
    "Low-Carb": {
        "protein_g_kg": 1.8, "fat_pct": 50,
        "desc": "<25% υδατάνθρακες, ινσουλινοαντίσταση"
    },
    "Keto": {
        "protein_g_kg": 1.6, "fat_pct": 70,
        "desc": "<10% υδατάνθρακες, κετογενετική"
    },
    "Endurance": {
        "protein_g_kg": 1.4, "fat_pct": 25,
        "desc": "Μαραθώνιος, δρομείς, υψηλοί υδατάνθρακες"
    },
}


# ═══════════════════════════════════════════════════════════
# GOAL ADJUSTMENT (για follow-up επισκέψεις)
# ═══════════════════════════════════════════════════════════

def render_goal_adjuster(current_target: float, current_weight: float,
                         goal_type: str = "Συντήρηση",
                         adherence_score: float = None) -> float:
    with st.expander("📉 Προσαρμογή Στόχου (Follow-up επίσκεψη)", expanded=False):
        st.caption(
            f"Τρέχων στόχος: **{int(current_target)} kcal** · "
            f"Τύπος στόχου: **{goal_type}**"
        )
        if adherence_score is not None and adherence_score < 70:
            st.warning(
                f"⚠️ **Adherence Score: {adherence_score:.0f}%** — Πριν αλλάξεις τις θερμίδες, "
                "δούλεψε τη συμμόρφωση."
            )
            if not st.checkbox("Παρ' όλα αυτά, θέλω να κάνω προσαρμογή", key="adj_override_adherence"):
                return current_target
        ac1, ac2 = st.columns(2)
        with ac1:
            prev_weight = st.number_input("Βάρος προηγούμενης μέτρησης (kg):",
                30.0, 250.0, current_weight, 0.1, key="adj_prev_weight")
        with ac2:
            weeks_elapsed = st.number_input("Εβδομάδες που πέρασαν:",
                1, 52, 1, 1, key="adj_weeks")
        weight_change   = current_weight - prev_weight
        change_per_week = weight_change / weeks_elapsed if weeks_elapsed > 0 else 0
        st.markdown("**🔍 Πριν προτείνουμε αλλαγή, έλεγξε:**")
        col_a, col_b = st.columns(2)
        with col_a:
            menstrual = st.checkbox("Περίοδος / προεμμηνορρυσιακή φάση", key="adj_factor_menstrual")
            stress    = st.checkbox("Έντονο stress / κακός ύπνος", key="adj_factor_stress")
            sodium    = st.checkbox("Υψηλό νάτριο / fast food πρόσφατα", key="adj_factor_sodium")
        with col_b:
            illness   = st.checkbox("Ασθένεια / φαρμακευτική αγωγή", key="adj_factor_illness")
            travel    = st.checkbox("Ταξίδι / αλλαγή ρουτίνας", key="adj_factor_travel")
            workout   = st.checkbox("Αλλαγή έντασης προπόνησης", key="adj_factor_workout")
        confounders = sum([menstrual, stress, sodium, illness, travel, workout])
        if goal_type == "Συντήρηση":
            expected_min, expected_max = -0.2, 0.2
        elif goal_type == "Απώλεια Βάρους":
            expected_min, expected_max = -1.0, -0.25
        elif goal_type == "Αύξηση Βάρους":
            expected_min, expected_max =  0.25, 0.75
        else:
            expected_min, expected_max = -0.3, 0.3
        st.markdown("---")
        if expected_min <= change_per_week <= expected_max:
            st.success(
                f"✅ Στόχος επιτυγχάνεται. Αλλαγή: {change_per_week:+.2f} kg/εβδ. "
                f"(αναμενόμενη: {expected_min:+.2f} έως {expected_max:+.2f}). "
                "Δεν χρειάζεται αλλαγή θερμίδων."
            )
            return current_target
        if change_per_week < expected_min:
            deviation_kg = change_per_week - expected_min
            direction = "πιο αργά απ' το αναμενόμενο"
        else:
            deviation_kg = change_per_week - expected_max
            direction = "πιο γρήγορα απ' το αναμενόμενο"
        if weeks_elapsed < 2:
            st.info(
                f"ℹ️ Πέρασε μόνο **{weeks_elapsed} εβδομάδα**. Σύσταση: περίμενε άλλη μία "
                "εβδομάδα — οι βραχυπρόθεσμες διακυμάνσεις συχνά οφείλονται σε υγρά, "
                "όχι ενεργειακό ισοζύγιο."
            )
            if not st.checkbox("Παρ' όλα αυτά, θέλω αλλαγή", key="adj_override_weeks"):
                return current_target
        if confounders >= 2:
            st.info(
                f"ℹ️ **{confounders} confounding factors** επιλέχθηκαν. "
                "Αυτά μπορεί να εξηγούν την απόκλιση χωρίς αλλαγή θερμίδων. "
                "Σύσταση: επανεκτίμηση σε 1-2 εβδομάδες."
            )
            if not st.checkbox("Παρ' όλα αυτά, θέλω αλλαγή", key="adj_override_confounders"):
                return current_target
        raw_adjustment = -deviation_kg * 7700 / 7
        max_change = 200 if confounders == 0 else 150 if confounders == 1 else 100
        kcal_adjustment = max(-max_change, min(max_change, raw_adjustment))
        if goal_type == "Αύξηση Βάρους" and kcal_adjustment < 0:
            kcal_adjustment = max(50, kcal_adjustment + 100)
            st.warning("⚠️ Στόχος είναι **αύξηση**. Δεν προτείνουμε μείωση θερμίδων.")
        elif goal_type == "Απώλεια Βάρους" and kcal_adjustment > 0:
            kcal_adjustment = min(-50, kcal_adjustment - 100)
            st.warning("⚠️ Στόχος είναι **απώλεια**. Δεν προτείνουμε αύξηση θερμίδων.")
        new_target = int(current_target + kcal_adjustment)
        st.warning(
            f"📊 Αλλαγή βάρους: **{change_per_week:+.2f} kg/εβδ.** ({direction}). "
            f"Αναμενόμενη για '{goal_type}': {expected_min:+.2f} έως {expected_max:+.2f}."
        )
        st.markdown(
            f"<div style='background:#f4f6f9;padding:14px;border-radius:8px;"
            f"border-left:4px solid #1b263b;'>"
            f"<b>Προτεινόμενη αλλαγή:</b> {kcal_adjustment:+.0f} kcal/ημέρα<br>"
            f"<b>Νέος στόχος:</b> <span style='font-size:18px;color:#1b263b;'>"
            f"{new_target} kcal</span><br>"
            f"<small style='color:#666;'>Conservative adjustment "
            f"(max ±{max_change} kcal)</small></div>",
            unsafe_allow_html=True
        )
        if st.button(f"✅ Εφαρμογή Νέου Στόχου ({new_target} kcal)", type="primary",
                     use_container_width=True, key="adj_apply_smart"):
            st.session_state["c_target_cals"] = new_target
            st.success(f"Νέος στόχος: {new_target} kcal")
            return new_target
        return current_target


# ═══════════════════════════════════════════════════════════
# FULL UI
# ═══════════════════════════════════════════════════════════

def render_macro_breakdown(target_cals: float, weight: float,
                           protein_g_kg: float, fat_pct: float,
                           activity_mult: float = 1.5):
    """
    Εμφανίζει macros σε g + g/kg + % + water target.
    Returns: dict {protein_g, carbs_g, fat_g, water_l}
    """
    protein_g  = round(weight * protein_g_kg)
    fat_g      = round((target_cals * fat_pct / 100) / 9)
    protein_kcal = protein_g * 4
    fat_kcal     = fat_g * 9
    carbs_kcal   = max(0, target_cals - protein_kcal - fat_kcal)
    carbs_g      = round(carbs_kcal / 4)

    protein_pct = round(protein_kcal / target_cals * 100) if target_cals > 0 else 0
    carbs_pct   = round(carbs_kcal   / target_cals * 100) if target_cals > 0 else 0

    carbs_g_kg = round(carbs_g / weight, 2) if weight > 0 else 0
    fat_g_kg   = round(fat_g / weight, 2)   if weight > 0 else 0

    water_l = calculate_water_target(weight, activity_mult)

    # Render
    mc1, mc2, mc3, mc4 = st.columns(4)

    macros_data = [
        (mc1, "🥩 Πρωτεΐνη", protein_g, protein_g_kg,         protein_pct, "#dc2626"),
        (mc2, "🌾 Υδατάνθρ.", carbs_g,  carbs_g_kg,           carbs_pct,   "#d97706"),
        (mc3, "🥑 Λιπαρά",   fat_g,    fat_g_kg,             fat_pct,     "#1a7f5a"),
    ]

    for col, label, g, g_kg, pct, color in macros_data:
        with col:
            st.markdown(
                f"<div style='background:#fff;border:1px solid #e2e6ed;border-left:3px solid {color};"
                f"border-radius:8px;padding:10px 12px;'>"
                f"<div style='font-size:11px;color:#64748b;font-weight:600;'>{label}</div>"
                f"<div style='font-size:22px;font-weight:800;color:{color};line-height:1.2;'>{g}<span style='font-size:13px;color:#64748b;font-weight:500;'> g</span></div>"
                f"<div style='font-size:10.5px;color:#94a3b8;margin-top:2px;'>"
                f"{g_kg} g/kg · {pct}%"
                f"</div></div>",
                unsafe_allow_html=True
            )

    with mc4:
        st.markdown(
            f"<div style='background:#fff;border:1px solid #e2e6ed;border-left:3px solid #0ea5e9;"
            f"border-radius:8px;padding:10px 12px;'>"
            f"<div style='font-size:11px;color:#64748b;font-weight:600;'>💧 Νερό</div>"
            f"<div style='font-size:22px;font-weight:800;color:#0ea5e9;line-height:1.2;'>{water_l}<span style='font-size:13px;color:#64748b;font-weight:500;'> L</span></div>"
            f"<div style='font-size:10.5px;color:#94a3b8;margin-top:2px;'>{int(water_l*1000/250)} ποτήρια/ημέρα</div></div>",
            unsafe_allow_html=True
        )

    return {
        "protein_g":   protein_g,
        "carbs_g":     carbs_g,
        "fat_g":       fat_g,
        "water_l":     water_l,
        "protein_pct": protein_pct,
        "carbs_pct":   carbs_pct,
    }


def render_preset_selector(weight: float):
    st.markdown("**⚡ Quick Macro Presets**")
    preset_options = ["— Επιλογή preset —"] + [
        f"{name}  ·  P{preset['protein_g_kg']}g/kg · F{preset['fat_pct']}%  —  {preset['desc']}"
        for name, preset in MACRO_PRESETS.items()
    ]
    selected = st.selectbox(
        "Αναζήτηση preset:",
        preset_options,
        key="preset_dropdown",
        label_visibility="collapsed",
        help="Πληκτρολόγησε για αναζήτηση (π.χ. 'keto', 'αθλη')"
    )
    if selected != "— Επιλογή preset —":
        preset_name = selected.split("  ·")[0]
        preset = MACRO_PRESETS[preset_name]
        if (st.session_state.get("c_protein_g")   != preset["protein_g_kg"] or
            st.session_state.get("c_fat_percent") != preset["fat_pct"]):
            st.session_state["c_protein_g"]   = preset["protein_g_kg"]
            st.session_state["c_fat_percent"] = preset["fat_pct"]
            st.success(f"✓ Εφαρμόστηκε: {preset_name}")
            st.rerun()


# ═══════════════════════════════════════════════════════════
# FORMULA SELECTOR (BMR)
# ═══════════════════════════════════════════════════════════

def render_formula_selector(weight: float, height: float, age: int, gender: str) -> dict:
    """
    UI for choosing a BMR formula. Returns dict with at least {"bmr": float, "formula": str}.
    Defaults to Mifflin-St Jeor. Optional Body-Fat % for Katch-McArdle.
    """
    formula_options = ["Mifflin-St Jeor", "Harris-Benedict", "Katch-McArdle"]
    default_idx = formula_options.index(
        st.session_state.get("bmr_formula", "Mifflin-St Jeor")
    ) if st.session_state.get("bmr_formula", "Mifflin-St Jeor") in formula_options else 0

    formula = st.selectbox(
        "Τύπος BMR:",
        formula_options,
        index=default_idx,
        key="bmr_formula",
        help="Mifflin-St Jeor → γενικός πληθυσμός · Katch-McArdle → αθλητές (με BF%)"
    )

    body_fat_pct = None
    if formula == "Katch-McArdle":
        body_fat_pct = st.number_input(
            "Body Fat %:", 3.0, 60.0,
            float(st.session_state.get("c_body_fat_pct", 20.0)),
            0.5, key="c_body_fat_pct"
        )

    bmr = calculate_bmr(formula, weight, height, age, gender, body_fat_pct)
    return {"bmr": float(bmr), "formula": formula, "body_fat_pct": body_fat_pct}


# ═══════════════════════════════════════════════════════════
# EDITABLE MACROS (override target macros directly)
# ═══════════════════════════════════════════════════════════

def render_editable_macros(target_cals: float, weight: float) -> dict:
    """
    Lets the user override target macros directly (in g).
    By default falls back to session state c_protein_g / c_fat_percent based calculation.
    Returns dict {"protein_g", "carbs_g", "fat_g"}.
    """
    protein_g_kg = st.session_state.get("c_protein_g", 1.8)
    fat_pct      = st.session_state.get("c_fat_percent", 30)

    default_protein = int(round(weight * protein_g_kg))
    default_fat     = int(round((target_cals * fat_pct / 100) / 9))
    protein_kcal    = default_protein * 4
    fat_kcal        = default_fat * 9
    default_carbs   = max(0, int(round((target_cals - protein_kcal - fat_kcal) / 4)))

    cm1, cm2, cm3 = st.columns(3)
    with cm1:
        protein_g = st.number_input(
            "🥩 Πρωτεΐνη (g)", 0, 600, default_protein, 1,
            key="c_target_protein_g"
        )
    with cm2:
        carbs_g = st.number_input(
            "🌾 Υδατάνθρακες (g)", 0, 1000, default_carbs, 1,
            key="c_target_carbs_g"
        )
    with cm3:
        fat_g = st.number_input(
            "🥑 Λιπαρά (g)", 0, 400, default_fat, 1,
            key="c_target_fat_g"
        )

    total_kcal = protein_g * 4 + carbs_g * 4 + fat_g * 9
    if target_cals > 0:
        dev_pct = (total_kcal - target_cals) / target_cals * 100
        if abs(dev_pct) <= 3:
            st.caption(f"✅ Macros ≈ {int(total_kcal)} kcal ({dev_pct:+.1f}%)")
        else:
            st.caption(f"⚠️ Macros = {int(total_kcal)} kcal — απόκλιση {dev_pct:+.1f}% από στόχο")

    return {"protein_g": protein_g, "carbs_g": carbs_g, "fat_g": fat_g}
