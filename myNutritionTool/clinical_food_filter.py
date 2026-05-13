# =============================================================================
# CLINICAL_FOOD_FILTER.PY  v2.0
# Pre-AI Deterministic Food Database Filter
# =============================================================================
# Φιλτράρει τη βάση τροφίμων ΠΡΙΝ σταλεί στο AI, βάσει επιλεγμένων παθήσεων.
#
# v2 NEW:
#   - BASELINE_LIMITS: όλα τα κλινικά όρια ως παράμετροι
#   - load_limits() / save_limits() / reset_limits(): persistence σε JSON
#   - render_limits_editor(): Streamlit UI για επεξεργασία από τον διαιτολόγο
#   - Exempt categories (π.χ. Λίπη εξαιρούνται από saturated rule)
#
# Χρήση στο app.py:
#   from clinical_food_filter import (
#       filter_foods_by_conditions,
#       render_filter_report,
#       render_limits_editor,
#       load_limits,
#   )
# =============================================================================

import os
import json
import pandas as pd


# =============================================================================
# BASELINE CLINICAL LIMITS — defaults βάσει διεθνών κλινικών guidelines
# =============================================================================

BASELINE_LIMITS: dict = {
    # ── Νάτριο (mg/100g) ──────────────────────────────────────────
    "sodium_general":              400,   # Υπέρταση
    "sodium_heart_failure":        300,   # Καρδιακή Ανεπάρκεια
    "sodium_ckd":                  400,   # ΧΝΝ

    # ── Κάλιο (mg/100g) — μόνο σε ΧΝΝ Στάδιο 3+ ─────────────────
    "potassium_ckd":               300,

    # ── Φώσφορος (mg/100g) — ΧΝΝ ────────────────────────────────
    "phosphorus_ckd":              200,

    # ── Γλυκαιμικός Δείκτης ──────────────────────────────────────
    "gi_diabetes":                 70,

    # ── Σάκχαρα (g/100g) — secondary rule για διαβήτη/NAFLD ─────
    # Για τρόφιμα με '-' GI (χωρίς GI τιμή) που έχουν υψηλά σάκχαρα
    "sugars_diabetes":             15.0,  # Sprite/Fanta/Nutella/γλυκά → αποκλείονται

    # ── Πουρίνες (mg/100g) — Ουρική Αρθρίτιδα ──────────────────
    "purines_gout":                100,

    # ── Κορεσμένα Λιπαρά (g/100g) ───────────────────────────────
    "saturated_dyslipidemia":      5.0,
    "saturated_nafld":             5.0,

    # ── Χοληστερόλη (mg/100g) ────────────────────────────────────
    "cholesterol_dyslipidemia":    100,

    # ── Συνολικά Λιπαρά (g/100g) ────────────────────────────────
    "total_fat_pancreatitis":      15.0,

    # ── Σάκχαρα (g/100g) — NAFLD ─────────────────────────────────
    "sugars_nafld":                10.0,

    # ── Λακτόζη (g/100g) — threshold για δυσανεξία ───────────────
    # 0.5g/100g = κλινικά ανεκτό για τους περισσότερους δυσανεκτικούς
    "lactose_threshold":           0.5,

    # ── ΕΞΑΙΡΕΣΕΙΣ ΚΑΤΗΓΟΡΙΩΝ ────────────────────────────────────
    # (κατηγορίες που εξαιρούνται από συγκεκριμένα rules)
    # Προστέθηκαν: 'Βότανα & Μπαχαρικά' (per-100g values misleading, χρησιμοποιούνται σε g)
    # και 'Ελληνικά Πιάτα' για κορεσμένα (μικτά πιάτα, όχι καθαρά λίπη)
    "exempt_saturated":           ["Λίπη", "Βότανα & Μπαχαρικά"],
    "exempt_total_fat":           ["Λίπη", "Βότανα & Μπαχαρικά"],
    "exempt_cholesterol":         [],
    # Για ΧΝΝ: βότανα & μπαχαρικά εξαιρούνται (χρησιμοποιούνται σε μικρές ποσότητες)
    "exempt_ckd_potassium":       ["Βότανα & Μπαχαρικά"],
    "exempt_ckd_phosphorus":      ["Βότανα & Μπαχαρικά"],
}


