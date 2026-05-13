"""
db_manager.py — Βελτιωμένη διαχείριση βάσης τροφίμων.
- Επεξεργασία ΟΛΩΝ των στηλών (όχι μόνο 6) με tabs (Macros / Clinical / Other)
- CSV bulk import με preview & validation
- Duplicate detection (fuzzy)
- Nutrition validation rules
"""

import streamlit as st
import pandas as pd
import difflib
import io


# ═══════════════════════════════════════════════════════════
# COLUMN GROUPING
# ═══════════════════════════════════════════════════════════

CORE_COLS = ["Κατηγορία", "Τρόφιμο"]
MACRO_COLS = ["Θερμίδες", "Πρωτεΐνη", "Υδατάνθρακες", "Λιπαρά"]
CLINICAL_KEYWORDS = ["FODMAP", "GI", "Πουρίνες", "Νάτριο", "Κάλιο", "Φώσφορος",
                     "Κορεσμένα", "Φυτικ", "Σάκχαρα", "Χοληστερόλη"]


def categorize_columns(df: pd.DataFrame) -> dict:
    """Group columns into Core / Macro / Clinical / Other."""
    groups = {"core": [], "macro": [], "clinical": [], "other": []}
    for col in df.columns:
        if col in CORE_COLS:
            groups["core"].append(col)
        elif col in MACRO_COLS:
            groups["macro"].append(col)
        elif any(kw.lower() in col.lower() for kw in CLINICAL_KEYWORDS):
            groups["clinical"].append(col)
        else:
            groups["other"].append(col)
    return groups


# ═══════════════════════════════════════════════════════════
# DUPLICATE DETECTION
# ═══════════════════════════════════════════════════════════

def find_duplicates(df: pd.DataFrame, threshold: float = 0.85) -> list[tuple]:
    """
    Returns list of potential duplicates [(name1, name2, similarity)].
    """
    if "Τρόφιμο" not in df.columns:
        return []
    foods = df["Τρόφιμο"].dropna().tolist()
    duplicates = []
    seen = set()
    for i, f1 in enumerate(foods):
        for j, f2 in enumerate(foods[i+1:], start=i+1):
            if (f1, f2) in seen or (f2, f1) in seen:
                continue
            score = difflib.SequenceMatcher(None, f1.lower(), f2.lower()).ratio()
            if score >= threshold:
                duplicates.append((f1, f2, round(score, 2)))
                seen.add((f1, f2))
    return sorted(duplicates, key=lambda x: -x[2])


# ═══════════════════════════════════════════════════════════
# VALIDATION
# ═══════════════════════════════════════════════════════════

def validate_food_row(row: dict) -> list[str]:
    """Returns list of validation warnings. Empty = valid."""
    warnings = []

    name = str(row.get("Τρόφιμο", "")).strip()
    if not name:
        warnings.append("❌ Λείπει το όνομα")

    try:
        kcal = float(row.get("Θερμίδες", 0) or 0)
        prot = float(row.get("Πρωτεΐνη", 0) or 0)
        carb = float(row.get("Υδατάνθρακες", 0) or 0)
        fat  = float(row.get("Λιπαρά", 0) or 0)

        if kcal < 0 or prot < 0 or carb < 0 or fat < 0:
            warnings.append("❌ Αρνητικές τιμές")
        if kcal > 900:
            warnings.append(f"⚠️ Θερμίδες {kcal}/100g — απίθανο (max λογικό ~900 για καθαρό λάδι)")
        if prot > 100 or carb > 100 or fat > 100:
            warnings.append("❌ Macro >100g/100g — αδύνατο")

        # Cross-check: macros vs kcal
        calculated_kcal = prot * 4 + carb * 4 + fat * 9
        if kcal > 0 and calculated_kcal > 0:
            dev_pct = abs(kcal - calculated_kcal) / kcal * 100
            if dev_pct > 25:
                warnings.append(
                    f"⚠️ Ασυμφωνία: μακροθρεπτικά → {calculated_kcal:.0f}kcal "
                    f"αλλά καταχωρημένες {kcal}kcal (απόκλιση {dev_pct:.0f}%)"
                )
    except (TypeError, ValueError):
        warnings.append("❌ Μη-αριθμητικές τιμές σε macros")

    return warnings


