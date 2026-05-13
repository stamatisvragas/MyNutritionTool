# =============================================================================
# CLINICAL_MASTER.PY
# Master Integration — Ενοποιεί όλα τα clinical rules αρχεία
# Περιέχει: Master Dict, Master Guards, Streamlit UI Component
# =============================================================================
# ΑΠΑΙΤΟΥΜΕΝΑ ΑΡΧΕΙΑ ΣΤΟ ΙΔΙΟ FOLDER:
#   clinical_rules_metabolic.py
#   clinical_rules_cardio_gastro.py
#   clinical_rules_hepatic_renal.py
#   clinical_rules_final.py
# =============================================================================

from itertools import combinations

# ── Imports από τα επιμέρους αρχεία ─────────────────────────────────────────
from clinical_rules_metabolic import (
    CLINICAL_RULES          as _R1,
    METABOLIC_CONDITIONS,
)
from clinical_rules_cardio_gastro import (
    CLINICAL_RULES_CARDIO   as _R2,
    CLINICAL_RULES_GASTRO   as _R3,
    CARDIO_CONDITIONS,
    GASTRO_CONDITIONS,
    IBD_CONDITIONS,
)
from clinical_rules_hepatic_renal import (
    CLINICAL_RULES_HEPATIC  as _R4,
    CLINICAL_RULES_RENAL    as _R5,
    CONTRADICTION_GUARDS    as _G1,
    HEPATIC_CONDITIONS,
    RENAL_CONDITIONS,
    RENAL_STAGES,
    KIDNEY_STONE_TYPES,
)
from clinical_rules_final import (
    CLINICAL_RULES_IMMUNE   as _R6,
    CLINICAL_RULES_ONCOLOGY as _R7,
    CLINICAL_RULES_ALLERGY  as _R8,
    CLINICAL_RULES_SPECIAL  as _R9,
    CONTRADICTION_GUARDS_FINAL as _G2,
    IMMUNE_CONDITIONS,
    ONCOLOGY_CONDITIONS,
    ALLERGY_CONDITIONS,
    SPECIAL_CONDITIONS,
)
from clinical_rules_conditions import (
    CLINICAL_RULES_CONDITIONS as _R10,
    CONDITIONS_LIST,
    CONDITION_ALIASES,
    find_conditions_by_alias,
)

# =============================================================================
# MASTER DICTIONARIES
# =============================================================================

CLINICAL_RULES_MASTER: dict[str, str] = {
    **_R1, **_R2, **_R3, **_R4,
    **_R5, **_R6, **_R7, **_R8, **_R9,
    **_R10,
}

CONTRADICTION_GUARDS_MASTER: dict[tuple, str] = {
    **_G1, **_G2,
}

# Ταξινομημένη δομή κατηγοριών για το UI
CONDITION_CATEGORIES: dict[str, list[str]] = {
    "🔬 Μεταβολικά & Ενδοκρινικά":    METABOLIC_CONDITIONS,
    "❤️  Καρδιαγγειακά":               CARDIO_CONDITIONS,
    "🫁 Γαστρεντερικά":                GASTRO_CONDITIONS,
    "🟡 Ηπατικά & Παγκρεατικά":        HEPATIC_CONDITIONS,
    "🫘 Νεφρικά":                      RENAL_CONDITIONS,
    "🦴 Ανοσολογικά & Μυοσκελετικά":  IMMUNE_CONDITIONS,
    "🎗️  Ογκολογία":                   ONCOLOGY_CONDITIONS,
    "🌾 Αλλεργίες & Δυσανεξίες":      ALLERGY_CONDITIONS,
    "⚕️  Ειδικές / Μετεγχειρητικές":  SPECIAL_CONDITIONS,
    "🟢 Διατροφικές Καταστάσεις":     CONDITIONS_LIST,
}

# Flat λίστα όλων των παθήσεων (για αναζήτηση)
ALL_CONDITIONS: list[str] = list(CLINICAL_RULES_MASTER.keys())


# =============================================================================
# CORE FUNCTIONS
# =============================================================================

def get_clinical_rule(condition: str) -> str:
    """Επιστρέφει τον κλινικό κανόνα για μία πάθηση."""
    return CLINICAL_RULES_MASTER.get(condition, "")


def get_contradiction_guard(c1: str, c2: str) -> str:
    """Επιστρέφει Guard για ζεύγος παθήσεων (αν υπάρχει)."""
    return (
        CONTRADICTION_GUARDS_MASTER.get((c1, c2)) or
        CONTRADICTION_GUARDS_MASTER.get((c2, c1)) or
        ""
    )


