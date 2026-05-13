# =============================================================================
# SMART_SAMPLE.PY
# Smart sampling της βάσης τροφίμων για AI prompts όταν ΔΕΝ υπάρχουν παθήσεις.
# Στόχοι:
#   1. Δραστική μείωση tokens (~80%) — από 637 τρόφιμα σε ~120
#   2. Ποικιλία μεταξύ πλάνων (κάθε call → διαφορετικό sample)
#   3. Determinism μέσα στο ίδιο plan (cache στο session)
#   4. Αυτόματη αποκλεισμός brands + μπαχαρικών + αλκοόλ από το AI
# =============================================================================

import pandas as pd
import random
from typing import Optional


# ── Brand keywords — αυτά τα τρόφιμα ΔΕΝ μπαίνουν στο sample ────────────────
# (παραμένουν στη βάση για manual selection από τον διαιτολόγο)
BRAND_KEYWORDS = [
    # Greek brands (caps + mixed)
    'ΦΑΓΕ', 'ΔΕΛΤΑ', 'ΝΟΥΝΟΥ', 'ΔΩΔΩΝΗ', 'ΑΛΛΑΤΙΝΗ', 'ΧΡΥΣΟΖΥΜΗ',
    'ΑΓΡΙΝΙΟΝ', 'ΒΙΤΑΚ', 'ΜISKΟ', 'ΜΙΣΚΟ', 'Παπαδοπούλου', 'Σε-ρε-νό',
    'Σέρρες/Κλασικός',
    # International brands
    'Lacta', 'ION', 'Nutella', 'Oreo', "Lay's", 'Lay’s', 'Quaker', 'Skippy',
    'Schweppes', 'Mythos', 'Fix', 'Finn Crisp', 'Clif Bar', 'Barebells',
    'Nature Valley', 'Coca-Cola', 'Red Bull', 'Powerade', 'Gatorade',
    'Nescafé', 'Elviti', 'Nautica', 'Kahlúa', 'Tabasco', 'Philadelphia',
]


# ── Tier classification — βάρη επιλογής (πιθανότητα να επιλεγούν) ───────────
TIER_1_KEYWORDS = [  # Καθημερινά → 3.0×
    'Κοτόπουλο Στήθος', 'Κοτόπουλο Μπούτι', 'Μήλο', 'Μπανάνα', 'Πορτοκάλι',
    'Αυγό', 'Αυγά', 'Γιαούρτι Στραγγιστό', 'Γάλα Αγελαδινό', 'Φέτα',
    'Ψωμί Σταρένιο', 'Ψωμί Ολικής', 'Ζυμαρικά', 'Ρύζι Λευκό', 'Ρύζι Καστανό',
    'Πατάτα', 'Φακές', 'Φασόλια', 'Ρεβύθια', 'Ντομάτα', 'Αγγούρι', 'Καρότο',
    'Κρεμμύδι', 'Σκόρδο', 'Σπανάκι', 'Μπρόκολο', 'Λάχανο', 'Μαρούλι',
    'Πιπεριά', 'Κολοκυθάκι', 'Λάδι Ελιάς', 'Ελαιόλαδο', 'Τυρί Φέτα',
    'Βρώμη', 'Νιφάδες Βρώμης', 'Τόνος', 'Σολομός', 'Μοσχάρι', 'Χοιρινό',
]

TIER_4_KEYWORDS = [  # Σπάνια / εξειδικευμένα → 0.3×
    # Σπλάχνα
    'Μυαλά', 'Νεφρό', 'Καρδιά', 'Πατσάς', 'Συκώτι',
    # Σπάνια θαλασσινά
    'Αυγοτάραχο', 'Καραβίδα', 'Αστακός', 'Στρείδια', 'Χτένια', 'Αχιβάδες',
    'Σουπιά',
    # Εξωτικά πιάτα/συνταγές
    'Σπανακόρυζο με Γαρίδες', 'Γαρίδες Σαγανάκι', 'Λαγός Στιφάδο',
    'Κουνέλι Στιφάδο', 'Μαγειρίτσα', 'Πατσάς', 'Κακαβιά',
    'Μπακαλιάρος Σκορδαλιά', 'Σπετζοφάι', 'Κλέφτικο', 'Ταραμοσαλάτα',
    'Παστουρμάς', 'Χοιρομέρι', 'Αυγοτάραχο',
    # Spicy / unusual
    'Πανσέτα', 'Λαρδί', 'Πάπια', 'Χήνα',
    # Sweets — exotic
    'Λουκουμάς', 'Λουκούμι', 'Κανταΐφι', 'Δίπλες',
    # Exotic fruits
    'Λυτσί', 'Dragon Fruit', 'Κάκι', 'Παπάγια', 'Καρύδα',
    # Παστά
    'Μπακαλιάρος Παστός',
]


def _is_brand(name: str) -> bool:
    """Έλεγχος αν τρόφιμο είναι brand-named."""
    return any(b in name for b in BRAND_KEYWORDS)


def _get_tier_weight(name: str) -> float:
    """Επιστρέφει το βάρος ανάλογα με το tier."""
    for kw in TIER_1_KEYWORDS:
        if kw in name:
            return 3.0
    for kw in TIER_4_KEYWORDS:
        if kw in name:
            return 0.3
    return 1.0  # Default Tier 3


