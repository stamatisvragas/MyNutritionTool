"""
plan_migration.py — Βελτιωμένο migration έτοιμων διαιτών στο NGS tool.
Υποστηρίζει: PDF, εικόνες, paste text. Fuzzy food matching. Preview & edit.
"""

import streamlit as st
import google.generativeai as genai
import pandas as pd
import json
import os
import time
import uuid
import difflib
from PIL import Image

DAYS = ["Δευτέρα","Τρίτη","Τετάρτη","Πέμπτη","Παρασκευή","Σάββατο","Κυριακή"]
COLS = ["ID","Γεύμα","Τρόφιμο","Ποσότητα_γρ","Θερμίδες","Πρωτεΐνη","Υδατάνθρακες","Λιπαρά"]

# ═══════════════════════════════════════════════════════════
# FOOD MATCHING (Pure code — no AI)
# ═══════════════════════════════════════════════════════════

def fuzzy_match_food(extracted_name: str, db_foods: list[str], threshold: float = 0.55) -> tuple[str | None, float]:
    """
    Fuzzy match ενός εξαγμένου ονόματος τροφίμου με τη βάση.
    Returns (matched_name | None, similarity_score).
    """
    if not extracted_name or not db_foods:
        return None, 0.0

    name = extracted_name.strip().lower()

    # 1) Exact match (case-insensitive)
    for db_food in db_foods:
        if db_food.lower() == name:
            return db_food, 1.0

    # 2) Substring match (όλο το extracted είναι μέσα στο db, ή αντίστροφα)
    for db_food in db_foods:
        db_lower = db_food.lower()
        if name in db_lower or db_lower in name:
            # Score by length similarity
            score = min(len(name), len(db_lower)) / max(len(name), len(db_lower))
            if score >= 0.5:
                return db_food, round(score, 2)

    # 3) difflib closest match
    db_lower_list = [d.lower() for d in db_foods]
    matches = difflib.get_close_matches(name, db_lower_list, n=1, cutoff=threshold)
    if matches:
        # Find original casing
        idx = db_lower_list.index(matches[0])
        score = difflib.SequenceMatcher(None, name, matches[0]).ratio()
        return db_foods[idx], round(score, 2)

    return None, 0.0


def match_all_foods(extracted_plan: list[dict], db_foods: list[str]) -> list[dict]:
    """
    Παίρνει list of meal dicts από AI και προσθέτει matched_food + match_score.
    """
    matched = []
    for entry in extracted_plan:
        food_raw  = entry.get("Τρόφιμο", "")
        match, score = fuzzy_match_food(food_raw, db_foods)
        matched.append({
            **entry,
            "_original_food": food_raw,
            "_matched_food":  match,
            "_match_score":   score,
            "_match_status":  ("✅" if score >= 0.85 else "⚠️" if score >= 0.55 else "❌"),
        })
    return matched


# ═══════════════════════════════════════════════════════════
# AI EXTRACTION (Gemini supports PDF + images natively)
# ═══════════════════════════════════════════════════════════

EXTRACTION_PROMPT = """Είσαι expert διαιτολόγος. Ανέλυσε το εβδομαδιαίο διαιτολόγιο που σου δίνεται και επέστρεψε ΑΥΣΤΗΡΑ JSON Array με όλα τα γεύματα.

ΠΡΟΣΟΧΗ:
1. Βρες την ΗΜΕΡΑ κάθε γεύματος (Δευτέρα, Τρίτη, ...).
2. Βρες τον ΤΥΠΟ ΓΕΥΜΑΤΟΣ (Πρωινό, Δεκατιανό, Μεσημεριανό, Απογευματινό, Βραδινό, Προ-υπνικό σνακ, Προ-προπονητικό, Μετα-προπονητικό).
3. Σπάσε ΚΑΘΕ πιάτο στα ΞΕΧΩΡΙΣΤΑ υλικά του (π.χ. "Κοτόπουλο με ρύζι 400g" → 2 entries: "Κοτόπουλο" + "Ρύζι").
4. Δίνε ΟΛΕΣ τις ποσότητες σε γραμμάρια (αν είναι σε φλιτζάνια/κουτάλια, μετέτρεψε).
5. Αν δεν αναφέρεται μακροθρεπτικό, βάλε 0.
6. Αν το διαιτολόγιο δείχνει ΜΟΝΟ μία ημέρα, βάλτη στη Δευτέρα και άσε τις άλλες κενές.

Επέστρεψε ΜΟΝΟ JSON Array με αυτή τη μορφή (ΧΩΡΙΣ ```json fences):
[
  {
    "Ημέρα": "Δευτέρα",
    "Γεύμα": "Πρωινό",
    "Τρόφιμο": "Ψωμί ολικής",
    "Ποσότητα_γρ": 60,
    "Θερμίδες": 150,
    "Πρωτεΐνη": 5,
    "Υδατάνθρακες": 28,
    "Λιπαρά": 2
  },
  ...
]"""