def build_clinical_prompt(conditions: list[str]) -> str:
    """
    Κεντρική συνάρτηση. Δέχεται λίστα παθήσεων,
    επιστρέφει έτοιμο clinical block για το AI prompt.
    """
    if not conditions:
        return ""

    rules   = [CLINICAL_RULES_MASTER[c] for c in conditions
               if c in CLINICAL_RULES_MASTER]
    guards  = []
    for pair in combinations(conditions, 2):
        g = get_contradiction_guard(*pair)
        if g:
            guards.append(g)

    if not rules:
        return ""

    # Μία πάθηση — απλό block
    if len(conditions) == 1:
        return rules[0]

    # Πολλαπλές παθήσεις
    header = (
        "[ΣΗΜΕΙΩΣΗ ΓΙΑ ΤΟ AI]: Ο πελάτης έχει ΠΟΛΛΑΠΛΕΣ παθήσεις. "
        "Εφαρμόζεις ΟΛΑ τα πρωτόκολλα ταυτόχρονα. "
        "Σε σύγκρουση οδηγιών εφαρμόζεις την πιο ΑΥΣΤΗΡΗ "
        "εκτός αν υπάρχει ειδικός Κανόνας Αντίφασης παρακάτω.\n"
    )

    guard_block = ""
    if guards:
        guard_block = (
            "\n[⚠️ ΚΑΝΟΝΕΣ ΑΝΤΙΦΑΣΕΩΝ — ΕΧΟΥΝ ΑΠΟΛΥΤΗ ΠΡΟΤΕΡΑΙΟΤΗΤΑ]:\n"
            + "\n\n".join(guards)
            + "\n"
        )

    rules_block = "\n\n".join(rules)

    return header + guard_block + "\n" + rules_block


# =============================================================================
# STREAMLIT UI COMPONENT
# Χρήση: clinical_block, selected = render_clinical_ui()
#         base_prompt_context += f"\n\n{clinical_block}"
# =============================================================================

def render_clinical_ui() -> tuple[str, list[str]]:
    """
    Αποδίδει το πλήρες clinical UI στο Streamlit.
    Επιστρέφει (clinical_prompt_block, selected_conditions).
    Κάλεσέ το μέσα στο section "Στοιχεία Πελάτη".
    """
    import streamlit as st

    st.markdown("#### 🏥 Κλινικό Προφίλ & Παθήσεις")

    # ── Αναζήτηση ──────────────────────────────────────────────────────────
    search_term = st.text_input(
        "🔍 Αναζήτηση Πάθησης:",
        placeholder="π.χ. διαβήτης, νεφρά, κοιλιοκάκη...",
        key="condition_search"
    )

    filtered: dict[str, list[str]] = {}
    if search_term.strip():
        term = search_term.lower()
        alias_matches = set(find_conditions_by_alias(term))
        for cat, conds in CONDITION_CATEGORIES.items():
            hits = [c for c in conds if term in c.lower()]
            hits.extend([c for c in conds if c in alias_matches and c not in hits])
            if hits:
                filtered[cat] = hits
    else:
        filtered = CONDITION_CATEGORIES

    if not filtered and search_term.strip():
        st.caption("Δεν βρέθηκαν παθήσεις.")

    # ── Επιλογή ανά κατηγορία ──────────────────────────────────────────────
    selected: list[str] = []

    # Αποθήκευση επιλογών στο session state
    if "selected_conditions" not in st.session_state:
        st.session_state["selected_conditions"] = []

    with st.expander("📋 Επιλογή Παθήσεων ανά Κατηγορία", expanded=True):
        for cat, conds in filtered.items():
            if not conds:
                continue
            chosen = st.multiselect(
                cat,
                options=conds,
                default=[c for c in st.session_state["selected_conditions"]
                         if c in conds],
                key=f"ms_{cat}"
            )
            selected.extend(chosen)

    # Ενημέρωση session state
    st.session_state["selected_conditions"] = selected

    # ── Φάση IBD (ειδικό override αν επιλέχθηκε IBD) ───────────────────────
    ibd_selected = [c for c in selected if c in IBD_CONDITIONS]
    if len(ibd_selected) > 1:
        ibd_without_phase = set(c.split(" (")[0] for c in ibd_selected)
        if len(ibd_without_phase) < len(ibd_selected):
            st.warning(
                "⚠️ Έχεις επιλέξει πολλαπλές φάσεις της ίδιας IBD "
                "(π.χ. Έξαρση + Ύφεση). Επίλεξε ΜΟΝΟ μία φάση."
            )

    # ── Εμφάνιση επιλεγμένων & Contradiction preview ───────────────────────
    if selected:
        st.markdown("**Ενεργό Κλινικό Προφίλ:**")

        tags = []
        for c in selected:
            is_condition = c in CONDITIONS_LIST
            bg = "#1a7f5a" if is_condition else "#1b263b"
            label = "💚" if is_condition else "🏥"
            tags.append(
                f"<span style='background:{bg}; color:white; "
                f"padding:3px 10px; border-radius:12px; "
                f"font-size:12px; margin:2px; display:inline-block;'>"
                f"{label} {c}</span>"
            )
        tag_html = " ".join(tags)
        st.markdown(tag_html, unsafe_allow_html=True)

        # Έλεγχος για γνωστές αντιφάσεις
        detected_guards = []
        for pair in combinations(selected, 2):
            g = get_contradiction_guard(*pair)
            if g:
                detected_guards.append((pair, g))

        if detected_guards:
            st.markdown("")
            with st.expander(
                f"⚠️ Εντοπίστηκαν {len(detected_guards)} "
                f"Κανόνας/ες Αντίφασης — Κλικ για προεπισκόπηση",
                expanded=False
            ):
                for (c1, c2), g_text in detected_guards:
                    st.error(f"**{c1}** ↔ **{c2}**")
                    st.code(g_text[:400] + "..." if len(g_text) > 400
                            else g_text, language=None)

        # Preview του AI block
        with st.expander("👁️ Προεπισκόπηση AI Clinical Block", expanded=False):
            block_preview = build_clinical_prompt(selected)
            st.text_area(
                "Αυτό θα σταλεί στο AI:",
                value=block_preview,
                height=300,
                disabled=True,
                key="clinical_preview"
            )
    else:
        st.caption("Καμία πάθηση επιλεγμένη — το AI θα δουλέψει χωρίς κλινικούς περιορισμούς.")

    # ── Επιστροφή ───────────────────────────────────────────────────────────
    clinical_block = build_clinical_prompt(selected)
    return clinical_block, selected


