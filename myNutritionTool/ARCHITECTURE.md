# Pro Nutrition Engine — Αρχιτεκτονική Συστήματος

> Τεκμηρίωση για developer + designer. Στόχος: πλήρης κατανόηση της ροής δεδομένων, των dependencies, και των data structures, ώστε να ξανακτιστεί σε Ruby χωρίς απώλειες.

---

## Περιεχόμενα

1. [Επισκόπηση](#1-επισκόπηση)
2. [Module Map](#2-module-map)
3. [Data Flow — Η μεγάλη εικόνα](#3-data-flow--η-μεγάλη-εικόνα)
4. [Source of Truth ανά Datum](#4-source-of-truth-ανά-datum)
5. [Module-by-Module Reference](#5-module-by-module-reference)
6. [Session State — Streamlit specifics](#6-session-state--streamlit-specifics)
7. [File-based Persistence](#7-file-based-persistence)
8. [Critical Code Paths](#8-critical-code-paths)
9. [Known Quirks & Lessons Learned](#9-known-quirks--lessons-learned)

---

## 1. Επισκόπηση

**Pro Nutrition Engine** είναι Streamlit-based εφαρμογή για κλινικούς διαιτολόγους που:

1. Διατηρεί βάση **637 τροφίμων** σε xlsx με 35 στήλες (μακρο-/μικρο-θρεπτικά, FODMAP, GI, σερβίρισμα)
2. Φιλτράρει τη βάση **κλινικά** ανά πάθηση (65 παθήσεις, 16 contradiction guards)
3. Καλεί **Gemini API** για να γεννήσει εβδομαδιαίο πλάνο 7 ημερών × 5+ γευμάτων
4. Επιτρέπει **χειροκίνητη επεξεργασία** ποσοτήτων και τροφίμων με unit-aware UI
5. Παράγει **HTML/PDF export** με ομαδοποιημένη λίστα σούπερ μάρκετ
6. Παρακολουθεί **adherence** (συμμόρφωση) μέσω ημερολογίου food log

**Tech Stack:**
- **Streamlit** — UI framework
- **pandas** — όλα τα data ως DataFrames
- **openpyxl** — xlsx read/write
- **google.generativeai** — AI integration (Gemini)
- **JSON files** — persistence για clients, recipes, brands, notes, combos
- **plotly** — γραφήματα adherence

**Single-user assumption.** Δεν υπάρχει multi-tenancy. Όλα τα αρχεία είναι στο τοπικό filesystem του διαιτολόγου.

---

## 2. Module Map

### Hub-and-spoke αρχιτεκτονική

```
              ┌──────────────────────────────┐
              │           app.py             │  ← Streamlit entry point (1275 lines)
              │  (Orchestrator + main UI)    │
              └──────────────────────────────┘
                          │
       ┌──────────────────┼──────────────────┬──────────────────┐
       │                  │                  │                  │
       ▼                  ▼                  ▼                  ▼
   Calculator         AI/Plan           Manual UI           Clinical
   ──────────         ───────           ─────────           ────────
   calculator.py      plan_generation   manual_edit_tools   clinical_master ◄─┐
   smart_sample.py    plan_migration    auto_scale          clinical_food_     │
                                                            filter             │
                                                                               │
   ┌───────────────────────────────────────────────────────────────────────────┘
   │
   ├─ clinical_rules_metabolic       (9 rules)
   ├─ clinical_rules_cardio_gastro   (5 + 9 rules)
   ├─ clinical_rules_hepatic_renal   (6 + 6 rules)
   ├─ clinical_rules_final           (3 + 2 + 8 + 6 rules)
   └─ clinical_rules_conditions      (12 conditions)
                                              ↑
                                     (clinical_master ενοποιεί όλα)
```

### Mermaid dependency graph

```mermaid
graph TD
    APP[app.py<br/>orchestrator]

    APP --> DB[db_manager.py]
    APP --> CALC[calculator.py]
    APP --> SAMPLE[smart_sample.py]
    APP --> SDET[serving_detector.py]
    APP --> SFMT[serving_formatter.py]
    APP --> CFF[clinical_food_filter.py]
    APP --> CM[clinical_master.py]
    APP --> PGEN[plan_generation.py]
    APP --> PMIG[plan_migration.py]
    APP --> MET[manual_edit_tools.py]
    APP --> ASCALE[auto_scale.py]
    APP --> ADH[adherence_tracker.py]

    CM --> CRM[clinical_rules_metabolic]
    CM --> CRCG[clinical_rules_cardio_gastro]
    CM --> CRHR[clinical_rules_hepatic_renal]
    CM --> CRF[clinical_rules_final]
    CM --> CRC[clinical_rules_conditions]

    APP -.reads.-> FOODS[(foods.xlsx)]
    APP -.reads.-> CLIENTS[(clients.json)]
    APP -.reads.-> RECIPES[(recipes.json)]
    APP -.reads.-> BRANDS[(brands.json)]
    APP -.reads.-> NOTES[(notes.json)]
    APP -.reads.-> COMBOS[(combos.json)]
    ADH -.reads.-> ADHFILE[(adherence.json)]

    APP -.API call.-> GEMINI{Gemini API}
    PGEN -.API call.-> GEMINI
    PMIG -.API call.-> GEMINI
```

**Παρατήρηση:** Όλα τα modules εκτός του `clinical_master.py` είναι **leaves** (καμία εσωτερική εξάρτηση). Αυτό κάνει το Ruby port στραιγκφόρβορντ — κάθε module port-άρεται ξεχωριστά.

---

## 3. Data Flow — Η μεγάλη εικόνα

### Lifecycle ενός weekly plan

```
┌────────────────────────────────────────────────────────────────┐
│ STEP 1: Στοιχεία πελάτη                                       │
│ ─────────────────────────                                     │
│ User input → st.session_state["c_*"]                          │
│ ─ c_gender, c_weight, c_height, c_age, c_activity             │
│ ─ c_target_cals, c_protein_g, c_fat_percent                   │
│ ─ c_history, c_dislikes                                       │
│ ─ active_conditions (από clinical_master UI)                  │
└────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌────────────────────────────────────────────────────────────────┐
│ STEP 2: Φόρτωση βάσης                                         │
│ ─────────────────────                                         │
│ foods.xlsx → pd.read_excel() → food_db (DataFrame)            │
│                                                               │
│ 35 στήλες: Κατηγορία, Τρόφιμο, Θερμίδες, Πρωτεΐνη,           │
│ Υδατάνθρακες, ..., Μονάδα Σερβιρίσματος,                     │
│ Γραμμάρια ανά Μονάδα, Στρογγυλοποίηση                        │
└────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌────────────────────────────────────────────────────────────────┐
│ STEP 3: Clinical filtering (αν υπάρχουν παθήσεις)             │
│ ─────────────────────────────────────────────                 │
│ clinical_food_filter.filter_foods_by_conditions(              │
│     food_db, active_conditions, BASELINE_LIMITS               │
│ ) → filtered_db                                               │
│                                                               │
│ Εφαρμόζει rules: Na<400 για ΥΠ, P<200mg ΧΝΝ, χωρίς λακτόζη,  │
│ χωρίς γλουτένη (συμπ. Ίχνη), low FODMAP κ.λπ.                │
└────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌────────────────────────────────────────────────────────────────┐
│ STEP 4: Smart sampling (αν ΔΕΝ υπάρχουν παθήσεις)             │
│ ─────────────────────────────────────────────                 │
│ smart_sample.smart_sample_db(filtered_db, seed=...) → ai_db   │
│                                                               │
│ ~120 weighted-random τρόφιμα. Αποκλείει: brands, βότανα,     │
│ αλκοόλ. Tier weights: Tier1=3.0×, Tier4=0.3×                 │
└────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌────────────────────────────────────────────────────────────────┐
│ STEP 5: Build prompt context                                  │
│ ─────────────────────────                                     │
│ base_prompt_context = (                                       │
│   client_info + clinical_block(65 rules) + system_rules(6) + │
│   note + extra_instructions + filtered_db_text                │
│ )                                                             │
│                                                               │
│ ~5-30k tokens, εξαρτάται από clinical complexity              │
└────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌────────────────────────────────────────────────────────────────┐
│ STEP 6: AI generation                                         │
│ ─────────────────────                                         │
│ plan_generation.generate_with_retry(model, prompt)            │
│   ↓ Gemini API call (με retry 3x)                            │
│   ↓ JSON parsing                                              │
│   ↓ Return: list[{Ημέρα, Γεύμα, Τρόφιμο, Ποσότητα_γρ,        │
│                   Θερμίδες, Πρωτεΐνη, Υδατάνθρακες, Λιπαρά}]│
└────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌────────────────────────────────────────────────────────────────┐
│ STEP 7: Plan storage                                          │
│ ─────────────────                                             │
│ st.session_state["weekly_plan"] = {                          │
│   "Δευτέρα":  DataFrame[ID, Γεύμα, Τρόφιμο, Ποσότητα_γρ,    │
│                          Θερμίδες, Πρωτεΐνη, ...],          │
│   "Τρίτη":    DataFrame[...],                                │
│   ...                                                        │
│ }                                                            │
└────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌────────────────────────────────────────────────────────────────┐
│ STEP 8: Render (preview στο UI + export)                      │
│ ────────────────────────────────                              │
│ • Pivot table: Ημέρα × Γεύμα                                 │
│ • Κάθε γραμμή τροφίμου: format_food_line() →                 │
│   "1 κεσεδάκι (200g) Γιαούρτι" αντί "Γιαούρτι 200g"          │
│ • Shopping list: aggregate_for_shopping() →                  │
│   "3 κεσεδάκια (600g)" για όλη την εβδομάδα                  │
│ • HTML export + PDF via browser print                        │
└────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌────────────────────────────────────────────────────────────────┐
│ STEP 9: Adherence tracking (μετά)                             │
│ ──────────────────────────                                    │
│ Πελάτης logs γεύματα → adherence.json                        │
│ score_day_compliance() → 0-100% συμμόρφωση                   │
│ ✓ Γραφήματα plotly, streak counter, badges                   │
└────────────────────────────────────────────────────────────────┘
```

---

## 4. Source of Truth ανά Datum

Κρίσιμο για port: **κάθε τιμή έχει ΜΟΝΟ μία πηγή αλήθειας**. Ορίζοντας ποια είναι, αποφεύγουμε bugs συγχρονισμού.

| Δεδομένο                | Source of Truth                              | Πού διαβάζεται                              | Πού γράφεται                          |
|-------------------------|----------------------------------------------|---------------------------------------------|---------------------------------------|
| Θρεπτικά τροφίμων       | `foods.xlsx`                                  | `food_db` DataFrame στο app.py              | `db_manager.render_full_db_editor`    |
| Πελάτες                 | `clients.json`                                | `clients_db` dict                           | Sidebar "Αποθήκευση Πελάτη"           |
| Συνταγές                | `recipes.json`                                | `recipes_db` dict                           | Tab "Μηχανή Συνταγών"                 |
| Εβδομαδιαίο πλάνο       | `st.session_state["weekly_plan"]`            | Παντού στο app.py                          | AI gen, manual edit, auto-scale       |
| Active παθήσεις         | `st.session_state["selected_conditions"]`    | `clinical_master.render_clinical_ui`        | UI multi-select                       |
| Στόχοι θερμίδων/macros  | `st.session_state["c_target_cals"]` κ.λπ.    | Όπου χτίζεται prompt                       | `calculator.render_*`                 |
| Brand config (UI)       | `brands.json`                                 | `brand_config` dict                         | Sidebar selectbox                     |
| Notes (presets)         | `notes.json`                                  | `notes_db` dict                             | Notes UI                              |
| Combos                  | `combos.json`                                 | `combos_db` dict                            | Manual edit tools                     |
| Adherence log           | `adherence.json`                              | `adherence_tracker.load_adherence_db`       | `adherence_tracker.save_adherence_db` |
| Μονάδες σερβιρίσματος   | `foods.xlsx` (3 νέες στήλες)                  | `serving_formatter.format_food_line`        | `serving_detector.annotate_db` (auto) |
| Clinical rules (text)   | `clinical_rules_*.py` (hardcoded dicts)       | `clinical_master.CLINICAL_RULES_MASTER`    | **N/A — read-only** (developer-edited)|

**Παρατήρηση:** Τα clinical rules **δεν αλλάζουν στο runtime**. Είναι hardcoded από κλινικό κριτήριο του διαιτολόγου. Αυτό σημαίνει ότι στη Ruby έκδοση μπορούν να γίνουν YAML/JSON για εύκολη επεξεργασία.

---

## 5. Module-by-Module Reference

### 5.1 `app.py` (1275 γραμμές) — Streamlit Orchestrator

**Ευθύνες:**
- Streamlit UI rendering
- Φόρτωση/αποθήκευση JSON files
- Σύνδεση Gemini API
- Coordination όλων των άλλων modules

**Κρίσιμες δομές:**

```python
FOOD_CATEGORIES = [
    "Πρωτεΐνες", "Λίπη", "Υδατάνθρακες", "Φρέσκα τρόφιμα (Λαχανικά/Φρούτα)",
    "Γαλακτοκομικά", "Βότανα & Μπαχαρικά", "Ελληνικά Πιάτα",
    "Σνακ & Ροφήματα", "Ροφήματα", "Αλκοολούχα",
    "Έτοιμα/Μαγειρευτά", "Συνταγές", "Άλλο"
]

DAYS = ["Δευτέρα", "Τρίτη", "Τετάρτη", "Πέμπτη",
        "Παρασκευή", "Σάββατο", "Κυριακή"]

ALL_MEALS = ["Πρωινό", "Δεκατιανό", "Μεσημεριανό", "Απογευματινό",
             "Βραδινό", "Προ-υπνικό σνακ", "Προ-προπονητικό", "Μετα-προπονητικό"]

COLS = ["ID", "Γεύμα", "Τρόφιμο", "Ποσότητα_γρ", "Θερμίδες",
        "Πρωτεΐνη", "Υδατάνθρακες", "Λιπαρά"]  # weekly_plan DataFrame schema
```

**Critical sections** (line refs με caveat — αλλάζουν):
- Lines ~460-470: constants
- Lines ~990-1010: `system_rules` (6 κανόνες AI prompt)
- Lines ~1015-1030: `base_prompt_context` construction
- Lines ~1050-1080: AI calls (Μία Ημέρα / 7 Ημερών / AI Γεύματος)
- Lines ~1095-1118: Plan preview rendering
- Lines ~1180-1210: Manual food add (unit-aware)
- Lines ~1225-1280: Manual row editor (unit-aware) + edge case για dtype
- Lines ~1234-1303: HTML/PDF export

---

### 5.2 `clinical_master.py` (349 γραμμές) — Clinical Rules Orchestrator

**Σκοπός:** Ενοποιεί 5 sub-modules σε μία API.

**Public API:**

```python
CLINICAL_RULES_MASTER: dict[str, str]      # 65 παθήσεις → clinical prompt text
CONTRADICTION_GUARDS_MASTER: dict[tuple, str]  # 16 ζεύγη → override rules
CONDITION_CATEGORIES: dict[str, list[str]]     # 10 κατηγορίες για UI

def get_clinical_rule(condition: str) -> str
def get_contradiction_guard(c1: str, c2: str) -> str
def build_clinical_prompt(conditions: list[str]) -> str
def render_clinical_ui() -> tuple[str, list[str]]  # Streamlit UI
```

**Contradiction guards — τι είναι:** Όταν 2 παθήσεις έχουν αντικρουόμενες οδηγίες, το guard κερδίζει.

Παράδειγμα: ΧΝΝ απαιτεί χαμηλό κάλιο (<300mg). Σακχαρώδης Διαβήτης συστήνει αυξημένη πρόσληψη οσπρίων (πλούσια σε K). Guard: "Σε CKD + Diabetes, η ΧΝΝ έχει προτεραιότητα — επίλεξε όσπρια ποικίλα ΟΧΙ καθημερινά".

**Domain knowledge:** Οι 65 παθήσεις είναι κλινικά πληροφορημένες με στόχους, επιτρεπόμενα/απαγορευμένα τρόφιμα, ποσοτικά όρια. Παράδειγμα κανόνα:

```python
"Χρόνια Νεφρική Νόσος Στάδιο 3-4": """
[ΚΛΙΝΙΚΕΣ ΟΔΗΓΙΕΣ — ΧΝΝ ΣΤΑΔΙΟ 3-4]

ΣΤΟΧΟΣ: Διατήρηση νεφρικής λειτουργίας, αποφυγή σώρευσης τοξινών.

ΠΡΩΤΕΪΝΗ: 0.6-0.8 g/kg/ημέρα (πολύ χαμηλή — διαφορετική από
γενικά πρωτόκολλα). Προτίμηση σε υψηλής βιολογικής αξίας:
αυγά, ψάρι, κοτόπουλο. Αποφυγή κόκκινου κρέατος και οσπρίων
(λόγω καλίου/φωσφόρου).

ΚΑΛΙΟ: Max 2000 mg/ημέρα. ΑΠΑΓΟΡΕΥΟΝΤΑΙ: μπανάνες, πατάτες,
ντομάτες, σπανάκι ώριμο, αποξηραμένα φρούτα, σοκολάτα, ξηροί
καρποί. ...
"""
```

---

### 5.3 `clinical_food_filter.py` (523 γραμμές) — Νumerical filtering

**Σκοπός:** Αφαιρεί τρόφιμα που παραβιάζουν συγκεκριμένα όρια.

**Public API:**

```python
BASELINE_LIMITS: dict  # configurable thresholds
def load_limits() -> dict
def filter_foods_by_conditions(food_db, conditions, limits) -> (DataFrame, dict)
def render_filter_report(report)  # Streamlit UI
def render_limits_editor()  # Streamlit UI για τα όρια
```

**Logic flow:**

```
food_db (637 rows)
   ↓
[apply hypertension rule] → εξαιρεί Na > 400mg
   ↓
[apply CKD rule] → εξαιρεί K > 300mg ΚΑΙ P > 200mg
   ↓
[apply diabetes rule] → εξαιρεί GI ≥ 70 + σάκχαρα > 15g
   ↓
[apply gout rule] → εξαιρεί πουρίνες > 100mg
   ↓
[apply dyslipidemia rule] → εξαιρεί κορεσμένα > 5g + χολ. > 100mg
   ↓
[apply NAFLD rule] → εξαιρεί κορεσμένα > 5g + σάκχαρα > 10g
   ↓
[apply pancreatitis rule] → εξαιρεί λιπαρά > 15g
   ↓
[apply celiac rule] → εξαιρεί gluten=Ναι ΚΑΙ Ίχνη
   ↓
[apply lactose rule] → εξαιρεί lactose > 0.5g
   ↓
filtered_db (n rows, n ≤ 637)
```

**Exemptions:** Κάθε rule δέχεται `exempt_cats` parameter. Π.χ. το saturated rule εξαιρεί `['Λίπη', 'Βότανα & Μπαχαρικά']` γιατί τα έλαια έχουν 100% λίπος ως-έχει.

**Critical fix (Dec 2025):** Παλαιότερα η lactose rule χρησιμοποιούσε string-matching (`'0' in val`). Αυτό αφήνει `'3.0'`, `'10.0'` κ.λπ. να περάσουν. Διορθώθηκε σε αριθμητική σύγκριση `value > 0.5`.

**Critical fix (Dec 2025):** Παλαιότερα η celiac rule κρατούσε τιμές `'Ίχνη'`. Κλινικά λάθος — κοιλιοκακικοί αντιδρούν σε ίχνη. Διορθώθηκε σε `_rule_gluten_celiac` που αποκλείει και 'Ναι' και 'Ίχνη'.

---

### 5.4 `smart_sample.py` (240 γραμμές) — Weighted sampling

**Σκοπός:** Όταν δεν υπάρχουν παθήσεις, στέλνει στο AI ~120 τρόφιμα αντί 637.

**Tier system:**

```python
TIER_1_KEYWORDS (×3.0): Καθημερινά — Κοτόπουλο Στήθος, Μήλο, Γιαούρτι, ...
TIER_3 (×1.0):           Default
TIER_4_KEYWORDS (×0.3):  Σπάνια — Αυγοτάραχο, Μυαλά, Λαγός Στιφάδο, ...
```

**Αποκλεισμένα by design:**
- Brand-named προϊόντα (ΦΑΓΕ, Lacta, Lay's...): μόνο manual selection
- `Βότανα & Μπαχαρικά`: δεν χρησιμοποιούνται ως κύρια
- `Αλκοολούχα`: ΠΟΤΕ μέσω AI, μόνο manual

**Algorithm:** Efraimidis-Spirakis (weighted random sampling without replacement).

**Seed strategy:**
```python
sample_seed = hash(f"{client_name}_{target_cals}_{int(time.time()//3600)}")
```
Σημαίνει: ίδιος πελάτης ίδια ώρα → ίδιο sample (consistency). Άλλη ώρα → νέο sample (variety).

---

### 5.5 `serving_formatter.py` (230 γραμμές) — Unit conversion

**Σκοπός:** Μετατρέπει γραμμάρια σε πρακτικές μονάδες (κεσεδάκι, φέτα, κουταλιά).

**Public API:**

```python
def grams_to_units(grams, unit_name, grams_per_unit, rounding_step=0.5) -> str
def format_food_line(food_name, grams, food_db) -> str  # "1 κεσεδάκι (200g) Γιαούρτι"
def aggregate_for_shopping(food_name, total_grams, food_db) -> str  # για εβδομαδιαία
def build_serving_hint_for_ai(food_db) -> str  # prompt rule για AI
```

**Greek pluralization map (excerpt):**
```python
plurals = {
    'κεσεδάκι':         'κεσεδάκια',
    'τεμάχιο':          'τεμάχια',
    'φέτα':             'φέτες',
    'μερίδα':           'μερίδες',
    'κουταλιά σούπας':  'κουταλιές σούπας',
    'μέτριο':           'μέτρια',
    'φιλέτο':           'φιλέτα',
    # ... 30+ μονάδες
}
```

**Fraction display:** 0.5 → '½', 0.25 → '¼', 1.5 → '1½'.

---

### 5.6 `serving_detector.py` (560 γραμμές) — Auto-detection

**Σκοπός:** Συμπληρώνει αυτόματα τις 3 νέες στήλες (`Μονάδα Σερβιρίσματος`, `Γραμμάρια ανά Μονάδα`, `Στρογγυλοποίηση`) βάσει 250+ keyword rules.

**Output:** 612/637 τρόφιμα (96%) αυτόματα. Τα 25 βότανα μένουν χωρίς μονάδα by design.

**Idempotent:** Διαβάζει υπάρχουσες τιμές, συμπληρώνει μόνο τα κενά. Ασφαλές να τρέξει ξανά μετά από manual edits.

---

### 5.7 `calculator.py` (372 γραμμές) — BMR / TDEE / Macros

**3 BMR formulas:**

```python
bmr_mifflin(weight, height, age, gender)  # default, most accurate
bmr_harris_benedict(weight, height, age, gender)  # legacy
bmr_katch_mcardle(weight, body_fat_pct)  # athletes only
```

**Macros calculation:**
- Πρωτεΐνη: g/kg × weight (default 1.6-2.0)
- Λιπαρά: % θερμίδων (default 30%)
- Υδατάνθρακες: το υπόλοιπο

**Activity multipliers:**
```python
{
    "Καθιστική (1.2)":   1.2,
    "Ελαφριά (1.375)":   1.375,
    "Μέτρια (1.55)":     1.55,
    "Υψηλή (1.725)":     1.725,
    "Πολύ υψηλή (1.9)":  1.9,
}
```

**Water target:** `35ml/kg + activity_bonus`

---

### 5.8 `plan_generation.py` (191 γραμμές) — AI plan creation

**Critical functions:**

```python
def generate_with_retry(model, prompt, max_attempts=3) -> tuple[list, dict]
def analyze_variety(weekly_plan, threshold=4) -> dict
def render_variety_report(weekly_plan)
def render_regenerate_day_ui(model, base_prompt_context, target_cals)
```

**Retry logic:** Αν το AI επιστρέψει σπασμένο JSON, ξαναπροσπαθεί 2 φορές με αυστηρότερο prompt: "ΣΗΜΑΝΤΙΚΟ: Επέστρεψε ΑΥΣΤΗΡΑ έγκυρο JSON Array".

**Variety analysis:** Μετρά πόσες φορές εμφανίζεται κάθε τρόφιμο στην εβδομάδα. Αν >4, alert στον διαιτολόγο.

---

### 5.9 `plan_migration.py` (520 γραμμές) — Import παλιών πλάνων

**Use case:** Ο διαιτολόγος έχει παλιά πλάνα σε PDF/εικόνα/text. Θέλει να τα φέρει στο σύστημα.

**Workflow:**
1. Upload PDF/εικόνα ή paste text
2. Gemini extracts structured data: `[{Ημέρα, Γεύμα, Τρόφιμο, Ποσότητα_γρ}, ...]`
3. Fuzzy match εξαγωγής με `food_db` (difflib SequenceMatcher, threshold 0.55)
4. Preview UI: τα matched τρόφιμα πράσινα, τα unmatched κόκκινα με dropdown για manual mapping
5. Save: είτε στο τρέχον πελάτη, είτε σαν template

**Fuzzy match priorities:**
1. Exact case-insensitive
2. Substring match (one contains other)
3. difflib closest match ≥ 0.55

---

### 5.10 `manual_edit_tools.py` (211 γραμμές) — Quality-of-life tools

```python
def render_copy_meal_ui(focus_day, focus_meal)  # αντιγραφή γεύματος σε άλλες ημέρες
def find_similar_foods(food_db, current, tolerance_pct=25, max_results=5)
def render_swap_suggestion(food_db, focus_day, row_id, current_food)  # similar by macros ±25%
def render_duplicate_day_ui()  # αντιγραφή ολόκληρης ημέρας
```

**Swap logic:** Βρίσκει τρόφιμα με παρόμοιες θερμίδες/macros (±25% by default) στην ίδια κατηγορία.

---

### 5.11 `auto_scale.py` (239 γραμμές) — Mathematical scaling

**Σκοπός:** Αλλάζει ποσότητες για να πετύχει νέο θερμιδικό στόχο **χωρίς AI call** (instant, €0).

```python
def scale_day_proportional(day_df, target_kcal) -> (DataFrame, info)
# Όλες οι ποσότητες × (target/current)

def scale_day_smart(day_df, target_kcal, target_p, target_c, target_f) -> (DataFrame, info)
# Πρωτεΐνες κλιμακώνονται για να πιάσουν τον στόχο πρωτεΐνης κ.λπ.
```

**⚠️ Critical bug to preserve in Ruby port:** Η `scale_day_proportional` κάνει cast `Ποσότητα_γρ` σε `int`. Αυτό σπάει στη Ruby αν χρησιμοποιείς integer columns. **Σωστή υλοποίηση: float παντού**, format στρογγυλοποιημένο μόνο για display.

---

### 5.12 `db_manager.py` (329 γραμμές) — DB editor + CSV import

```python
def categorize_columns(df) -> {core, macro, clinical, other}
def find_duplicates(df, threshold=0.85) -> list[(name1, name2, score)]
def validate_food_row(row) -> list[str]  # error messages
def render_full_db_editor(food_db, db_file, food_categories)  # tabbed UI
def render_csv_import_ui(food_db, db_file)  # bulk import με preview
```

**Validation rules (validate_food_row):**
- Θερμίδες > 0
- Πρωτεΐνη + Υδατάνθρακες + Λιπαρά consistent με Θερμίδες (±15%)
- Κατηγορία ∈ FOOD_CATEGORIES
- Όλα τα numeric ≥ 0

---

### 5.13 `adherence_tracker.py` (473 γραμμές) — Compliance tracking

**Data structure (adherence.json):**

```json
{
  "Πελάτης Α": {
    "2025-12-09": {
      "Πρωινό":     [{"Τρόφιμο": "Γιαούρτι", "Ποσότητα_γρ": 200}],
      "Μεσημεριανό": [...]
    },
    "2025-12-10": {...}
  }
}
```

**Scoring:**
- `score_meal_compliance`: % εύρεσης planned τροφίμων στα logged
- `score_day_compliance`: μέσος όρος όλων των γευμάτων
- `calc_logging_stats`: total planned vs logged + streak

**Streak counter:** Διαδοχικές ημέρες με τουλάχιστον 1 logged γεύμα.

---

## 6. Session State — Streamlit specifics

Όλα τα ζωντανά (in-memory) δεδομένα ζουν σε `st.session_state`. Στη Ruby έκδοση **πρέπει** να σχεδιαστεί ισοδύναμο: είτε Rails session, είτε Hotwire-Turbo state, είτε explicit DB πίνακας `user_session_state`.

### Critical session_state keys

| Key                           | Type                          | Lifecycle                       |
|-------------------------------|-------------------------------|---------------------------------|
| `weekly_plan`                 | `dict[str, DataFrame]`        | AI gen → user edit → export    |
| `selected_conditions`         | `list[str]`                   | UI multi-select, για prompt    |
| `c_name`, `c_weight`, ...     | various                       | Sidebar — διαρκούν session     |
| `c_target_cals`               | int                           | Auto-recalculated από calculator|
| `current_recipe_items`        | `list[dict]`                  | Recipe builder buffer          |
| `clients_db`                  | `dict`                        | Cached from clients.json       |
| `recipes_db`                  | `dict`                        | Cached from recipes.json       |
| `food_db_changed`             | bool                          | Trigger save στο xlsx          |

### Re-run discipline

Streamlit κάνει re-run όλο το script σε κάθε user interaction. Αυτό σημαίνει:
- **Όλα τα expensive operations πρέπει να είναι cached** (`@st.cache_data`)
- **Mutations στο session_state πρέπει να γίνονται προ του re-run** (πριν `st.rerun()`)
- **Conditional renders** εξαρτώνται από τα session_state values

Στη Ruby/Rails αυτό αντιστοιχεί σε:
- Turbo Stream updates μετά από POST
- Stimulus controllers για client-side state που δεν χρειάζεται server
- Background jobs (Sidekiq) για το AI call (αφού παίρνει 5-30 δευτερόλεπτα)

---

## 7. File-based Persistence

### foods.xlsx (637 rows × 35 cols)

Schema αναλυτικό στο `PORT_TO_RUBY.md`. Παράδειγμα γραμμής:

```
Κατηγορία:                Γαλακτοκομικά
Τρόφιμο:                  Γιαούρτι Στραγγιστό Πλήρες 10%
Θερμίδες (kcal):          133
Πρωτεΐνη (g):             9
Υδατάνθρακες (g):         4
Σάκχαρα (g):              4
Φυτικές Ίνες (g):         0
Λιπαρά (g):               10
Κορεσμένα (g):            6.5
Ω3 (g):                   0.1
Ω6 (g):                   0.25
Ω9 (g):                   2.8
Νάτριο (mg):              36
Κάλιο (mg):               141
Ασβέστιο (mg):            100
Σίδηρος (mg):             0.04
Μορφή:                    ως-έχει
Μαγνήσιο (mg):            11
Φώσφορος (mg):            135
Βιταμίνη D (μg):          0.1
Βιταμίνη B12 (μg):        0.5
Φυλλικό (μg):             7
Βιταμίνη K (μg):          0.3
Χοληστερόλη (mg):         28
Γλυκαιμικός Δείκτης:      11
Γλυκαιμικό Φορτίο:        0
Πουρίνες (mg):            0
FODMAP:                   Moderate
Γλουτένη:                 Όχι
Λακτόζη (g):              3.5
Καφεΐνη (mg):             0
Ισταμίνη:                 Moderate
Μονάδα Σερβιρίσματος:     κεσεδάκι
Γραμμάρια ανά Μονάδα:     200
Στρογγυλοποίηση:          0.5
```

### JSON Files

```
clients.json     → Πελάτες με όλες τις παραμέτρους + saved conditions
recipes.json     → User-defined συνταγές
brands.json      → UI themes (primary/secondary color + logo)
notes.json       → Preset σημειώσεις για export
combos.json      → Συνηθισμένοι συνδυασμοί τροφίμων (quick-add)
adherence.json   → Compliance tracking (μεγάλο, μεγαλώνει με χρόνο)
```

---

## 8. Critical Code Paths

### 8.1 AI Plan Generation Flow

```
User clicks "🤖 7 Ημερών" button
        │
        ├─ app.py:1064-1080
        ▼
clinical_master.build_clinical_prompt(active_conditions)
        │  → returns clinical_block string (rules + guards)
        ▼
clinical_food_filter.filter_foods_by_conditions(food_db, active_conditions, limits)
        │  → returns filtered_db (DataFrame), report (dict)
        ▼
IF active_conditions:
    ai_db = filtered_db                          # ολόκληρη φιλτραρισμένη
ELSE:
    ai_db = smart_sample.smart_sample_db(filtered_db, seed=...)  # ~120
        ▼
filtered_db_text = ai_db.to_string(index=False)
        ▼
base_prompt_context = (
    f"Πελάτης: ..., {target_cals}kcal\n"
    f"{clinical_block}\n"
    f"{system_rules}\n"          # 6 κανόνες AI
    f"ΣΗΜΕΙΩΣΗ: ...\n"
    f"ΟΔΗΓΙΕΣ: {extra_global_prompt}\n"
    f"ΒΑΣΗ: {filtered_db_text}"
)
        ▼
plan_generation.generate_with_retry(plan_model, base_prompt_context + week_specific_prompt)
        │  → 1-3 Gemini calls, retry σε JSON errors
        ▼
parsed_list = [{Ημέρα:..., Γεύμα:..., ...}, ...]
        ▼
Conversion to weekly_plan dict[str, DataFrame]:
    for entry in parsed_list:
        day_df = weekly_plan[entry['Ημέρα']]
        day_df = day_df.append(entry + ID:uuid4())
    st.session_state["weekly_plan"] = weekly_plan
        ▼
st.rerun() → UI refreshes με νέο πλάνο
```

### 8.2 Manual Edit Flow (unit-aware)

```
User clicks +/- σε ποσότητα τροφίμου στο plan editor
        │
        ▼
app.py:1228-1252 (unit-aware logic):
    Lookup food in food_db → get unit_name, grams_per_unit, step
    IF unit_name:
        current_units = current_grams / grams_per_unit
        new_units = st.number_input(step=step_unit)
        new_grams = new_units * grams_per_unit
    ELSE:
        new_grams = st.number_input(step=10)
        ▼
IF changed:
    Force columns to float64 (avoid int64 cast bug!)
    Update weekly_plan[day].loc[idx, 'Ποσότητα_γρ'] = new_grams
    Recompute Θερμίδες, Πρωτεΐνη, Υδατάνθρακες, Λιπαρά (× ratio)
    st.rerun()
```

### 8.3 Export Flow

```
User clicks "📥 Εξαγωγή"
        │
        ▼
app.py:1234-1303
        ▼
Concat all_days_list → fw (DataFrame)
        ▼
fw['Στοιχείο'] = fw.apply(format_food_line, axis=1)
    # ή "1 κεσεδάκι (200g) Γιαούρτι" ή "Κοτόπουλο (150g)"
        ▼
pivot fw → ημέρα × γεύμα matrix
        ▼
groupby('Τρόφιμο').sum() → εβδομαδιαία ποσότητα ανά τρόφιμο
        ▼
shopping_html via aggregate_for_shopping(food, total_g, food_db)
    # "3 κεσεδάκια (600g)" για ψώνια
        ▼
Συναρμολόγηση HTML template (inline CSS + branding)
        ▼
st.components.v1.html(html_string) → εμφάνιση
User uses browser "Print to PDF"
```

---

## 9. Known Quirks & Lessons Learned

### 9.1 Lactose categorical bug (DEC 2025 — fixed)

```python
# WRONG (old):
keep_keywords = ['όχι', 'οχι', 'no', 'ίχνη', 'free', '-', '0']
keep = values.apply(lambda v: any(k in v for k in keep_keywords))
# Problem: '3.0' contains '0' → KEPT (wrong!)

# CORRECT (new):
values_num = pd.to_numeric(values, errors='coerce')
keep = ~(values_num > 0.5)
```

**Ruby port:** Χρησιμοποίησε αριθμητικές συγκρίσεις για αριθμητικές στήλες. Ποτέ string matching.

### 9.2 Celiac 'Ίχνη' = unsafe (DEC 2025 — fixed)

Παλιά: 'Ίχνη' γλουτένης θεωρούνταν OK για κοιλιοκακικούς. Αλλά κλινικά, ίχνη γλουτένης προκαλούν αντίδραση. Διορθώθηκε.

### 9.3 Int64 column cast (DEC 2025 — fixed, αλλά υπάρχει σε άλλα modules)

```python
# auto_scale.py:39 (ακόμα προβληματικό):
scaled[col] = scaled[col].round().astype(int)   # ← BAD

# manual editor (διορθώθηκε):
if df['Ποσότητα_γρ'].dtype != 'float64':
    df['Ποσότητα_γρ'] = df['Ποσότητα_γρ'].astype(float)
```

**Συμβαίνει όταν:** Πελάτης κάνει auto-scale (column → int) και μετά manual edit με step 0.5.

**Ruby port:** Όλες οι ποσότητες ως `BigDecimal` ή `Float`. Format-only-on-display.

### 9.4 Smart sample variance όχι μεγαλύτερη του ωραίου

Το seed βασίζεται σε `time.time()//3600` (ωριαία). Αυτό σημαίνει: αν ο διαιτολόγος γεννήσει 2 πλάνα στην ίδια ώρα για ίδιο πελάτη, **παίρνει το ίδιο sample**. Σκόπιμο: variety μεταξύ πλάνων, consistency σε αλληλεπαναλήψεις του ίδιου try.

### 9.5 Brand-named προϊόντα στη βάση αλλά όχι στο AI

Τα `ΦΑΓΕ Total 0%`, `Lacta`, `Lay's` υπάρχουν στη βάση για manual selection. Αλλά **`smart_sample.py` τα φιλτράρει εκτός** του sample. Αυτό είναι by design — το AI δεν πρέπει να προτείνει συγκεκριμένο brand.

### 9.6 Streamlit re-run waste

Κάθε user interaction → re-run όλο το script (συμπεριλαμβανομένων expensive operations). Mitigated με:
- `@st.cache_data` σε read_excel calls
- Lazy clinical filtering (γίνεται μόνο όταν χρειάζεται)
- `st.session_state` checks πριν τα expensive recomputes

**Στη Ruby/Rails αυτό λύνεται με Turbo Streams (partial updates).**

### 9.7 Multi-language UI hard-coded

Όλα τα labels είναι ελληνικά hardcoded strings. Δεν υπάρχει i18n. **Στη Ruby έκδοση πρέπει να μπει I18n από την αρχή** για future-proofing.

### 9.8 Single-file XLSX as DB

Όλη η βάση τροφίμων είναι ένα xlsx. **Δεν υποστηρίζει concurrent edits.** Αν 2 instances τρέξουν ταυτόχρονα, race condition.

**Ruby migration:** Πρέπει να γίνει SQLite ή PostgreSQL. ActiveRecord model με `Food` class.

### 9.9 Gemini-specific JSON quirks

Το Gemini μερικές φορές επιστρέφει JSON με ```json fences ή markdown comments. Το `clean_json_response()` τα κόβει. **Σε port σε άλλο LLM provider, μπορεί να μην χρειάζεται αυτό.**

### 9.10 PDF export = browser print

Δεν υπάρχει server-side PDF generation. Ο διαιτολόγος βλέπει HTML και κάνει Ctrl+P. Αυτό σημαίνει: **το HTML πρέπει να έχει `@media print` CSS** για να βγαίνει καλά. **Ruby/Rails:** χρησιμοποίησε WickedPDF ή Grover για server-side PDF αν θες αποθήκευση.

---

## Επόμενα βήματα για port

Δες `PORT_TO_RUBY.md` για:
- ActiveRecord schemas (Food, Client, Recipe, MealPlan, AdherenceLog)
- Mapping pandas → Ruby
- AI integration patterns (Sidekiq background jobs)
- Streamlit → Rails+Turbo mapping
- Λίστα bugs που **δεν** πρέπει να ξαναγίνουν
