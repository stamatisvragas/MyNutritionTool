# =============================================================================
# SERVING_FORMATTER.PY
# Μετατροπή γραμμαρίων → πρακτικές μονάδες σερβιρίσματος για εμφάνιση.
# Λειτουργίες:
#   1. grams_to_units(γραμμάρια, unit_info) → "1 κεσεδάκι (200g)"
#   2. format_food_line(food_row, food_db) → πλήρες string για το διαιτολόγιο
#   3. aggregate_for_shopping(food_name, total_grams, food_db) → "3 κεσεδάκια (600g)"
# =============================================================================

import pandas as pd
import math


# Στήλες που χρησιμοποιεί το module (πρέπει να υπάρχουν στο food_db)
COL_NAME = 'Τρόφιμο'
COL_UNIT = 'Μονάδα Σερβιρίσματος'
COL_GRAMS = 'Γραμμάρια ανά Μονάδα'
COL_ROUND = 'Στρογγυλοποίηση'


def _safe_num(val, default=None):
    """Numeric με null-safety."""
    if val is None or pd.isna(val) or val == '':
        return default
    try:
        return float(val)
    except (ValueError, TypeError):
        return default


def _round_to_step(n: float, step: float) -> float:
    """Στρογγυλοποίηση στο πιο κοντινό multiple του step."""
    if step <= 0:
        return n
    return round(n / step) * step


def _format_unit_count(count: float, unit_name: str) -> str:
    """
    Φτιάχνει string όπως '1 κεσεδάκι', '1.5 κουταλιά σούπας', '2 αυγά'.
    Διαχειρίζεται:
      - ακέραιους:    1 → '1'
      - δεκαδικούς:   1.5 → '1.5'
      - πληθυντικό:   2 κεσεδάκια (το διαχειρίζεται απλά αλλάζοντας ένα 'ι' → 'ια')
    """
    # Καθαρό αριθμητικό format
    if abs(count - round(count)) < 0.01:
        num_str = str(int(round(count)))
    else:
        # 0.5 → '½', 1.5 → '1½'
        if count == 0.5:
            num_str = '½'
        elif count == 1.5:
            num_str = '1½'
        elif count == 0.25:
            num_str = '¼'
        elif count == 0.75:
            num_str = '¾'
        elif count == 2.5:
            num_str = '2½'
        else:
            num_str = f"{count:.1f}".rstrip('0').rstrip('.')

    # Πληθυντικός για ορισμένες μονάδες όταν count > 1
    if count > 1.0:
        plurals = {
            'κεσεδάκι':              'κεσεδάκια',
            'τεμάχιο':               'τεμάχια',
            'φλιτζάνι':              'φλιτζάνια',
            'ποτήρι':                'ποτήρια',
            'κουτάκι':               'κουτάκια',
            'σφηνάκι':               'σφηνάκια',
            'σκουπ':                 'σκουπ',
            'αυγό':                  'αυγά',
            'κομμάτι':               'κομμάτια',
            'καλαμάκι':              'καλαμάκια',
            'μερίδα':                'μερίδες',
            'μέτριο':                'μέτρια',
            'μέτρια':                'μέτρια',
            'φιλέτο':                'φιλέτα',
            'φέτα':                  'φέτες',
            'φύλλο':                 'φύλλα',
            'φιάλη':                 'φιάλες',
            'χούφτα':                'χούφτες',
            'σειρά':                 'σειρές',
            'σκελίδα':               'σκελίδες',
            'συσκευασία':            'συσκευασίες',
            'κονσέρβα':              'κονσέρβες',
            'σταγόνες':              'σταγόνες',
            'πρέζα':                 'πρέζες',
            'μπάλα':                 'μπάλες',
            'κουταλιά σούπας':       'κουταλιές σούπας',
            'κουταλιά γλυκού':       'κουταλιές γλυκού',
            'μερίδα (όσο σπιρτόκουτο)': 'μερίδες (όσο σπιρτόκουτο)',
            'μέτριο (κούκλα)':       'μέτρια (κούκλα)',
        }
        unit_name = plurals.get(unit_name, unit_name)

    return f"{num_str} {unit_name}"