LIMITS_FILE = "clinical_limits.json"


# =============================================================================
# PERSISTENCE
# =============================================================================

def load_limits() -> dict:
    """Φορτώνει custom limits από JSON. Αν δεν υπάρχει, επιστρέφει baseline."""
    if os.path.exists(LIMITS_FILE):
        try:
            with open(LIMITS_FILE, "r", encoding="utf-8") as f:
                custom = json.load(f)
            return {**BASELINE_LIMITS, **custom}
        except Exception:
            return dict(BASELINE_LIMITS)
    return dict(BASELINE_LIMITS)


def save_limits(limits: dict) -> None:
    """Αποθηκεύει custom limits σε JSON (μόνο τα keys που διαφέρουν από baseline)."""
    diff = {k: v for k, v in limits.items() if BASELINE_LIMITS.get(k) != v}
    with open(LIMITS_FILE, "w", encoding="utf-8") as f:
        json.dump(diff, f, ensure_ascii=False, indent=2)


def reset_limits() -> None:
    """Reset to baseline — διαγράφει το JSON file."""
    if os.path.exists(LIMITS_FILE):
        os.remove(LIMITS_FILE)


# =============================================================================
# COLUMN RESOLVER & HELPERS
# =============================================================================

def _find_col(df: pd.DataFrame, *patterns: str) -> str | None:
    for col in df.columns:
        col_lower = str(col).lower().strip()
        for pat in patterns:
            if pat.lower() in col_lower:
                return col
    return None


def _to_num(series: pd.Series) -> pd.Series:
    return pd.to_numeric(
        series.astype(str).str.replace(',', '.').str.strip(),
        errors='coerce'
    )


def _str_lower(series: pd.Series) -> pd.Series:
    return series.astype(str).str.lower().str.strip()


def _has_condition(conditions: list[str], *keywords: str) -> bool:
    text = " | ".join(c.lower() for c in conditions)
    return any(kw.lower() in text for kw in keywords)


def _category_exempt_mask(df: pd.DataFrame, exempt_cats: list[str]) -> pd.Series:
    """Mask των τροφίμων που ΑΝΗΚΟΥΝ σε εξαιρούμενες κατηγορίες."""
    if not exempt_cats or 'Κατηγορία' not in df.columns:
        return pd.Series([False] * len(df), index=df.index)
    cat_lower = df['Κατηγορία'].astype(str).str.lower().str.strip()
    mask = pd.Series([False] * len(df), index=df.index)
    for ec in exempt_cats:
        mask |= cat_lower.str.contains(ec.lower(), na=False)
    return mask


# =============================================================================
# FILTER RULES
# =============================================================================

def _rule_low_fodmap(df, col):
    if col is None:
        return None
    excluded = _str_lower(df[col]).isin(['high', 'υψηλό', 'υψηλο'])
    return ~excluded, "High FODMAP"


def _rule_max_value(df, col, limit, label, exempt_cats=None):
    """Generic rule: αποκλεισμός όσων έχουν τιμή > limit, με προαιρετικές εξαιρέσεις."""
    if col is None:
        return None
    values = _to_num(df[col])
    excluded = values > limit
    if exempt_cats:
        excluded &= ~_category_exempt_mask(df, exempt_cats)
    return ~excluded, label


def _rule_min_threshold(df, col, threshold, label):
    """Generic rule: αποκλεισμός όσων έχουν τιμή >= threshold (π.χ. GI)."""
    if col is None:
        return None
    values = _to_num(df[col])
    excluded = values >= threshold
    return ~excluded, label


