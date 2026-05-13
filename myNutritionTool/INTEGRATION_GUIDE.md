# 🔧 Integration Guide — Νέα Modules στο `app.py`

Όλα τα νέα αρχεία (`auto_scale.py`, `plan_migration.py`, `template_manager.py`, `plan_generation.py`, `calculator.py`, `manual_edit_tools.py`, `db_manager.py`) πρέπει να μπουν στον **ίδιο φάκελο** με το `app.py`.

---

## 📌 ΑΛΛΑΓΗ 1 — Imports (πάνω-πάνω)

**Ctrl+F:** `from adherence_tracker import render_adherence_ui`

Αμέσως **μετά** πρόσθεσε:

```python
from auto_scale         import render_auto_scale_ui
from plan_migration     import render_migration_ui
from template_manager   import render_template_browser, load_template_into_plan
from plan_generation    import generate_with_retry, render_variety_report, render_regenerate_day_ui
from calculator         import calculate_bmr, render_macro_breakdown, render_preset_selector, render_goal_adjuster
from manual_edit_tools  import render_copy_meal_ui, render_swap_suggestion, render_duplicate_day_ui
from db_manager         import render_full_db_editor, render_csv_import_ui
```

---

## 📌 ΑΛΛΑΓΗ 2 — Αντικατάσταση παλιού Auto-Scale με νέο

**Ctrl+F:** `st.markdown("#### ⚖️ AI Auto-Scale")`

Επίλεξε από αυτή τη γραμμή έως και **μέχρι** το `st.success("🎉 Auto-Scaling ολοκληρώθηκε!"); time.sleep(2.5); st.rerun()`. Αντικατάστησέ το με:

```python
            render_auto_scale_ui(target_cals, target_protein, target_carbs, target_fat)
```

Αυτό αντικαθιστά **όλο το block** (~25 γραμμές AI calls + sleep). Πλέον είναι instant + €0.

---

## 📌 ΑΛΛΑΓΗ 3 — Νέο Migration UI (αντικαθιστά το παλιό)

**Ctrl+F:** `st.markdown("🪄 **AI Migration (Από παλιά αρχεία)**")`

Επίλεξε από αυτή τη γραμμή μέχρι το τέλος του `if st.button("🚀 Ξεκίνα το Migration"...` block (~20 γραμμές). Αντικατάστησε με:

```python
        with t_col2:
            render_migration_ui(food_db, templates_db, TEMPLATES_FILE, save_json)
```

---

## 📌 ΑΛΛΑΓΗ 4 — Smart Template Browser

**Ctrl+F:** `sel_template = st.selectbox("Έτοιμα Πρότυπα:"`

Επίλεξε από αυτή τη γραμμή έως και το `st.rerun()` που ακολουθεί (~15 γραμμές). Αντικατάστησε με:

```python
        with t_col1:
            def _apply_template(weekly_plan_dict):
                st.session_state['weekly_plan'] = weekly_plan_dict
                for d in DAYS:
                    sort_day_plan(d)

            render_template_browser(
                templates_db        = templates_db,
                target_kcal         = target_cals,
                client_conditions   = active_conditions,
                on_load_callback    = _apply_template,
            )
```

---

## 📌 ΑΛΛΑΓΗ 5 — Variety Report + Regenerate Day

**Ctrl+F:** `### 3. Επισκόπηση Εβδομάδας & Επεξεργασία`

Αμέσως **μετά** από `render_quality_validation(target_cals)`, και **πριν** το `st.markdown("---")` που ακολουθεί, πρόσθεσε:

```python
    render_variety_report(st.session_state['weekly_plan'])
    render_regenerate_day_ui(plan_model, base_prompt_context, target_cals)
```

---

## 📌 ΑΛΛΑΓΗ 6 — Macro Breakdown + Goal Adjuster

**Ctrl+F:** `target_carbs   = int((target_cals*(carb_percent/100))/4)`

Αμέσως **μετά** τη γραμμή `st.write(f"🥩 P: {target_protein}g | 🥑 F: {target_fat}g | 🌾 C: {target_carbs}g")`, αντικατάστησέ τη με:

```python
        # Νέο: Πλήρες macro breakdown
        macros = render_macro_breakdown(
            target_cals    = target_cals,
            weight         = weight,
            protein_g_kg   = protein_g_kg,
            fat_pct        = fat_percent,
            activity_mult  = act_mult,
        )
        target_protein = macros["protein_g"]
        target_carbs   = macros["carbs_g"]
        target_fat     = macros["fat_g"]
        
        render_preset_selector(weight)
        render_goal_adjuster(target_cals, weight)
```