def grams_to_units(grams: float, unit_name: str, grams_per_unit: float,
                    rounding_step: float = 0.5) -> str:
    """
    Μετατροπή γραμμαρίων σε μονάδα σερβιρίσματος + γραμμάρια στην παρένθεση.

    Παραδείγματα:
      grams_to_units(200, 'κεσεδάκι', 200, 0.5) → '1 κεσεδάκι (200g)'
      grams_to_units(100, 'κεσεδάκι', 200, 0.5) → '½ κεσεδάκι (100g)'
      grams_to_units(13, 'κουταλιά σούπας', 13, 0.5) → '1 κουταλιά σούπας (13g)'
      grams_to_units(60, 'τεμάχιο', 60, 1) → '1 τεμάχιο (60g)'  # αυγό
    """
    if not unit_name or not grams_per_unit or grams_per_unit <= 0:
        return f"{int(round(grams))}g"

    units_count = grams / grams_per_unit
    rounded = _round_to_step(units_count, rounding_step)

    # Αν στρογγυλοποίησε σε 0, δείξε γραμμάρια
    if rounded <= 0:
        return f"{int(round(grams))}g"

    unit_str = _format_unit_count(rounded, unit_name)
    return f"{unit_str} ({int(round(grams))}g)"


def format_food_line(food_name: str, grams: float, food_db: pd.DataFrame) -> str:
    """
    Επιστρέφει την πλήρη εμφάνιση μιας γραμμής τροφίμου.
    Π.χ.: '1 κεσεδάκι Γιαούρτι 2% (200g)' ή '150g Κοτόπουλο Στήθος'

    Args:
        food_name: όνομα τροφίμου (πρέπει να υπάρχει στη food_db)
        grams:     ποσότητα σε γραμμάρια
        food_db:   το DataFrame της βάσης
    """
    if pd.isna(grams) or grams <= 0:
        return food_name

    # Αναζήτηση του τροφίμου στη βάση
    match = food_db[food_db[COL_NAME] == food_name]
    if match.empty:
        return f"{food_name} ({int(round(grams))}g)"

    row = match.iloc[0]
    unit = row.get(COL_UNIT) if COL_UNIT in match.columns else None
    grams_per_unit = _safe_num(row.get(COL_GRAMS) if COL_GRAMS in match.columns else None)
    step = _safe_num(row.get(COL_ROUND) if COL_ROUND in match.columns else None, default=0.5)

    if not unit or pd.isna(unit) or not grams_per_unit:
        return f"{food_name} ({int(round(grams))}g)"

    serving_str = grams_to_units(grams, str(unit), grams_per_unit, step)
    # Αν το serving_str είναι μόνο γραμμάρια (no unit found), επιστρέφει '... 200g'
    if 'g)' not in serving_str:
        return f"{food_name} ({serving_str})"

    # Αλλιώς: 'X μονάδα (Yg) Όνομα'
    return f"{serving_str} {food_name}"


def aggregate_for_shopping(food_name: str, total_grams: float,
                            food_db: pd.DataFrame) -> str:
    """
    Για shopping list: συγκέντρωση εβδομαδιαίας ποσότητας σε μονάδες.
    Π.χ.: 540g γιαούρτι → '3 κεσεδάκια (540g)' (αν 1 κεσεδάκι = 180g)

    Args:
        food_name:     όνομα τροφίμου
        total_grams:   άθροισμα γραμμαρίων για όλη την εβδομάδα
        food_db:       DataFrame της βάσης

    Returns:
        String για εμφάνιση στη λίστα σούπερ μάρκετ.
    """
    if pd.isna(total_grams) or total_grams <= 0:
        return f"{food_name}: 0g"

    match = food_db[food_db[COL_NAME] == food_name]
    if match.empty:
        return f"{food_name}: {int(round(total_grams))}g"

    row = match.iloc[0]
    unit = row.get(COL_UNIT) if COL_UNIT in match.columns else None
    grams_per_unit = _safe_num(row.get(COL_GRAMS) if COL_GRAMS in match.columns else None)
    step = _safe_num(row.get(COL_ROUND) if COL_ROUND in match.columns else None, default=0.5)

    if not unit or pd.isna(unit) or not grams_per_unit:
        return f"{food_name}: {int(round(total_grams))}g"

    units_count = total_grams / grams_per_unit
    rounded = _round_to_step(units_count, step)

    if rounded <= 0:
        return f"{food_name}: {int(round(total_grams))}g"

    unit_str = _format_unit_count(rounded, str(unit))
    return f"{food_name}: {unit_str} ({int(round(total_grams))}g)"