def _rule_categorical_no(df, col, label):
    """Generic rule: κρατάμε μόνο όσα έχουν 'Όχι' / 'No' / κενό.
    ⚠️ Χρησιμοποιείται ΜΟΝΟ για categorical στήλες (Γλουτένη, FODMAP).
    ΜΗΝ χρησιμοποιείς για numeric στήλες (Λακτόζη) — χρησιμοποίησε _rule_lactose.
    """
    if col is None:
        return None
    values = _str_lower(df[col])
    # 'Ίχνη' ΔΕΝ είναι safe για κοιλιοκάκη — εξαιρείται σκόπιμα
    keep_keywords = ['όχι', 'οχι', 'no', 'free', '-']
    keep = values.apply(
        lambda v: any(k == v or (k == '-' and v == '-') for k in keep_keywords)
                  or v in ['nan', '']
                  or (v == '0')
    )
    return keep, label


def _rule_gluten_celiac(df, col):
    """Αυστηρός αποκλεισμός γλουτένης για κοιλιοκάκη.
    Αποκλείει 'Ναι' ΚΑΙ 'Ίχνη' (celiac patients react to traces).
    """
    if col is None:
        return None
    values = _str_lower(df[col])
    # Κρατάμε ΜΟΝΟ: 'όχι' / '-' / κενό
    keep = values.apply(
        lambda v: v in ['όχι', 'οχι', 'no', 'free', '-', 'nan', '']
    )
    return keep, "Περιέχει γλουτένη (συμπεριλαμβάνει Ίχνη)"


def _rule_lactose(df, col, threshold: float = 0.5):
    """Αποκλεισμός βάσει ΑΡΙΘΜΗΤΙΚΗΣ τιμής λακτόζης (g/100g).
    Threshold: 0.5g (κλινικά ανεκτό για τους περισσότερους δυσανεκτικούς).
    Αποφεύγει το categorical bug του '0' μέσα σε '3.0', '10.0', κ.λπ.
    """
    if col is None:
        return None
    values = _to_num(df[col])
    # NaN (π.χ. τρόφιμα χωρίς γαλακτοκομικά που έχουν '-') → kept
    excluded = values > threshold
    return ~excluded, f"Λακτόζη > {threshold}g/100g"


# =============================================================================
# CORE FILTER FUNCTION
# =============================================================================