def _clean_json(text: str):
    t = text.strip()
    if t.startswith("```json"): t = t[7:]
    elif t.startswith("```"):   t = t[3:]
    if t.endswith("```"):       t = t[:-3]
    return json.loads(t.strip())


def extract_plan_from_input(text_input: str = "", uploaded_files: list = None,
                            model_name: str = "gemini-flash-latest") -> list[dict]:
    """
    Δέχεται text ή/και αρχεία (PDF/εικόνες) και επιστρέφει list of meal dicts.
    Raises Exception αν αποτύχει το parsing.
    """
    model = genai.GenerativeModel(
        model_name=model_name,
        generation_config={"response_mime_type": "application/json"}
    )

    contents = [EXTRACTION_PROMPT]
    if text_input and text_input.strip():
        contents.append(f"\nΚείμενο διαιτολογίου:\n{text_input}")

    if uploaded_files:
        for f in uploaded_files:
            file_type = f.type if hasattr(f, "type") else ""
            file_name = f.name if hasattr(f, "name") else "file"

            if "pdf" in file_type.lower():
                # Gemini supports PDF directly via inline_data
                contents.append({
                    "mime_type": "application/pdf",
                    "data":      f.getvalue()
                })
            elif "image" in file_type.lower():
                contents.append(Image.open(f))

    res = model.generate_content(contents)
    return _clean_json(res.text)


# ═══════════════════════════════════════════════════════════
# UI RENDERER
# ═══════════════════════════════════════════════════════════