# ── Sample κατανομή ανά κατηγορία (όταν δεν υπάρχουν παθήσεις) ──────────────
SAMPLE_DISTRIBUTION = {
    'Πρωτεΐνες':                         25,
    'Υδατάνθρακες':                      25,
    'Φρέσκα τρόφιμα (Λαχανικά/Φρούτα)':  30,
    'Γαλακτοκομικά':                     15,
    'Λίπη':                              10,
    'Σνακ & Ροφήματα':                   10,
    'Ροφήματα':                           3,
    'Ελληνικά Πιάτα':                     6,
    # Αποκλεισμένα by design:
    'Βότανα & Μπαχαρικά':                 0,  # δεν χρησιμοποιούνται ως κύρια
    'Αλκοολούχα':                         0,  # ΠΟΤΕ μέσω AI, μόνο manual
}


def smart_sample_db(
    food_db: pd.DataFrame,
    distribution: Optional[dict] = None,
    seed: Optional[int] = None,
    exclude_brands: bool = True,
) -> pd.DataFrame:
    """
    Δημιουργεί weighted random sample της βάσης για AI prompts.

    Args:
        food_db: H πλήρης (ή φιλτραρισμένη) βάση
        distribution: Custom κατανομή ανά κατηγορία (default: SAMPLE_DISTRIBUTION)
        seed: Random seed για reproducibility (default: None = αληθώς τυχαίο)
        exclude_brands: Αν True, αποκλείει brand-named προϊόντα

    Returns:
        DataFrame με το sample (διατηρεί όλες τις στήλες της βάσης)
    """
    if food_db.empty or 'Κατηγορία' not in food_db.columns:
        return food_db

    if distribution is None:
        distribution = SAMPLE_DISTRIBUTION

    rng = random.Random(seed)
    sampled_rows = []

    for category, n_target in distribution.items():
        if n_target <= 0:
            continue

        # Φιλτράρισμα κατηγορίας
        cat_df = food_db[food_db['Κατηγορία'] == category].copy()
        if cat_df.empty:
            continue

        # Αποκλεισμός brands
        if exclude_brands and 'Τρόφιμο' in cat_df.columns:
            cat_df = cat_df[~cat_df['Τρόφιμο'].apply(_is_brand)]
            if cat_df.empty:
                continue

        # Υπολογισμός βαρών
        weights = cat_df['Τρόφιμο'].apply(_get_tier_weight).tolist()
        items = cat_df.index.tolist()

        # Πόσα να τραβήξω (όχι περισσότερα από όσα υπάρχουν)
        n_sample = min(n_target, len(items))

        # Weighted sampling χωρίς αντικατάσταση
        sampled_indices = _weighted_sample_no_replacement(
            items, weights, n_sample, rng
        )
        sampled_rows.extend(sampled_indices)

    if not sampled_rows:
        return food_db.head(0)  # Empty με τα ίδια columns

    return food_db.loc[sampled_rows].reset_index(drop=True)


def _weighted_sample_no_replacement(
    items: list, weights: list, k: int, rng: random.Random
) -> list:
    """
    Weighted sampling χωρίς αντικατάσταση (Efraimidis-Spirakis algorithm).
    Επιλέγει k items από τη λίστα με βάρη, καθένα μόνο μία φορά.
    """
    if k >= len(items):
        return list(items)

    if k <= 0:
        return []

    # Efraimidis-Spirakis: για κάθε item, υπολογίζουμε key = random() ** (1/weight)
    # Τα top-k items με το μεγαλύτερο key επιλέγονται.
    keys = []
    for item, w in zip(items, weights):
        if w <= 0:
            continue
        # Higher weight → smaller exponent → key closer to 1.0 → higher chance
        u = rng.random()
        key = u ** (1.0 / w)
        keys.append((key, item))

    keys.sort(reverse=True, key=lambda x: x[0])
    return [item for _, item in keys[:k]]


def get_sample_stats(sampled_df: pd.DataFrame, original_db: pd.DataFrame) -> dict:
    """Επιστρέφει στατιστικά του sample για debugging/transparency."""
    return {
        'sample_size':     len(sampled_df),
        'original_size':   len(original_db),
        'reduction_pct':   round(
            (1 - len(sampled_df) / max(1, len(original_db))) * 100, 1
        ),
        'per_category':    sampled_df['Κατηγορία'].value_counts().to_dict()
                          if 'Κατηγορία' in sampled_df.columns else {},
    }


# ── Streamlit UI helper (προαιρετικό) ───────────────────────────────────────
def render_sample_report(sampled_df: pd.DataFrame, original_db: pd.DataFrame):
    """Εμφανίζει στατιστικά του sample στο UI."""
    import streamlit as st
    stats = get_sample_stats(sampled_df, original_db)
    with st.expander(
        f"🎲 Smart Sample ενεργό — {stats['sample_size']}/{stats['original_size']} "
        f"τρόφιμα (-{stats['reduction_pct']}% tokens)",
        expanded=False
    ):
        st.caption(
            "Χωρίς παθήσεις, στέλνεται weighted random sample αντί ολόκληρης της βάσης. "
            "Κάθε νέο πλάνο = διαφορετική επιλογή τροφίμων → μεγαλύτερη ποικιλία. "
            "Αποκλείονται: brand-named προϊόντα, μπαχαρικά, αλκοόλ."
        )
        st.write("**Κατανομή sample:**")
        for cat, n in stats['per_category'].items():
            st.write(f"• {cat}: {n}")


if __name__ == "__main__":
    # Quick test
    df = pd.read_excel('foods.xlsx', sheet_name='Sheet1')
    sample = smart_sample_db(df, seed=42)
    print(get_sample_stats(sample, df))