def filter_foods_by_conditions(
    food_db: pd.DataFrame,
    conditions: list[str],
    limits: dict | None = None,
    verbose: bool = False,
) -> tuple[pd.DataFrame, dict]:
    """
    Φιλτράρει τη βάση τροφίμων βάσει επιλεγμένων παθήσεων.

    Args:
        food_db:    Η πλήρης βάση τροφίμων.
        conditions: Λίστα ενεργών παθήσεων.
        limits:     Custom limits dict (αν None, χρησιμοποιεί load_limits()).
        verbose:    Αν True, εκτυπώνει progress.

    Returns:
        (filtered_db, report)
    """
    if food_db is None or food_db.empty:
        return food_db, {
            'total_initial': 0, 'total_kept': 0, 'total_excluded': 0,
            'rules_applied': [], 'exclusions_by_rule': {}, 'sample_excluded': {},
            'columns_resolved': {}, 'columns_missing': []
        }

    if limits is None:
        limits = load_limits()

    df = food_db.copy()
    initial_count = len(df)
    food_col = _find_col(df, 'τρόφιμο', 'τροφιμο', 'name', 'όνομα', 'ονομα')

    cols = {
        'sodium':      _find_col(df, 'νάτριο', 'νατριο', 'sodium', 'na ', 'na('),
        'potassium':   _find_col(df, 'κάλιο', 'καλιο', 'potassium', 'k '),
        'phosphorus':  _find_col(df, 'φώσφορ', 'φωσφορ', 'phosph'),
        'gi':          _find_col(df, 'γλυκαιμικός δ', 'γλυκαιμικος δ', 'gi', 'glycemic ind'),
        'purines':     _find_col(df, 'πουρίν', 'πουριν', 'purin'),
        'fodmap':      _find_col(df, 'fodmap'),
        'gluten':      _find_col(df, 'γλουτέν', 'γλουτεν', 'gluten'),
        'lactose':     _find_col(df, 'λακτόζ', 'λακτοζ', 'lactose'),
        'saturated':   _find_col(df, 'κορεσμέν', 'κορεσμεν', 'saturated', 'sat fat'),
        'cholesterol': _find_col(df, 'χοληστερ', 'cholesterol'),
        'total_fat':   _find_col(df, 'λιπαρά', 'λιπαρα', 'fat'),
        'caffeine':    _find_col(df, 'καφεΐν', 'καφειν', 'caffein'),
        'sugars':      _find_col(df, 'σάκχαρ', 'σακχαρ', 'sugar'),
    }

    rules_to_apply: list[tuple] = []

    # === Rule selection βάσει παθήσεων ===

    if _has_condition(conditions, 'IBS', 'Ευερέθιστ', 'SIBO', 'FODMAP'):
        r = _rule_low_fodmap(df, cols['fodmap'])
        if r: rules_to_apply.append(('IBS / Low FODMAP', r))

    # ΧΝΝ — αυστηρότερο, παίρνει προτεραιότητα έναντι Υπέρτασης
    if _has_condition(conditions, 'ΧΝΝ', 'Νεφρικ', 'νεφρικ', 'kidney', 'renal'):
        r = _rule_max_value(df, cols['sodium'], limits['sodium_ckd'],
                            f"Νάτριο > {limits['sodium_ckd']}mg/100g")
        if r: rules_to_apply.append(('ΧΝΝ — Νάτριο', r))
        # Βότανα & Μπαχαρικά εξαιρούνται: χρησιμοποιούνται σε 1-5g, όχι 100g
        r = _rule_max_value(df, cols['potassium'], limits['potassium_ckd'],
                            f"Κάλιο > {limits['potassium_ckd']}mg/100g",
                            exempt_cats=limits.get('exempt_ckd_potassium', ['Βότανα & Μπαχαρικά']))
        if r: rules_to_apply.append(('ΧΝΝ — Κάλιο', r))
        r = _rule_max_value(df, cols['phosphorus'], limits['phosphorus_ckd'],
                            f"Φώσφορος > {limits['phosphorus_ckd']}mg/100g",
                            exempt_cats=limits.get('exempt_ckd_phosphorus', ['Βότανα & Μπαχαρικά']))
        if r: rules_to_apply.append(('ΧΝΝ — Φώσφορος', r))

    elif _has_condition(conditions, 'Υπέρταση', 'υπερταση', 'DASH', 'Hypertens'):
        r = _rule_max_value(df, cols['sodium'], limits['sodium_general'],
                            f"Νάτριο > {limits['sodium_general']}mg/100g")
        if r: rules_to_apply.append(('Υπέρταση — Νάτριο', r))

    if _has_condition(conditions, 'Καρδιακή Ανεπάρκεια', 'καρδιακη ανεπαρκεια', 'heart fail'):
        r = _rule_max_value(df, cols['sodium'], limits['sodium_heart_failure'],
                            f"Νάτριο > {limits['sodium_heart_failure']}mg/100g")
        if r: rules_to_apply.append(('Καρδιακή Ανεπάρκεια — Νάτριο', r))

    if _has_condition(conditions, 'Διαβήτ', 'διαβητ', 'Diabetes', 'Ινσουλινο',
                       'Πολυκυστικ', 'PCOS'):
        r = _rule_min_threshold(df, cols['gi'], limits['gi_diabetes'],
                                 f"Γλυκαιμικός Δείκτης ≥ {limits['gi_diabetes']}")
        if r: rules_to_apply.append(('Διαβήτης / PCOS — Low GI', r))
        # Secondary rule: αποκλεισμός υψηλόσακχαρων τροφίμων χωρίς GI ('-')
        # Πιάνει: Sprite, Fanta, Red Bull, Nutella, ελληνικά γλυκά κ.λπ.
        r = _rule_max_value(df, cols['sugars'], limits.get('sugars_diabetes', 15.0),
                            f"Σάκχαρα > {limits.get('sugars_diabetes', 15.0)}g/100g (χωρίς GI)",
                            exempt_cats=['Φρέσκα τρόφιμα (Λαχανικά/Φρούτα)',
                                         'Βότανα & Μπαχαρικά'])
        if r: rules_to_apply.append(('Διαβήτης / PCOS — High Sugar (no GI)', r))

    if _has_condition(conditions, 'Ποδάγρα', 'ποδαγρα', 'Ουρικ', 'ουρικ', 'Gout'):
        r = _rule_max_value(df, cols['purines'], limits['purines_gout'],
                            f"Πουρίνες > {limits['purines_gout']}mg/100g")
        if r: rules_to_apply.append(('Ουρική Αρθρίτιδα — Πουρίνες', r))

    if _has_condition(conditions, 'Κοιλιοκάκη', 'κοιλιοκακη', 'Celiac',
                       'Δυσανεξία στη γλουτέν', 'Gluten'):
        # Αυστηρός κανόνας: αποκλείει και 'Ίχνη' (clinically required for celiac)
        r = _rule_gluten_celiac(df, cols['gluten'])
        if r: rules_to_apply.append(('Κοιλιοκάκη — No Gluten (συμπ. Ίχνη)', r))

    if _has_condition(conditions, 'Λακτόζ', 'λακτοζ', 'Lactose'):
        # Numeric rule: αποφεύγει το '0 in 3.0' bug. Threshold 0.5g (κλινικά ανεκτό).
        r = _rule_lactose(df, cols['lactose'], threshold=limits.get('lactose_threshold', 0.5))
        if r: rules_to_apply.append(('Δυσανεξία Λακτόζης — Numeric', r))

    # Δυσλιπιδαιμία — εξαιρεί κατηγορία "Λίπη"
    if _has_condition(conditions, 'Δυσλιπιδαιμ', 'δυσλιπιδαιμ', 'Χοληστερολ',
                       'χοληστερολ', 'Cholesterol', 'Dyslipid'):
        r = _rule_max_value(df, cols['saturated'], limits['saturated_dyslipidemia'],
                            f"Κορεσμένα > {limits['saturated_dyslipidemia']}g/100g",
                            exempt_cats=limits.get('exempt_saturated', []))
        if r: rules_to_apply.append(('Δυσλιπιδαιμία — Κορεσμένα', r))
        r = _rule_max_value(df, cols['cholesterol'], limits['cholesterol_dyslipidemia'],
                            f"Χοληστερόλη > {limits['cholesterol_dyslipidemia']}mg/100g",
                            exempt_cats=limits.get('exempt_cholesterol', []))
        if r: rules_to_apply.append(('Δυσλιπιδαιμία — Χοληστερόλη', r))

    if _has_condition(conditions, 'Παγκρεατίτιδα', 'παγκρεατιτιδα',
                       'Χολολιθίαση', 'χολολιθιαση', 'Pancreat', 'Gallbladder'):
        r = _rule_max_value(df, cols['total_fat'], limits['total_fat_pancreatitis'],
                            f"Λιπαρά > {limits['total_fat_pancreatitis']}g/100g",
                            exempt_cats=limits.get('exempt_total_fat', []))
        if r: rules_to_apply.append(('Παγκρεατίτιδα — Συνολικά Λιπαρά', r))

    if _has_condition(conditions, 'NAFLD', 'Λιπώδες', 'λιπωδες', 'Στεάτωση',
                       'στεατωση', 'Fatty liver'):
        r = _rule_max_value(df, cols['sugars'], limits['sugars_nafld'],
                            f"Σάκχαρα > {limits['sugars_nafld']}g/100g")
        if r: rules_to_apply.append(('NAFLD — Σάκχαρα', r))
        r = _rule_max_value(df, cols['saturated'], limits['saturated_nafld'],
                            f"Κορεσμένα > {limits['saturated_nafld']}g/100g",
                            exempt_cats=limits.get('exempt_saturated', []))
        if r: rules_to_apply.append(('NAFLD — Κορεσμένα', r))

    if _has_condition(conditions, 'Κύηση', 'κυηση', 'Εγκυμοσύν', 'εγκυμοσυν',
                       'Θηλασμός', 'θηλασμος', 'Pregnan', 'Lactat'):
        r = _rule_categorical_no(df, cols['caffeine'], "Περιέχει καφεΐνη")
        if r: rules_to_apply.append(('Κύηση / Θηλασμός — No Caffeine', r))

    # === Εφαρμογή rules ===
    final_mask = pd.Series([True] * len(df), index=df.index)
    exclusions_by_rule: dict = {}
    sample_excluded: dict = {}

    for rule_name, (keep_mask, reason) in rules_to_apply:
        excluded_mask = ~keep_mask & final_mask
        excluded_count = int(excluded_mask.sum())
        if excluded_count > 0:
            exclusions_by_rule[rule_name] = excluded_count
            if food_col:
                sample = df.loc[excluded_mask, food_col].head(5).tolist()
                sample_excluded[rule_name] = sample
        final_mask &= keep_mask

        if verbose:
            print(f"  [{rule_name}] -{excluded_count} τρόφιμα ({reason})")

    filtered_db = df[final_mask].reset_index(drop=True)

    report = {
        'total_initial':       initial_count,
        'total_kept':          len(filtered_db),
        'total_excluded':      initial_count - len(filtered_db),
        'rules_applied':       [name for name, _ in rules_to_apply],
        'exclusions_by_rule':  exclusions_by_rule,
        'sample_excluded':     sample_excluded,
        'columns_resolved':    {k: v for k, v in cols.items() if v is not None},
        'columns_missing':     [k for k, v in cols.items() if v is None],
        'limits_used':         limits,
    }

    return filtered_db, report