def render_migration_ui(food_db: pd.DataFrame, templates_db: dict, templates_file: str,
                        save_json_fn):
    """
    Drop-in UI για το βελτιωμένο migration.
    food_db        : το DataFrame τροφίμων (για food matching)
    templates_db   : current templates dict
    templates_file : path του templates.json
    save_json_fn   : function(filepath, data) για αποθήκευση
    """
    st.markdown("### 🪄 Βελτιωμένο Migration Έτοιμων Διαιτών")
    st.caption(
        "Ανέβασε **PDF, εικόνες ή paste text** από παλιά διαιτολόγια. "
        "Το AI εξάγει τη δομή, ο κώδικας ταιριάζει τα τρόφιμα με τη βάση σου, "
        "και κάνεις review πριν την αποθήκευση."
    )

    # ── INPUT SOURCES ─────────────────────────────────────
    in_col1, in_col2 = st.columns([1, 1])

    with in_col1:
        mig_files = st.file_uploader(
            "📎 PDF / Εικόνες (multi-upload)",
            type=["pdf", "png", "jpg", "jpeg"],
            accept_multiple_files=True,
            key="mig_files_v2"
        )
        if mig_files:
            st.caption(f"Φορτώθηκαν: {len(mig_files)} αρχεία")

    with in_col2:
        mig_text = st.text_area(
            "📋 Ή paste text:",
            height=120,
            key="mig_text_v2",
            placeholder="Επικόλληση κειμένου διαιτολογίου..."
        )

    template_name = st.text_input(
        "🏷️ Όνομα Πρότυπου:",
        key="mig_template_name_v2",
        placeholder="π.χ. ΣΔ2 Μεσογειακή 1800kcal"
    )

    # ── EXTRACTION ────────────────────────────────────────
    if st.button("🚀 Εξαγωγή & Ανάλυση", type="primary", use_container_width=True, key="mig_extract_v2"):
        if not template_name.strip():
            st.error("Δώσε όνομα πρότυπου πρώτα.")
            return
        if not mig_files and not mig_text.strip():
            st.error("Ανέβασε αρχεία ή κάνε paste κείμενο.")
            return

        with st.spinner("🤖 AI εξάγει δομή..."):
            try:
                extracted = extract_plan_from_input(
                    text_input=mig_text,
                    uploaded_files=mig_files
                )
            except Exception as e:
                st.error(f"Σφάλμα AI extraction: {e}")
                return

        if not extracted:
            st.error("Το AI δεν επέστρεψε γεύματα.")
            return

        # Food matching (pure code)
        with st.spinner("🔍 Ταίριασμα τροφίμων με τη βάση..."):
            db_foods = food_db["Τρόφιμο"].dropna().tolist() if "Τρόφιμο" in food_db.columns else []
            matched  = match_all_foods(extracted, db_foods)

        # Save to session for the review step
        st.session_state["mig_matched"]      = matched
        st.session_state["mig_template_name"] = template_name.strip()
        st.success(f"✅ Εξήχθησαν {len(matched)} γεύματα. Κάνε review παρακάτω και αποθήκευσε.")

    # ── REVIEW & EDIT ─────────────────────────────────────
    if "mig_matched" in st.session_state and st.session_state["mig_matched"]:
        st.markdown("---")
        st.markdown("#### 🔍 Review & Διόρθωση")

        matched   = st.session_state["mig_matched"]
        n_total   = len(matched)
        n_perfect = sum(1 for m in matched if m["_match_score"] >= 0.85)
        n_warn    = sum(1 for m in matched if 0.55 <= m["_match_score"] < 0.85)
        n_fail    = sum(1 for m in matched if m["_match_score"] < 0.55)

        # Stats banner
        sc1, sc2, sc3, sc4 = st.columns(4)
        sc1.metric("Σύνολο", n_total)
        sc2.metric("✅ Match (≥85%)", n_perfect)
        sc3.metric("⚠️ Πιθανό match", n_warn)
        sc4.metric("❌ Χωρίς match", n_fail)

        if n_fail > 0:
            st.warning(
                f"**{n_fail} τρόφιμα δεν βρέθηκαν στη βάση σου.** "
                "Διόρθωσε χειροκίνητα ή πρόσθεσέ τα στη Βάση Τροφίμων πρώτα."
            )

        # Build editable DataFrame
        df_review = pd.DataFrame([{
            "Status":       m["_match_status"],
            "Match Score":  m["_match_score"],
            "Original":     m["_original_food"],
            "Matched":      m["_matched_food"] or "",
            "Ημέρα":        m.get("Ημέρα", "Δευτέρα"),
            "Γεύμα":        m.get("Γεύμα", "Πρωινό"),
            "Ποσότητα_γρ":  m.get("Ποσότητα_γρ", 0),
            "Θερμίδες":     m.get("Θερμίδες", 0),
            "Πρωτεΐνη":     m.get("Πρωτεΐνη", 0),
            "Υδατάνθρακες": m.get("Υδατάνθρακες", 0),
            "Λιπαρά":       m.get("Λιπαρά", 0),
        } for m in matched])

        db_foods = food_db["Τρόφιμο"].dropna().tolist() if "Τρόφιμο" in food_db.columns else []
        meals_options = ["Πρωινό","Δεκατιανό","Μεσημεριανό","Απογευματινό","Βραδινό","Προ-υπνικό σνακ","Προ-προπονητικό","Μετα-προπονητικό"]

        edited = st.data_editor(
            df_review,
            use_container_width=True,
            height=420,
            num_rows="dynamic",
            column_config={
                "Status":      st.column_config.TextColumn("✓",         width="small", disabled=True),
                "Match Score": st.column_config.NumberColumn("Score",   width="small", disabled=True, format="%.2f"),
                "Original":    st.column_config.TextColumn("Αρχικό",    width="medium", disabled=True),
                "Matched":     st.column_config.SelectboxColumn("Στη Βάση", options=[""] + db_foods, width="medium", required=False),
                "Ημέρα":       st.column_config.SelectboxColumn("Ημέρα", options=DAYS, width="small"),
                "Γεύμα":       st.column_config.SelectboxColumn("Γεύμα", options=meals_options, width="medium"),
            },
            key="mig_review_editor"
        )

        unmatched_for_bulk = edited[edited["Matched"] == ""].to_dict("records")
        if unmatched_for_bulk:
            with st.expander(f"➕ Bulk Προσθήκη {len(unmatched_for_bulk)} άγνωστων τροφίμων στη βάση",
                             expanded=False):
                render_bulk_add_to_db(unmatched_for_bulk, food_db, "foods.xlsx")
        with st.expander("✍️ Χειροκίνητα Μακροθρεπτικά (override)", expanded=False):
            macros_override = render_macros_override_ui()
            if macros_override["active"]:
                st.session_state["mig_macros_override"] = macros_override

        # ── METADATA ──────────────────────────────────────
        st.markdown("##### 🏷️ Metadata Πρότυπου")
        mc1, mc2, mc3 = st.columns(3)
        with mc1:
            tpl_target_kcal = st.number_input("Στόχος Θερμίδων:", 800, 5000,
                                              int(edited["Θερμίδες"].sum() / 7) if not edited.empty else 2000,
                                              step=50, key="mig_tpl_kcal")
        with mc2:
            tpl_cuisine = st.selectbox("Τύπος Διατροφής:",
                ["Μεσογειακή","Low-carb","Keto","Vegan","Vegetarian","High-protein","Άλλο"],
                key="mig_tpl_cuisine")
        with mc3:
            tpl_audience = st.selectbox("Στόχος Πελάτη:",
                ["Συντήρηση","Απώλεια Βάρους","Αύξηση Βάρους","Αθλητικός","Κλινικός"],
                key="mig_tpl_audience")

        tpl_conditions = st.multiselect(
            "Παθήσεις (αν στοχεύει σε συγκεκριμένες):",
            ["ΣΔ2","Υπέρταση","Δυσλιπιδαιμία","IBS","Νεφρική Ανεπάρκεια","Κοιλιοκάκη","GERD","Λιπώδης Ήπαρ","Παχυσαρκία"],
            key="mig_tpl_conditions"
        )

        # ── SAVE ──────────────────────────────────────────
        scol1, scol2 = st.columns(2)

        with scol1:
            if st.button("💾 Αποθήκευση ως Πρότυπο", type="primary", use_container_width=True, key="mig_save_v2"):
                # Filter only rows with valid Matched food
                final = edited[edited["Matched"] != ""].copy()
                if final.empty:
                    st.error("Καμία έγκυρη γραμμή — όλα τα τρόφιμα χρειάζονται matching.")
                    return

                # Build template structure: dict with day → list of meals
                template_data = {}
                for day in DAYS:
                    day_rows = final[final["Ημέρα"] == day]
                    if not day_rows.empty:
                        template_data[day] = [{
                            "Γεύμα":        r["Γεύμα"],
                            "Τρόφιμο":      r["Matched"],
                            "Ποσότητα_γρ":  int(r["Ποσότητα_γρ"]),
                            "Θερμίδες":     float(r["Θερμίδες"]),
                            "Πρωτεΐνη":     float(r["Πρωτεΐνη"]),
                            "Υδατάνθρακες": float(r["Υδατάνθρακες"]),
                            "Λιπαρά":       float(r["Λιπαρά"]),
                        } for _, r in day_rows.iterrows()]
                    else:
                        template_data[day] = []

                # Wrap with metadata
                wrapped = {
                    "_meta": {
                        "target_kcal": tpl_target_kcal,
                        "cuisine":     tpl_cuisine,
                        "audience":    tpl_audience,
                        "conditions":  tpl_conditions,
                        "created_at":  pd.Timestamp.now().isoformat(),
                        "source":      "migration_v2",
                    },
                    "data": template_data,
                }
                templates_db[st.session_state["mig_template_name"]] = wrapped
                save_json_fn(templates_file, templates_db)

                # Cleanup
                del st.session_state["mig_matched"]
                del st.session_state["mig_template_name"]
                st.success(f"🎉 Αποθηκεύτηκε το πρότυπο '{wrapped['_meta'].get('source','')}'.")
                time.sleep(2)
                st.rerun()

        with scol2:
            if st.button("🗑️ Ακύρωση & Καθαρισμός", use_container_width=True, key="mig_cancel_v2"):
                if "mig_matched" in st.session_state:
                    del st.session_state["mig_matched"]
                if "mig_template_name" in st.session_state:
                    del st.session_state["mig_template_name"]
                st.rerun()