def validate_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Adds _warnings column with list of issues per row."""
    if df.empty:
        return df
    df = df.copy()
    df["_warnings"] = df.apply(lambda row: validate_food_row(row.to_dict()), axis=1)
    return df


# ═══════════════════════════════════════════════════════════
# CSV BULK IMPORT
# ═══════════════════════════════════════════════════════════

def render_csv_import_ui(food_db: pd.DataFrame, db_file: str):
    """Drop-in UI για bulk CSV import με preview & validation."""
    st.markdown("##### 📥 Bulk Import από CSV")
    st.caption(
        "Ανέβασε CSV με στήλες: Κατηγορία, Τρόφιμο, Θερμίδες, Πρωτεΐνη, Υδατάνθρακες, Λιπαρά. "
        "Επιπλέον στήλες (FODMAP, GI κλπ.) θα προστεθούν αυτόματα."
    )

    csv_file = st.file_uploader("Αρχείο CSV:", type=["csv"], key="csv_import_v2")

    if csv_file:
        try:
            new_df = pd.read_csv(csv_file)
        except Exception as e:
            st.error(f"Σφάλμα ανάγνωσης CSV: {e}")
            return

        st.markdown(f"**Προεπισκόπηση:** {len(new_df)} γραμμές, {len(new_df.columns)} στήλες")

        # Validate
        validated = validate_dataframe(new_df)
        n_with_warnings = validated["_warnings"].apply(lambda w: len(w) > 0).sum()

        # Stats
        sc1, sc2, sc3 = st.columns(3)
        sc1.metric("Συνολικές γραμμές", len(new_df))
        sc2.metric("Έγκυρες", len(new_df) - n_with_warnings)
        sc3.metric("Με προειδοποιήσεις", n_with_warnings, delta_color="inverse")

        # Show problematic rows
        if n_with_warnings > 0:
            with st.expander(f"⚠️ {n_with_warnings} γραμμές με προειδοποιήσεις", expanded=False):
                problematic = validated[validated["_warnings"].apply(lambda w: len(w) > 0)]
                for _, row in problematic.head(20).iterrows():
                    st.markdown(f"**{row.get('Τρόφιμο', '?')}**: {' | '.join(row['_warnings'])}")

        # Detect duplicates with existing DB
        if "Τρόφιμο" in food_db.columns and "Τρόφιμο" in new_df.columns:
            existing_names = set(food_db["Τρόφιμο"].dropna().str.lower())
            new_names      = set(new_df["Τρόφιμο"].dropna().str.lower())
            exact_dupes    = existing_names & new_names
            if exact_dupes:
                st.warning(
                    f"🔁 **{len(exact_dupes)} τρόφιμα υπάρχουν ήδη στη βάση** "
                    f"(πρώτα 5: {', '.join(list(exact_dupes)[:5])})"
                )

        # Preview
        st.dataframe(
            validated.drop(columns=["_warnings"]).head(10),
            use_container_width=True,
            height=300
        )

        # Mode selector
        mode = st.radio(
            "Τρόπος εισαγωγής:",
            ["Προσθήκη (skip duplicates)", "Αντικατάσταση duplicates", "Προσθήκη όλων (επιτρέπει duplicates)"],
            horizontal=True,
            key="csv_import_mode"
        )

        if st.button("📥 Εισαγωγή στη Βάση", type="primary", use_container_width=True, key="csv_do_import"):
            new_df_clean = new_df.copy()
            try:
                if mode == "Προσθήκη (skip duplicates)":
                    if "Τρόφιμο" in food_db.columns:
                        new_df_clean = new_df_clean[
                            ~new_df_clean["Τρόφιμο"].str.lower().isin(existing_names)
                        ]
                    merged = pd.concat([food_db, new_df_clean], ignore_index=True)
                elif mode == "Αντικατάσταση duplicates":
                    if "Τρόφιμο" in food_db.columns:
                        food_db_filtered = food_db[
                            ~food_db["Τρόφιμο"].str.lower().isin(new_df_clean["Τρόφιμο"].str.lower())
                        ]
                        merged = pd.concat([food_db_filtered, new_df_clean], ignore_index=True)
                    else:
                        merged = new_df_clean
                else:
                    merged = pd.concat([food_db, new_df_clean], ignore_index=True)

                merged.to_excel(db_file, index=False)
                st.success(f"✅ Εισήχθησαν {len(new_df_clean)} γραμμές. Σύνολο: {len(merged)}")
                import time
                time.sleep(2)
                st.rerun()
            except Exception as e:
                st.error(f"Σφάλμα αποθήκευσης: {e}")


# ═══════════════════════════════════════════════════════════
# DUPLICATE REPORT UI
# ═══════════════════════════════════════════════════════════

def render_duplicate_report(food_db: pd.DataFrame):
    """Drop-in UI για έλεγχο duplicates στη βάση."""
    st.markdown("##### 🔍 Εντοπισμός Διπλοεγγραφών")

    threshold = st.slider("Ευαισθησία (%)", 70, 99, 85, key="dup_threshold") / 100

    if st.button("🔎 Σάρωση Βάσης", key="dup_scan"):
        with st.spinner(f"Σάρωση {len(food_db)} τροφίμων..."):
            duplicates = find_duplicates(food_db, threshold=threshold)

        if not duplicates:
            st.success("✅ Δεν βρέθηκαν πιθανές διπλοεγγραφές.")
        else:
            st.warning(f"Βρέθηκαν **{len(duplicates)}** πιθανά ζευγάρια:")
            for f1, f2, score in duplicates[:30]:
                st.markdown(
                    f"<div style='background:#fff7ed;border-left:3px solid #d97706;"
                    f"padding:8px 12px;border-radius:5px;margin-bottom:5px;font-size:13px;'>"
                    f"<b>{f1}</b> ↔ <b>{f2}</b> "
                    f"<span style='color:#666;font-size:11px;'>(similarity: {score})</span>"
                    f"</div>",
                    unsafe_allow_html=True
                )
            if len(duplicates) > 30:
                st.caption(f"...και άλλα {len(duplicates) - 30} ζευγάρια")


# ═══════════════════════════════════════════════════════════
# FULL EDITOR WITH TABS
# ═══════════════════════════════════════════════════════════

def render_full_db_editor(food_db: pd.DataFrame, db_file: str, food_categories: list):
    """Full DB editor με tabs για κάθε group στηλών."""
    groups = categorize_columns(food_db)

    tab_macro, tab_clinical, tab_other, tab_validate = st.tabs([
        f"🥩 Macros ({len(groups['macro'])})",
        f"🩺 Clinical ({len(groups['clinical'])})",
        f"📋 Άλλες ({len(groups['other'])})",
        "✅ Validation",
    ])

    visible_cols_options = {
        "🥩 Macros":   groups["core"] + groups["macro"],
        "🩺 Clinical": groups["core"] + groups["clinical"],
        "📋 Άλλες":    groups["core"] + groups["other"],
    }

    with tab_macro:
        cols_to_show = visible_cols_options["🥩 Macros"]
        edited = st.data_editor(
            food_db[cols_to_show] if all(c in food_db.columns for c in cols_to_show) else food_db,
            num_rows="dynamic",
            use_container_width=True,
            height=550,
            key="db_editor_macro",
            column_config={
                "Κατηγορία": st.column_config.SelectboxColumn("Κατηγορία", options=food_categories, required=True),
                "Τρόφιμο":   st.column_config.TextColumn("Όνομα", required=True),
            }
        )
        if st.button("💾 Αποθήκευση Macros", key="save_macro"):
            food_db.update(edited)
            food_db.to_excel(db_file, index=False)
            st.success("✅ Αποθηκεύτηκαν.")

    with tab_clinical:
        if not groups["clinical"]:
            st.info("Δεν υπάρχουν κλινικές στήλες στη βάση.")
        else:
            cols_to_show = visible_cols_options["🩺 Clinical"]
            edited_c = st.data_editor(
                food_db[cols_to_show],
                num_rows="dynamic",
                use_container_width=True,
                height=550,
                key="db_editor_clinical"
            )
            if st.button("💾 Αποθήκευση Clinical", key="save_clinical"):
                food_db.update(edited_c)
                food_db.to_excel(db_file, index=False)
                st.success("✅ Αποθηκεύτηκαν.")

    with tab_other:
        if not groups["other"]:
            st.info("Δεν υπάρχουν επιπλέον στήλες.")
        else:
            cols_to_show = visible_cols_options["📋 Άλλες"]
            edited_o = st.data_editor(
                food_db[cols_to_show],
                num_rows="dynamic",
                use_container_width=True,
                height=550,
                key="db_editor_other"
            )
            if st.button("💾 Αποθήκευση Other", key="save_other"):
                food_db.update(edited_o)
                food_db.to_excel(db_file, index=False)
                st.success("✅ Αποθηκεύτηκαν.")

    with tab_validate:
        validated = validate_dataframe(food_db)
        n_problems = validated["_warnings"].apply(lambda w: len(w) > 0).sum()

        if n_problems == 0:
            st.success(f"✅ Όλες οι {len(food_db)} γραμμές είναι έγκυρες.")
        else:
            st.warning(f"**{n_problems} γραμμές** έχουν προειδοποιήσεις:")
            problematic = validated[validated["_warnings"].apply(lambda w: len(w) > 0)]
            for _, row in problematic.iterrows():
                st.markdown(
                    f"**{row.get('Τρόφιμο', '?')}** ({row.get('Κατηγορία', '?')}): "
                    f"{' · '.join(row['_warnings'])}"
                )

        st.markdown("---")
        render_duplicate_report(food_db)
