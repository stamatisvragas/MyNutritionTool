"""
manual_edit_tools.py — Βελτιώσεις χειροκίνητης επεξεργασίας πλάνου.
- Copy meal to other day
- Swap food with similar (pure code, no AI)
- Bulk delete via multi-select
- Quick duplicate day
"""

import streamlit as st
import pandas as pd
import uuid

DAYS = ["Δευτέρα","Τρίτη","Τετάρτη","Πέμπτη","Παρασκευή","Σάββατο","Κυριακή"]
COLS = ["ID","Γεύμα","Τρόφιμο","Ποσότητα_γρ","Θερμίδες","Πρωτεΐνη","Υδατάνθρακες","Λιπαρά"]


# ═══════════════════════════════════════════════════════════
# COPY MEAL TO ANOTHER DAY
# ═══════════════════════════════════════════════════════════

def render_copy_meal_ui(focus_day: str, focus_meal: str):
    """
    Drop-in UI για αντιγραφή του τρέχοντος γεύματος σε άλλη ημέρα.
    """
    if "weekly_plan" not in st.session_state:
        return

    src_df = st.session_state["weekly_plan"][focus_day]
    meal_rows = src_df[src_df["Γεύμα"] == focus_meal] if not src_df.empty else pd.DataFrame()

    if meal_rows.empty:
        return

    cc1, cc2, cc3 = st.columns([2, 2, 1])
    with cc1:
        target_days = st.multiselect(
            f"Αντιγραφή '{focus_meal}' σε ημέρες:",
            [d for d in DAYS if d != focus_day],
            key=f"copy_target_{focus_day}_{focus_meal}",
            label_visibility="collapsed"
        )
    with cc2:
        replace_existing = st.checkbox(
            "Αντικατάσταση υπάρχοντος γεύματος",
            value=True,
            key=f"copy_replace_{focus_day}_{focus_meal}"
        )
    with cc3:
        if st.button("📋 Copy", use_container_width=True, key=f"copy_btn_{focus_day}_{focus_meal}"):
            if not target_days:
                st.warning("Επίλεξε τουλάχιστον μία ημέρα.")
            else:
                for tgt_day in target_days:
                    tgt_df = st.session_state["weekly_plan"][tgt_day]
                    # Remove existing meal αν replace_existing
                    if replace_existing and not tgt_df.empty:
                        tgt_df = tgt_df[tgt_df["Γεύμα"] != focus_meal]

                    # Add copies με νέα IDs
                    new_rows = meal_rows.copy()
                    new_rows["ID"] = [str(uuid.uuid4()) for _ in range(len(new_rows))]

                    if tgt_df.empty:
                        st.session_state["weekly_plan"][tgt_day] = new_rows[COLS]
                    else:
                        st.session_state["weekly_plan"][tgt_day] = pd.concat(
                            [tgt_df, new_rows[COLS]], ignore_index=True
                        )

                st.success(f"✅ Αντιγράφηκε σε: {', '.join(target_days)}")
                st.rerun()


# ═══════════════════════════════════════════════════════════
# SWAP FOOD WITH SIMILAR (Pure code)
# ═══════════════════════════════════════════════════════════

def find_similar_foods(food_db: pd.DataFrame, current_food: str,
                       tolerance_pct: float = 25, max_results: int = 5) -> list[dict]:
    """
    Returns top similar foods based on:
    - Same κατηγορία
    - kcal/100g within ±tolerance_pct
    - Sorted by combined macro similarity
    """
    if "Τρόφιμο" not in food_db.columns or current_food not in food_db["Τρόφιμο"].values:
        return []

    current_row = food_db[food_db["Τρόφιμο"] == current_food].iloc[0]
    cur_kcal    = float(current_row.get("Θερμίδες", 0) or 0)
    cur_prot    = float(current_row.get("Πρωτεΐνη", 0) or 0)
    cur_carbs   = float(current_row.get("Υδατάνθρακες", 0) or 0)
    cur_fat     = float(current_row.get("Λιπαρά", 0) or 0)
    cur_cat     = current_row.get("Κατηγορία", "Άλλο")

    # Filter by category & exclude current food
    candidates = food_db[
        (food_db["Κατηγορία"] == cur_cat) &
        (food_db["Τρόφιμο"]   != current_food)
    ].copy()

    if candidates.empty:
        return []

    # Compute similarity score (lower distance = more similar)
    def macro_distance(row):
        try:
            k = float(row.get("Θερμίδες", 0) or 0)
            p = float(row.get("Πρωτεΐνη", 0) or 0)
            c = float(row.get("Υδατάνθρακες", 0) or 0)
            f = float(row.get("Λιπαρά", 0) or 0)
            # Normalized distance
            return (
                abs(k - cur_kcal)  / max(cur_kcal, 1)  * 2 +  # kcal weighted x2
                abs(p - cur_prot)  / max(cur_prot, 1) +
                abs(c - cur_carbs) / max(cur_carbs, 1) +
                abs(f - cur_fat)   / max(cur_fat, 1)
            )
        except Exception:
            return 999

    candidates["_dist"] = candidates.apply(macro_distance, axis=1)

    # Filter by kcal tolerance
    if cur_kcal > 0:
        kcal_min = cur_kcal * (1 - tolerance_pct / 100)
        kcal_max = cur_kcal * (1 + tolerance_pct / 100)
        candidates = candidates[
            (candidates["Θερμίδες"] >= kcal_min) &
            (candidates["Θερμίδες"] <= kcal_max)
        ]

    candidates = candidates.sort_values("_dist").head(max_results)

    return [{
        "name":  r["Τρόφιμο"],
        "kcal":  float(r.get("Θερμίδες", 0) or 0),
        "protein": float(r.get("Πρωτεΐνη", 0) or 0),
        "carbs":   float(r.get("Υδατάνθρακες", 0) or 0),
        "fat":     float(r.get("Λιπαρά", 0) or 0),
        "score":   round(1 / (1 + r["_dist"]) * 100, 1),
    } for _, r in candidates.iterrows()]