# ═══════════════════════════════════════════════════════════
# BULK ADD UNMATCHED FOODS TO DB
# ═══════════════════════════════════════════════════════════

def render_bulk_add_to_db(unmatched_rows: list[dict], food_db: pd.DataFrame, db_file: str):
    """
    Bulk προσθήκη άγνωστων τροφίμων στη βάση τροφίμων.
    unmatched_rows: list of dicts (από το data_editor: Original, Ποσότητα_γρ, Θερμίδες, ...)
    food_db       : υπάρχον DataFrame τροφίμων
    db_file       : path του foods.xlsx
    """
    if not unmatched_rows:
        st.caption("Δεν υπάρχουν άγνωστα τρόφιμα.")
        return

    st.caption(
        "Όρισε **Κατηγορία** και επιβεβαίωσε **μακροθρεπτικά / 100g** πριν την προσθήκη. "
        "Τα προτεινόμενα είναι αυτόματα κανονικοποιημένα από την ποσότητα του διαιτολογίου."
    )

    categories = [
        "Πρωτεΐνες", "Λίπη", "Υδατάνθρακες",
        "Φρέσκα τρόφιμα (Λαχανικά/Φρούτα)", "Γαλακτοκομικά",
        "Έτοιμα/Μαγειρευτά", "Σνακ & Ροφήματα", "Συνταγές", "Άλλο",
    ]

    # Συγκέντρωση unique τροφίμων από unmatched_rows
    seen = {}
    for r in unmatched_rows:
        name = (r.get("Original") or "").strip()
        if not name or name in seen:
            continue
        qty = float(r.get("Ποσότητα_γρ") or 0) or 100.0
        f = lambda key: float(r.get(key) or 0)
        ratio = 100.0 / qty if qty > 0 else 1.0
        seen[name] = {
            "Κατηγορία":    "Άλλο",
            "Τρόφιμο":      name,
            "Θερμίδες":     round(f("Θερμίδες")     * ratio, 1),
            "Πρωτεΐνη":     round(f("Πρωτεΐνη")     * ratio, 1),
            "Υδατάνθρακες": round(f("Υδατάνθρακες") * ratio, 1),
            "Λιπαρά":       round(f("Λιπαρά")       * ratio, 1),
        }

    if not seen:
        st.caption("Δεν υπάρχουν έγκυρα άγνωστα τρόφιμα.")
        return

    bulk_df = pd.DataFrame(seen.values())

    edited_bulk = st.data_editor(
        bulk_df,
        use_container_width=True,
        num_rows="dynamic",
        column_config={
            "Κατηγορία":    st.column_config.SelectboxColumn("Κατηγορία", options=categories, required=True),
            "Τρόφιμο":      st.column_config.TextColumn("Τρόφιμο", required=True),
            "Θερμίδες":     st.column_config.NumberColumn("kcal/100g", min_value=0.0, step=1.0),
            "Πρωτεΐνη":     st.column_config.NumberColumn("Π/100g",   min_value=0.0, step=0.1),
            "Υδατάνθρακες": st.column_config.NumberColumn("Υ/100g",   min_value=0.0, step=0.1),
            "Λιπαρά":       st.column_config.NumberColumn("Λ/100g",   min_value=0.0, step=0.1),
        },
        key="bulk_add_editor",
    )

    if st.button(
        f"💾 Προσθήκη {len(edited_bulk)} τροφίμων στη βάση",
        type="primary",
        use_container_width=True,
        key="bulk_add_submit",
    ):
        # Πέταξε rows χωρίς όνομα
        to_add = edited_bulk[edited_bulk["Τρόφιμο"].astype(str).str.strip() != ""].copy()
        if to_add.empty:
            st.error("Δεν υπάρχουν έγκυρες γραμμές προς προσθήκη.")
            return

        existing = set(food_db["Τρόφιμο"].dropna().astype(str).tolist()) if "Τρόφιμο" in food_db.columns else set()
        to_add = to_add[~to_add["Τρόφιμο"].astype(str).isin(existing)]
        if to_add.empty:
            st.info("Όλα τα τρόφιμα υπάρχουν ήδη στη βάση.")
            return

        combined = pd.concat([food_db, to_add], ignore_index=True)
        try:
            combined.to_excel(db_file, index=False)
            st.success(f"✅ Προστέθηκαν {len(to_add)} νέα τρόφιμα στη βάση.")
            time.sleep(1)
            st.rerun()
        except Exception as e:
            st.error(f"Σφάλμα αποθήκευσης βάσης: {e}")