# =============================================================================
# UI HELPERS για Streamlit
# =============================================================================

def render_filter_report(report: dict) -> None:
    """Εμφανίζει το report σε ωραία μορφή στο Streamlit."""
    import streamlit as st

    if not report['rules_applied']:
        st.info("ℹ️ Δεν εφαρμόστηκε κανένα κλινικό φίλτρο.")
        return

    excluded_pct = (report['total_excluded'] / report['total_initial'] * 100) \
                    if report['total_initial'] > 0 else 0

    c1, c2, c3 = st.columns(3)
    c1.metric("Αρχικά Τρόφιμα", report['total_initial'])
    c2.metric("Μετά το Φίλτρο", report['total_kept'],
              delta=f"-{report['total_excluded']}")
    c3.metric("Αποκλείστηκαν", f"{excluded_pct:.1f}%")

    with st.expander(
        f"🔬 Εφαρμόστηκαν {len(report['rules_applied'])} κλινικά φίλτρα",
        expanded=True
    ):
        for rule_name in report['rules_applied']:
            count = report['exclusions_by_rule'].get(rule_name, 0)
            samples = report['sample_excluded'].get(rule_name, [])
            sample_str = ', '.join(samples[:3]) + ('...' if len(samples) > 3 else '')
            st.markdown(f"**✓ {rule_name}** — αποκλείστηκαν {count} τρόφιμα")
            if sample_str:
                st.caption(f"   π.χ. {sample_str}")