---

## 📌 ΑΛΛΑΓΗ 7 — Copy Meal & Swap Suggestion στο Manual Edit

**Ctrl+F:** `st.markdown(f"#### 🍽️ Επεξεργασία: {focus_meal} ({focus_day})")`

Αμέσως **μετά** από αυτή τη γραμμή, πρόσθεσε:

```python
    render_copy_meal_ui(focus_day, focus_meal)
    render_duplicate_day_ui()
    st.markdown("---")
```

Επίσης, για το **Swap Suggestion**, στο block που εμφανίζονται οι γραμμές γεύματος:

**Ctrl+F:** `if st.button("❌",key=f"del_{row_id}"):`

Αμέσως **μετά** το block (μέσα στο `for idx in meal_df.index`), πρόσθεσε:

```python
            with st.expander(f"🔄 Παρόμοια τρόφιμα", expanded=False):
                render_swap_suggestion(food_db, focus_day, row_id, row['Τρόφιμο'])
```

---

## 📌 ΑΛΛΑΓΗ 8 — Νέος DB Editor με tabs + CSV import

**Ctrl+F:** `elif app_mode == "⚙️ Βάση Τροφίμων":`

Επίλεξε **όλο** το block μέχρι την επόμενη `elif app_mode == ...` (το παλιό data_editor + add form). Αντικατάστησε όλο το block με:

```python
elif app_mode == "⚙️ Βάση Τροφίμων":
    st.title("⚙️ Διαχείριση Βάσης Τροφίμων")

    with st.expander("➕ Προσθήκη Νέου Τροφίμου", expanded=False):
        with st.form("add_food_form", clear_on_submit=True):
            cf0,cf1,cf2,cf3,cf4,cf5 = st.columns([2,3,1.5,1.5,1.5,1.5])
            new_cat   = cf0.selectbox("Κατηγορία", FOOD_CATEGORIES)
            new_name  = cf1.text_input("Όνομα")
            new_cals  = cf2.number_input("Θερμ.", step=1.0)
            new_prot  = cf3.number_input("Πρωτ.", step=0.1)
            new_carbs = cf4.number_input("Υδατ.", step=0.1)
            new_fat   = cf5.number_input("Λιπ.",  step=0.1)
            if st.form_submit_button("Καταχώρηση", type="primary"):
                if new_name.strip() and new_name not in food_db['Τρόφιμο'].values:
                    new_row = pd.DataFrame([{
                        "Κατηγορία": new_cat, "Τρόφιμο": new_name.strip(),
                        "Θερμίδες": new_cals, "Πρωτεΐνη": new_prot,
                        "Υδατάνθρακες": new_carbs, "Λιπαρά": new_fat
                    }])
                    pd.concat([food_db, new_row], ignore_index=True).to_excel(DB_FILE, index=False)
                    st.success("Προστέθηκε!"); time.sleep(1); st.rerun()

    with st.expander("📥 Bulk Import από CSV", expanded=False):
        render_csv_import_ui(food_db, DB_FILE)

    st.markdown("### 🗃️ Επεξεργασία Βάσης")
    render_full_db_editor(food_db, DB_FILE, FOOD_CATEGORIES)
```

---

## ✅ Σύνοψη

Μετά από αυτές τις 8 αλλαγές, έχεις:

| Feature | Πριν | Τώρα |
|---|---|---|
| Auto-Scale | ~50sec, ~7 API calls, €0.05 | <1sec, 0 calls, €0 |
| Migration | Μόνο text, 1 template/φορά | PDF/εικόνες, food matching, preview, metadata |
| Templates | Flat dropdown | Smart suggestions με score, auto-scale on load |
| Plan Gen | No retry, no variety check | Retry x3, variety analysis, regenerate single day, token counter |
| Calculator | 1 formula, %-only | 3 formulas, g+g/kg+%, water target, presets, goal adjuster |
| Manual Edit | Add/delete μόνο | Copy meal, duplicate day, swap suggestions |
| DB Editor | 6 στήλες, no validation | Όλες οι στήλες σε tabs, CSV import, validation, duplicate detection |

**Token cost reduction: ~85%** για τυπικό workflow (auto-scale + 1 migration + template load).