# ═══════════════════════════════════════════════════════════
# MACROS OVERRIDE UI
# ═══════════════════════════════════════════════════════════

def render_macros_override_ui() -> dict:
    """
    UI για χειροκίνητο override των μακροθρεπτικών του πρότυπου
    (όταν το AI δεν τα έχει εξαγάγει σωστά).
    Returns dict: {"active": bool, "kcal": float, "protein_g": float, "carbs_g": float, "fat_g": float}.
    """
    use = st.checkbox(
        "Ενεργοποίηση χειροκίνητων macros για το πρότυπο",
        key="mig_macros_override_active",
        help="Αν το AI δεν εξήγαγε σωστά τα macros, βάλε εδώ τους στόχους που θες να χρησιμοποιηθούν."
    )
    if not use:
        return {"active": False, "kcal": 0.0, "protein_g": 0.0, "carbs_g": 0.0, "fat_g": 0.0}

    mc1, mc2, mc3, mc4 = st.columns(4)
    with mc1:
        kcal = st.number_input("kcal/ημέρα", 800.0, 6000.0,
                               float(st.session_state.get("mig_override_kcal", 2000.0)),
                               step=50.0, key="mig_override_kcal")
    with mc2:
        p = st.number_input("Πρωτεΐνη (g)", 0.0, 600.0,
                            float(st.session_state.get("mig_override_p", 120.0)),
                            step=1.0, key="mig_override_p")
    with mc3:
        c = st.number_input("Υδατάνθρακες (g)", 0.0, 1000.0,
                            float(st.session_state.get("mig_override_c", 220.0)),
                            step=1.0, key="mig_override_c")
    with mc4:
        f = st.number_input("Λιπαρά (g)", 0.0, 400.0,
                            float(st.session_state.get("mig_override_f", 70.0)),
                            step=1.0, key="mig_override_f")

    total = p * 4 + c * 4 + f * 9
    if kcal > 0:
        dev = (total - kcal) / kcal * 100
        if abs(dev) <= 3:
            st.caption(f"✅ Macros ≈ {int(total)} kcal ({dev:+.1f}%)")
        else:
            st.caption(f"⚠️ Macros = {int(total)} kcal — απόκλιση {dev:+.1f}% από στόχο")

    return {
        "active":    True,
        "kcal":      float(kcal),
        "protein_g": float(p),
        "carbs_g":   float(c),
        "fat_g":     float(f),
    }