def render_limits_editor() -> dict:
    """
    Streamlit UI για επεξεργασία των κλινικών ορίων.
    Χρήση:
        from clinical_food_filter import render_limits_editor
        render_limits_editor()
    """
    import streamlit as st

    current = load_limits()

    st.markdown(
        "<small>Τα όρια αυτά ελέγχουν ποια τρόφιμα φιλτράρονται αυτόματα από τη βάση. "
        "Είναι ρυθμισμένα σύμφωνα με διεθνή κλινικά guidelines, αλλά μπορείτε να "
        "τα τροποποιήσετε με δική σας ευθύνη.</small>",
        unsafe_allow_html=True
    )

    has_custom = any(BASELINE_LIMITS.get(k) != v for k, v in current.items()
                      if k in BASELINE_LIMITS and not isinstance(v, list))
    if has_custom:
        st.warning("⚠️ Έχετε ενεργές custom τιμές (διαφορετικές από τα baseline).")

    new_limits = dict(current)

    # Νάτριο
    st.markdown("**🧂 Νάτριο (mg ανά 100g)**")
    cn1, cn2, cn3 = st.columns(3)
    new_limits['sodium_general'] = cn1.number_input(
        "Υπέρταση", 100, 1000, int(current['sodium_general']), 50, key='lim_sod_gen')
    new_limits['sodium_heart_failure'] = cn2.number_input(
        "Καρδιακή Ανεπάρκεια", 100, 1000, int(current['sodium_heart_failure']), 50, key='lim_sod_hf')
    new_limits['sodium_ckd'] = cn3.number_input(
        "ΧΝΝ", 100, 1000, int(current['sodium_ckd']), 50, key='lim_sod_ckd')

    # ΧΝΝ ηλεκτρολύτες
    st.markdown("**🫘 ΧΝΝ — Ηλεκτρολύτες (mg ανά 100g)**")
    ck1, ck2 = st.columns(2)
    new_limits['potassium_ckd'] = ck1.number_input(
        "Κάλιο (Στάδιο 3+)", 100, 600, int(current['potassium_ckd']), 25, key='lim_pot')
    new_limits['phosphorus_ckd'] = ck2.number_input(
        "Φώσφορος", 50, 400, int(current['phosphorus_ckd']), 25, key='lim_phos')

    # Διαβήτης / Ουρική
    st.markdown("**🍬 Μεταβολικά**")
    cm1, cm2 = st.columns(2)
    new_limits['gi_diabetes'] = cm1.number_input(
        "Γλυκαιμικός Δείκτης (Διαβήτης / PCOS)", 30, 100, int(current['gi_diabetes']), 5, key='lim_gi')
    new_limits['purines_gout'] = cm2.number_input(
        "Πουρίνες — Ουρική (mg/100g)", 25, 300, int(current['purines_gout']), 10, key='lim_pur')

    # Λιπίδια
    st.markdown("**🥑 Λιπίδια**")
    cl1, cl2, cl3 = st.columns(3)
    new_limits['saturated_dyslipidemia'] = cl1.number_input(
        "Κορεσμένα — Δυσλιπ. (g/100g)", 1.0, 20.0, float(current['saturated_dyslipidemia']), 0.5, key='lim_sat_dl')
    new_limits['cholesterol_dyslipidemia'] = cl2.number_input(
        "Χοληστερόλη — Δυσλιπ. (mg/100g)", 20, 400, int(current['cholesterol_dyslipidemia']), 10, key='lim_chol')
    new_limits['total_fat_pancreatitis'] = cl3.number_input(
        "Συνολικά Λιπαρά — Παγκρεατ. (g/100g)", 5.0, 40.0, float(current['total_fat_pancreatitis']), 1.0, key='lim_tfat')

    # NAFLD
    st.markdown("**🟡 NAFLD / Λιπώδες Ήπαρ**")
    cf1, cf2 = st.columns(2)
    new_limits['saturated_nafld'] = cf1.number_input(
        "Κορεσμένα (g/100g)", 1.0, 20.0, float(current['saturated_nafld']), 0.5, key='lim_sat_naf')
    new_limits['sugars_nafld'] = cf2.number_input(
        "Σάκχαρα (g/100g)", 2.0, 30.0, float(current['sugars_nafld']), 1.0, key='lim_sug_naf')

    # Διαβήτης Secondary
    st.markdown("**🍬 Διαβήτης — Σάκχαρα (secondary rule για τρόφιμα χωρίς GI)**")
    st.caption("Αποκλείει υψηλόσακχαρα τρόφιμα που δεν έχουν GI (π.χ. αναψυκτικά, γλυκά).")
    new_limits['sugars_diabetes'] = st.number_input(
        "Max Σάκχαρα για Διαβήτη (g/100g)", 5.0, 40.0,
        float(current.get('sugars_diabetes', 15.0)), 1.0, key='lim_sug_diab')

    # Λακτόζη
    st.markdown("**🥛 Δυσανεξία Λακτόζης — Threshold**")
    st.caption("Τρόφιμα με λακτόζη ≤ threshold θεωρούνται ανεκτά (κλινικό όριο ~0.5g/100g).")
    new_limits['lactose_threshold'] = st.number_input(
        "Threshold Λακτόζης (g/100g)", 0.0, 5.0,
        float(current.get('lactose_threshold', 0.5)), 0.1, key='lim_lac')

    # CKD exemptions
    st.markdown("**🫘 ΧΝΝ — Εξαιρέσεις Καλίου/Φωσφόρου**")
    st.caption("'Βότανα & Μπαχαρικά' εξαιρούνται by default: τα per-100g νούμερα είναι παραπλανητικά (χρησιμοποιούνται σε 1-5g).")
    new_limits['exempt_ckd_potassium'] = st.multiselect(
        "Κατηγορίες εξαιρούμενες από Κάλιο (ΧΝΝ)",
        options=available_cats,
        default=current.get('exempt_ckd_potassium', ['Βότανα & Μπαχαρικά']),
        key='lim_exempt_ckd_k')
    new_limits['exempt_ckd_phosphorus'] = new_limits['exempt_ckd_potassium']

    # Εξαιρέσεις
    st.markdown("**🛡️ Εξαιρέσεις Κατηγοριών**")
    st.caption("Κατηγορίες που εξαιρούνται από συγκεκριμένα φίλτρα παρά τις τιμές τους "
               "(π.χ. ελαιόλαδο σε δυσλιπιδαιμία).")
    available_cats = ["Πρωτεΐνες", "Λίπη", "Υδατάνθρακες",
                       "Φρέσκα τρόφιμα (Λαχανικά/Φρούτα)", "Γαλακτοκομικά",
                       "Σνακ & Ροφήματα", "Ροφήματα", "Αλκοολούχα",
                       "Ελληνικά Πιάτα", "Βότανα & Μπαχαρικά",
                       "Έτοιμα/Μαγειρευτά", "Συνταγές", "Άλλο"]
    new_limits['exempt_saturated'] = st.multiselect(
        "Εξαιρούνται από Κορεσμένα/Συνολικά Λιπαρά",
        options=available_cats,
        default=current.get('exempt_saturated', ['Λίπη']),
        key='lim_exempt_sat',
        help="Συνιστάται 'Λίπη' (ελαιόλαδο, ξηροί καρποί)"
    )
    new_limits['exempt_total_fat'] = new_limits['exempt_saturated']

    # Buttons
    st.markdown("---")
    c_save, c_reset, c_info = st.columns([1, 1, 2])

    with c_save:
        if st.button("💾 Αποθήκευση", type="primary", use_container_width=True):
            save_limits(new_limits)
            st.success("Αποθηκεύτηκαν!")
            st.rerun()

    with c_reset:
        if st.button("🔄 Reset to Baseline", use_container_width=True):
            reset_limits()
            st.success("Επαναφορά στα baseline!")
            st.rerun()

    with c_info:
        if has_custom:
            st.caption("📌 Custom όρια στο `clinical_limits.json`")
        else:
            st.caption("📌 Baseline τιμές (διεθνή guidelines)")

    return new_limits


# =============================================================================
# CLI TEST
# =============================================================================

if __name__ == "__main__":
    DB_FILE = "foods.xlsx"
    if not os.path.exists(DB_FILE):
        print(f"❌ Δεν βρέθηκε το {DB_FILE}.")
        exit(1)

    db = pd.read_excel(DB_FILE)
    db.columns = db.columns.str.strip()
    print(f"\n📊 Φόρτωσε {len(db)} τρόφιμα")

    scenarios = [
        ["Σύνδρομο Ευερέθιστου Εντέρου / IBS"],
        ["Σακχαρώδης Διαβήτης Τύπου 2"],
        ["Χρόνια Νεφρική Νόσος Στάδιο 3-4", "Σακχαρώδης Διαβήτης Τύπου 2", "Υπέρταση"],
        ["Δυσλιπιδαιμία"],
    ]

    for conds in scenarios:
        print(f"\n{'=' * 70}\nΣΕΝΑΡΙΟ: {' + '.join(conds)}\n{'=' * 70}")
        filtered, report = filter_foods_by_conditions(db, conds, verbose=True)
        print(f"\n→ Κρατήθηκαν {report['total_kept']}/{report['total_initial']} τρόφιμα")