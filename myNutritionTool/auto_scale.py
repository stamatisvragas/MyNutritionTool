"""
auto_scale.py — Pure-code scaling για εβδομαδιαία πλάνα.
Replaces AI Auto-Scale: instant, €0, mathematically exact.
"""

import streamlit as st
import pandas as pd
import uuid
import time

DAYS = ["Δευτέρα","Τρίτη","Τετάρτη","Πέμπτη","Παρασκευή","Σάββατο","Κυριακή"]
COLS = ["ID","Γεύμα","Τρόφιμο","Ποσότητα_γρ","Θερμίδες","Πρωτεΐνη","Υδατάνθρακες","Λιπαρά"]

# ═══════════════════════════════════════════════════════════
# CORE SCALING LOGIC
# ═══════════════════════════════════════════════════════════

def scale_day_proportional(day_df: pd.DataFrame, target_kcal: float) -> tuple[pd.DataFrame, dict]:
    """
    Proportional scaling: όλες οι ποσότητες × (target / current).
    Returns: (scaled_df, info_dict με before/after stats)
    """
    if day_df.empty:
        return day_df, {"status": "empty", "ratio": 1.0}

    current_kcal = pd.to_numeric(day_df["Θερμίδες"], errors="coerce").sum()
    if current_kcal <= 0:
        return day_df, {"status": "zero_kcal", "ratio": 1.0}

    ratio = target_kcal / current_kcal
    scaled = day_df.copy()

    # Scale all numeric nutrition columns + quantity
    for col in ["Ποσότητα_γρ", "Θερμίδες", "Πρωτεΐνη", "Υδατάνθρακες", "Λιπαρά"]:
        if col in scaled.columns:
            scaled[col] = pd.to_numeric(scaled[col], errors="coerce").fillna(0) * ratio
            # Round qty to int, macros to 1 decimal
            if col == "Ποσότητα_γρ":
                scaled[col] = scaled[col].round().astype(int)
            else:
                scaled[col] = scaled[col].round(1)

    # Refresh IDs
    scaled["ID"] = [str(uuid.uuid4()) for _ in range(len(scaled))]

    new_kcal = scaled["Θερμίδες"].sum()
    info = {
        "status": "ok",
        "ratio":     round(ratio, 3),
        "before_kcal": round(current_kcal, 1),
        "after_kcal":  round(new_kcal, 1),
        "deviation_pct": round((new_kcal - target_kcal) / target_kcal * 100, 2)
    }
    return scaled, info


def scale_day_smart(day_df: pd.DataFrame, target_kcal: float,
                    target_protein: float, target_carbs: float, target_fat: float) -> tuple[pd.DataFrame, dict]:
    """
    Smart scaling: scale per-food by category emphasis.
    - Protein foods scaled to hit protein target
    - Carb foods scaled to hit carb target
    - Fat foods scaled to hit fat target
    Falls back to proportional if categorization fails.
    """
    if day_df.empty:
        return day_df, {"status": "empty"}

    scaled = day_df.copy()
    scaled["Ποσότητα_γρ"]  = pd.to_numeric(scaled["Ποσότητα_γρ"],  errors="coerce").fillna(0)
    scaled["Θερμίδες"]     = pd.to_numeric(scaled["Θερμίδες"],     errors="coerce").fillna(0)
    scaled["Πρωτεΐνη"]     = pd.to_numeric(scaled["Πρωτεΐνη"],     errors="coerce").fillna(0)
    scaled["Υδατάνθρακες"] = pd.to_numeric(scaled["Υδατάνθρακες"], errors="coerce").fillna(0)
    scaled["Λιπαρά"]       = pd.to_numeric(scaled["Λιπαρά"],       errors="coerce").fillna(0)

    # Categorize each row by dominant macro (which contributes most kcal)
    # protein: 4kcal/g, carbs: 4kcal/g, fat: 9kcal/g
    def categorize(row):
        p_kcal = row["Πρωτεΐνη"]     * 4
        c_kcal = row["Υδατάνθρακες"] * 4
        f_kcal = row["Λιπαρά"]       * 9
        total  = p_kcal + c_kcal + f_kcal
        if total == 0:
            return "other"
        p_pct = p_kcal / total
        c_pct = c_kcal / total
        f_pct = f_kcal / total
        if p_pct >= 0.40: return "protein"
        if f_pct >= 0.50: return "fat"
        if c_pct >= 0.50: return "carb"
        return "mixed"

    scaled["_cat"] = scaled.apply(categorize, axis=1)

    # Calculate current macros per category
    cat_macros = {}
    for cat in ["protein", "carb", "fat", "mixed", "other"]:
        sub = scaled[scaled["_cat"] == cat]
        cat_macros[cat] = {
            "protein": sub["Πρωτεΐνη"].sum(),
            "carbs":   sub["Υδατάνθρακες"].sum(),
            "fat":     sub["Λιπαρά"].sum(),
            "kcal":    sub["Θερμίδες"].sum()
        }

    # Compute scale factors per category
    # protein category: scale to hit protein target
    # carb category:    scale to hit carb target
    # fat category:     scale to hit fat target
    # mixed/other:      proportional with overall kcal ratio
    current_kcal = scaled["Θερμίδες"].sum()
    if current_kcal <= 0:
        return day_df, {"status": "zero_kcal"}
    overall_ratio = target_kcal / current_kcal

    scale_factors = {"mixed": overall_ratio, "other": overall_ratio}

    # Protein category: aim to hit target_protein, but max 3x change
    p_in_protein_cat = cat_macros["protein"]["protein"]
    p_other = cat_macros["carb"]["protein"] + cat_macros["fat"]["protein"] + cat_macros["mixed"]["protein"] + cat_macros["other"]["protein"]
    p_other_after = p_other * overall_ratio
    p_needed = max(0, target_protein - p_other_after)
    scale_factors["protein"] = min(3.0, max(0.3, p_needed / p_in_protein_cat)) if p_in_protein_cat > 0 else overall_ratio

    # Carb category
    c_in_carb_cat = cat_macros["carb"]["carbs"]
    c_other = cat_macros["protein"]["carbs"] + cat_macros["fat"]["carbs"] + cat_macros["mixed"]["carbs"] + cat_macros["other"]["carbs"]
    c_other_after = c_other * overall_ratio
    c_needed = max(0, target_carbs - c_other_after)
    scale_factors["carb"] = min(3.0, max(0.3, c_needed / c_in_carb_cat)) if c_in_carb_cat > 0 else overall_ratio

    # Fat category
    f_in_fat_cat = cat_macros["fat"]["fat"]
    f_other = cat_macros["protein"]["fat"] + cat_macros["carb"]["fat"] + cat_macros["mixed"]["fat"] + cat_macros["other"]["fat"]
    f_other_after = f_other * overall_ratio
    f_needed = max(0, target_fat - f_other_after)
    scale_factors["fat"] = min(3.0, max(0.3, f_needed / f_in_fat_cat)) if f_in_fat_cat > 0 else overall_ratio

    # Apply scaling per row
    for idx, row in scaled.iterrows():
        sf = scale_factors.get(row["_cat"], overall_ratio)
        for col in ["Ποσότητα_γρ", "Θερμίδες", "Πρωτεΐνη", "Υδατάνθρακες", "Λιπαρά"]:
            scaled.at[idx, col] = scaled.at[idx, col] * sf

    # Round
    scaled["Ποσότητα_γρ"] = scaled["Ποσότητα_γρ"].round().astype(int)
    for col in ["Θερμίδες", "Πρωτεΐνη", "Υδατάνθρακες", "Λιπαρά"]:
        scaled[col] = scaled[col].round(1)

    scaled = scaled.drop(columns=["_cat"])
    scaled["ID"] = [str(uuid.uuid4()) for _ in range(len(scaled))]

    info = {
        "status": "ok",
        "before_kcal": round(current_kcal, 1),
        "after_kcal":  round(scaled["Θερμίδες"].sum(), 1),
        "after_protein": round(scaled["Πρωτεΐνη"].sum(), 1),
        "after_carbs":   round(scaled["Υδατάνθρακες"].sum(), 1),
        "after_fat":     round(scaled["Λιπαρά"].sum(), 1),
        "factors": {k: round(v, 2) for k, v in scale_factors.items()}
    }
    return scaled, info