# ── AI PROMPT HELPERS ───────────────────────────────────────────────────────

def build_serving_hint_for_ai(food_db: pd.DataFrame) -> str:
    """
    Φτιάχνει σύντομο prompt block που εξηγεί στο AI πώς να σκέφτεται σε μονάδες.
    Καλείται από το app.py και προστίθεται στο system_rules.
    """
    return (
        "ΚΑΝΟΝΑΣ 6 — ΠΟΣΟΤΗΤΕΣ ΣΕ ΠΡΑΚΤΙΚΕΣ ΜΟΝΑΔΕΣ: Η βάση περιέχει 3 στήλες "
        "('Μονάδα Σερβιρίσματος', 'Γραμμάρια ανά Μονάδα', 'Στρογγυλοποίηση'). "
        "Για κάθε τρόφιμο που ΕΧΕΙ τις στήλες αυτές συμπληρωμένες, ΠΡΟΤΙΜΑ ποσότητες "
        "που είναι ΚΑΘΑΡΑ πολλαπλάσια της μονάδας: 1×, 1.5×, 2× ή 0.5× της 'Γραμμάρια ανά Μονάδα'. "
        "Παράδειγμα: Γιαούρτι με μονάδα 'κεσεδάκι 200g' → προτίμα 100g, 200g, 300g, 400g "
        "αντί για 220g ή 175g. "
        "Αυγά (60g/τεμάχιο) → 60g, 120g, 180g. "
        "Ελαιόλαδο (13g/κουταλιά) → 13g, 26g, 6.5g. "
        "ΕΞΑΙΡΕΣΕΙΣ (μπορείς να βγάλεις οποιαδήποτε ποσότητα): τρόφιμα ΧΩΡΙΣ μονάδα, "
        "κρέατα/ψάρια όπου το ακριβές βάρος μετράει, και Ελληνικά Πιάτα (μερίδα = 1 ολόκληρη)."
    )


if __name__ == '__main__':
    # Quick test
    df = pd.read_excel('foods.xlsx', sheet_name='Sheet1')

    tests = [
        ('Γιαούρτι Στραγγιστό Πλήρες 10%', 200),
        ('Γιαούρτι Στραγγιστό Πλήρες 10%', 100),
        ('Γιαούρτι Στραγγιστό Πλήρες 10%', 300),
        ('Ελαιόλαδο (Έξτρα Παρθένο)', 13),
        ('Ελαιόλαδο (Έξτρα Παρθένο)', 26),
        ('Αυγό Ολόκληρο (Ωμό)', 60),
        ('Αυγό Ολόκληρο (Ωμό)', 120),
        ('Αυγό Ολόκληρο (Ωμό)', 180),
        ('Μήλο', 180),
        ('Μήλο', 90),
        ('Στήθος Κοτόπουλο (Ωμό)', 150),
        ('Στήθος Κοτόπουλο (Ωμό)', 300),
        ('Σολομός Φρέσκος (Ωμός)', 150),
        ('Σολομός Φρέσκος (Ωμός)', 200),
        ('Μουσακάς', 300),
        ('Παστίτσιο', 600),
        ('Ψωμί Τοστ Ολικής Άλεσης', 60),
        ('Ψωμί Τοστ Ολικής Άλεσης', 30),
        ('Ρίγανη (Αποξηραμένη)', 2),
    ]
    print("=== format_food_line tests ===")
    for name, g in tests:
        print(f"  {g:>4}g {name:40} → {format_food_line(name, g, df)}")

    print("\n=== aggregate_for_shopping tests ===")
    for name, g in [('Γιαούρτι Στραγγιστό Πλήρες 10%', 540),
                     ('Ψωμί Τοστ Ολικής Άλεσης', 90),
                     ('Αυγό Ολόκληρο (Ωμό)', 360),
                     ('Στήθος Κοτόπουλο (Ωμό)', 450),
                     ('Ελαιόλαδο (Έξτρα Παρθένο)', 78)]:
        print(f"  {name}: {g}g → {aggregate_for_shopping(name, g, df)}")