# =============================================================================
# ΕΝΣΩΜΑΤΩΣΗ ΣΤΟ ΚΥΡΙΩΣ ΑΡΧΕΙΟ (app.py)
# =============================================================================
#
# ΒΗΜΑ 1 — Import στην κορυφή του app.py:
#
#   from clinical_master import render_clinical_ui, build_clinical_prompt
#
# ΒΗΜΑ 2 — Μέσα στο section "Στοιχεία Πελάτη" (μετά τα c_history / c_dislikes):
#
#   st.markdown("---")
#   clinical_block, active_conditions = render_clinical_ui()
#
# ΒΗΜΑ 3 — Στο base_prompt_context (ΑΝΤΙΚΑΤΕΣΤΗΣΕ την υπάρχουσα γραμμή):
#
#   base_prompt_context = (
#       f"Πελάτης: {gender}, {weight}kg. "
#       f"Στόχος: {target_cals}kcal. "
#       f"Γεύματα: {meals_str}. "
#       f"Ιστορικό: {history}. "
#       f"Αποφυγές: {dislikes}.\n"
#       f"{system_rules}\n"
#       f"ΟΔΗΓΙΕΣ: {extra_global_prompt}\n"
#       f"ΒΑΣΗ: {db_text}\n"
#       f"\n{clinical_block}"          # ← Αυτό προσθέτεις
#   )
#
# ΒΗΜΑ 4 — Αποθήκευση στο clients_db (προαιρετικό — για να θυμάται ο πελάτης):
#
#   clients_db[new_name] = {
#       ...  # υπάρχοντα πεδία
#       "active_conditions": st.session_state.get("selected_conditions", []),
#   }
#
#   # Κατά τη φόρτωση πελάτη:
#   if "active_conditions" in clients_db[selected_client]:
#       st.session_state["selected_conditions"] = \
#           clients_db[selected_client]["active_conditions"]
#
# =============================================================================


# =============================================================================
# QUICK REFERENCE — Όλες οι παθήσεις ανά κατηγορία
# =============================================================================

def print_all_conditions():
    """Dev helper — εκτυπώνει όλες τις παθήσεις."""
    for cat, conds in CONDITION_CATEGORIES.items():
        print(f"\n{cat}")
        for c in conds:
            guards_for = [
                str(pair) for pair in CONTRADICTION_GUARDS_MASTER
                if c in pair
            ]
            guard_note = f" ⚠️ {len(guards_for)} guard(s)" if guards_for else ""
            print(f"  • {c}{guard_note}")


def get_stats() -> dict:
    """Επιστρέφει στατιστικά του master dict."""
    return {
        "Σύνολο Παθήσεων":         len(CLINICAL_RULES_MASTER),
        "Contradiction Guards":    len(CONTRADICTION_GUARDS_MASTER),
        "Κατηγορίες":             len(CONDITION_CATEGORIES),
        "Παθήσεις ανά κατηγορία": {
            cat: len(conds)
            for cat, conds in CONDITION_CATEGORIES.items()
        },
    }


if __name__ == "__main__":
    import json
    print(json.dumps(get_stats(), ensure_ascii=False, indent=2))
    print("\n")
    print_all_conditions()