def render_swap_suggestion(food_db: pd.DataFrame, focus_day: str, row_id: str, current_food: str):
    """Inline UI button + dropdown για food swap."""
    suggestions = find_similar_foods(food_db, current_food, max_results=5)
    if not suggestions:
        st.caption("Δεν βρέθηκαν παρόμοια.")
        return

    options = ["-- Επιλογή swap --"] + [
        f"{s['name']}  ({int(s['kcal'])}kcal · P{int(s['protein'])} C{int(s['carbs'])} F{int(s['fat'])})"
        for s in suggestions
    ]

    selected = st.selectbox(
        f"🔄 Παρόμοια του '{current_food}':",
        options,
        key=f"swap_{row_id}",
        label_visibility="collapsed"
    )

    if selected != "-- Επιλογή swap --":
        new_food_name = selected.split("  (")[0]
        # Apply swap
        df = st.session_state["weekly_plan"][focus_day]
        idx = df[df["ID"] == row_id].index
        if len(idx) > 0:
            i = idx[0]
            qty = float(df.loc[i, "Ποσότητα_γρ"])
            new_info = food_db[food_db["Τρόφιμο"] == new_food_name].iloc[0]
            ratio = qty / 100.0
            st.session_state["weekly_plan"][focus_day].loc[i, "Τρόφιμο"]      = new_food_name
            st.session_state["weekly_plan"][focus_day].loc[i, "Θερμίδες"]     = round(float(new_info.get("Θερμίδες", 0) or 0)     * ratio, 1)
            st.session_state["weekly_plan"][focus_day].loc[i, "Πρωτεΐνη"]     = round(float(new_info.get("Πρωτεΐνη", 0) or 0)     * ratio, 1)
            st.session_state["weekly_plan"][focus_day].loc[i, "Υδατάνθρακες"] = round(float(new_info.get("Υδατάνθρακες", 0) or 0) * ratio, 1)
            st.session_state["weekly_plan"][focus_day].loc[i, "Λιπαρά"]       = round(float(new_info.get("Λιπαρά", 0) or 0)       * ratio, 1)
            st.success(f"Swap: {current_food} → {new_food_name}")
            st.rerun()


# ═══════════════════════════════════════════════════════════
# DUPLICATE FULL DAY
# ═══════════════════════════════════════════════════════════

def render_duplicate_day_ui():
    """Drop-in UI για duplicate full day to another."""
    st.markdown("##### 📋 Αντιγραφή Ολόκληρης Ημέρας")
    dc1, dc2, dc3 = st.columns([2, 2, 1])
    with dc1:
        src_day = st.selectbox("Από:", DAYS, key="dup_src", label_visibility="collapsed")
    with dc2:
        tgt_day = st.selectbox(
            "Προς:",
            [d for d in DAYS if d != src_day],
            key="dup_tgt",
            label_visibility="collapsed"
        )
    with dc3:
        if st.button("📋 Copy Day", use_container_width=True, key="dup_btn"):
            src_df = st.session_state["weekly_plan"].get(src_day, pd.DataFrame())
            if src_df.empty:
                st.warning(f"Η {src_day} είναι κενή.")
            else:
                new_df = src_df.copy()
                new_df["ID"] = [str(uuid.uuid4()) for _ in range(len(new_df))]
                st.session_state["weekly_plan"][tgt_day] = new_df
                st.success(f"✅ Αντιγραφή {src_day} → {tgt_day}")
                st.rerun()