# ═══════════════════════════════════════════════════════════
# UI RENDERER
# ═══════════════════════════════════════════════════════════

def render_auto_scale_ui(target_cals: float, target_protein: int, target_carbs: int, target_fat: int):
    """
    Drop-in replacement για το παλιό AI Auto-Scale block.
    Δείχνει 2 modes: Quick (proportional) και Smart (per-macro).
    """
    st.markdown("#### ⚖️ Auto-Scale Πλάνου")
    st.caption(f"Στόχος: **{int(target_cals)} kcal** | P: {target_protein}g | C: {target_carbs}g | F: {target_fat}g")

    mode_col1, mode_col2 = st.columns(2)
    
    with mode_col1:
        if st.button("⚡ Quick Scale", use_container_width=True,
                     help="Αναλογική κλιμάκωση όλων των ποσοτήτων. Instant, €0."):
            _execute_scale(target_cals, target_protein, target_carbs, target_fat, mode="quick")

    with mode_col2:
        if st.button("🎯 Smart Scale", type="primary", use_container_width=True,
                     help="Έξυπνη κλιμάκωση ανά κατηγορία τροφίμου για να πετύχει macros. Instant, €0."):
            _execute_scale(target_cals, target_protein, target_carbs, target_fat, mode="smart")


def _execute_scale(target_kcal, target_p, target_c, target_f, mode):
    """Internal: run scaling on all 7 days and show results."""
    if "weekly_plan" not in st.session_state:
        st.error("Δεν υπάρχει πλάνο για κλιμάκωση.")
        return

    pb = st.progress(0, text="Κλιμάκωση...")
    results = []
    t0 = time.time()

    for i, day in enumerate(DAYS):
        df_day = st.session_state["weekly_plan"].get(day, pd.DataFrame())
        if df_day.empty:
            results.append({"day": day, "status": "empty"})
            pb.progress((i + 1) / 7, text=f"{day}: άδειο")
            continue

        if mode == "smart":
            scaled, info = scale_day_smart(df_day, target_kcal, target_p, target_c, target_f)
        else:
            scaled, info = scale_day_proportional(df_day, target_kcal)

        # Ensure all columns exist
        for c in COLS:
            if c not in scaled.columns:
                scaled[c] = "-"
        st.session_state["weekly_plan"][day] = scaled[COLS]

        results.append({"day": day, **info})
        pb.progress((i + 1) / 7, text=f"{day}: ✓")

    elapsed = round(time.time() - t0, 2)
    pb.empty()

    # Show summary
    valid = [r for r in results if r.get("status") == "ok"]
    if valid:
        avg_after = sum(r["after_kcal"] for r in valid) / len(valid)
        avg_dev   = abs(avg_after - target_kcal) / target_kcal * 100
        st.success(
            f"✅ Ολοκληρώθηκε σε **{elapsed}s** ({mode} scale, 0 tokens). "
            f"Μέση kcal/ημέρα: **{avg_after:.0f}** "
            f"(απόκλιση: {avg_dev:.1f}%)"
        )
    else:
        st.warning("Δεν έγινε κλιμάκωση — όλες οι ημέρες ήταν κενές.")

    time.sleep(1)
    st.rerun()
