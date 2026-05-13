"""
template_manager.py — Templates με metadata, smart suggestions, auto-scale on load.
Backwards-compatible με τα παλιά templates (χωρίς metadata).
"""

import streamlit as st
import pandas as pd
import uuid

# Import auto_scale from same dir
from auto_scale import scale_day_proportional

DAYS = ["Δευτέρα","Τρίτη","Τετάρτη","Πέμπτη","Παρασκευή","Σάββατο","Κυριακή"]
COLS = ["ID","Γεύμα","Τρόφιμο","Ποσότητα_γρ","Θερμίδες","Πρωτεΐνη","Υδατάνθρακες","Λιπαρά"]


# ═══════════════════════════════════════════════════════════
# HELPERS — backwards compat
# ═══════════════════════════════════════════════════════════

def _is_v2_template(template_value) -> bool:
    """v2 templates: {'_meta': {...}, 'data': {...}}.  v1: flat {day: [...]}"""
    return isinstance(template_value, dict) and "_meta" in template_value and "data" in template_value


def _get_meta(template_value) -> dict:
    if _is_v2_template(template_value):
        return template_value.get("_meta", {})
    return {}


def _get_data(template_value) -> dict:
    if _is_v2_template(template_value):
        return template_value.get("data", {})
    if isinstance(template_value, dict):
        return template_value  # v1 format: dict {day: [...]}
    return {}


def calculate_template_kcal(template_value) -> float:
    """Επιστρέφει μέση kcal/ημέρα του template (μόνο μη-κενές ημέρες)."""
    data = _get_data(template_value)
    daily_kcals = []
    for day in DAYS:
        rows = data.get(day, [])
        if rows:
            daily_kcals.append(sum(r.get("Θερμίδες", 0) for r in rows))
    return round(sum(daily_kcals) / len(daily_kcals), 1) if daily_kcals else 0.0


def score_template_match(meta: dict, client_target_kcal: float, client_conditions: list) -> tuple[int, list]:
    """
    Score 0-100 πόσο ταιριάζει template για συγκεκριμένο πελάτη.
    Returns (score, list_of_reasons)
    """
    score = 0
    reasons = []

    # kcal proximity (max 50 points)
    tpl_kcal = meta.get("target_kcal", 0)
    if tpl_kcal > 0 and client_target_kcal > 0:
        dev_pct = abs(tpl_kcal - client_target_kcal) / client_target_kcal * 100
        if dev_pct <= 5:
            score += 50; reasons.append(f"🎯 Θερμίδες ταιριάζουν ({tpl_kcal} vs {int(client_target_kcal)})")
        elif dev_pct <= 15:
            score += 35; reasons.append(f"≈ Θερμίδες κοντά ({tpl_kcal} vs {int(client_target_kcal)})")
        elif dev_pct <= 30:
            score += 15; reasons.append(f"Θερμίδες απόκλιση ~{dev_pct:.0f}% (κάνει scale)")

    # conditions overlap (max 50 points)
    tpl_conds = set(meta.get("conditions", []))
    cli_conds = set(client_conditions or [])
    if tpl_conds and cli_conds:
        overlap = tpl_conds & cli_conds
        if overlap:
            pct = len(overlap) / len(cli_conds)
            score += int(pct * 50)
            reasons.append(f"🩺 Παθήσεις: {', '.join(overlap)}")
    elif not tpl_conds and not cli_conds:
        score += 20  # generic template, generic client — neutral match
        reasons.append("Γενικό πρότυπο")

    return score, reasons


# ═══════════════════════════════════════════════════════════
# SMART LOAD WITH AUTO-SCALE
# ═══════════════════════════════════════════════════════════

def load_template_into_plan(template_value, target_kcal: float = None,
                            auto_scale: bool = False) -> dict:
    """
    Φορτώνει template στο weekly_plan format (dict day → DataFrame).
    Αν auto_scale=True και target_kcal δοσμένο, κάνει proportional scaling.
    """
    data = _get_data(template_value)
    weekly_plan = {}

    for day in DAYS:
        rows = data.get(day, [])
        if rows:
            df = pd.DataFrame(rows)
            df["ID"] = [str(uuid.uuid4()) for _ in range(len(df))]
            for c in COLS:
                if c not in df.columns:
                    df[c] = "-"
            df = df[COLS]

            if auto_scale and target_kcal:
                df, _ = scale_day_proportional(df, target_kcal)

            weekly_plan[day] = df
        else:
            weekly_plan[day] = pd.DataFrame(columns=COLS)

    return weekly_plan


# ═══════════════════════════════════════════════════════════
# UI RENDERER — Smart Template Browser
# ═══════════════════════════════════════════════════════════

def render_template_browser(templates_db: dict, target_kcal: float, client_conditions: list,
                            on_load_callback):
    """
    Smart UI για browse/select/load templates.
    on_load_callback: function(weekly_plan_dict) που εφαρμόζει το loaded plan
                     στο st.session_state['weekly_plan'].
    """
    if not templates_db:
        st.info("Δεν υπάρχουν αποθηκευμένα πρότυπα. Δημιούργησε ένα μέσω Migration ή χειροκίνητα.")
        return

    # Score all templates against current client
    scored = []
    for name, tpl_value in templates_db.items():
        meta = _get_meta(tpl_value)
        score, reasons = score_template_match(meta, target_kcal, client_conditions)
        scored.append({
            "name":     name,
            "value":    tpl_value,
            "meta":     meta,
            "score":    score,
            "reasons":  reasons,
            "avg_kcal": calculate_template_kcal(tpl_value),
        })

    # Sort: best match first
    scored.sort(key=lambda x: x["score"], reverse=True)

    # ── Filter UI ─────────────────────────────────────────
    with st.expander("🔍 Φίλτρα", expanded=False):
        fc1, fc2 = st.columns(2)
        with fc1:
            filter_cuisine = st.multiselect("Τύπος διατροφής:",
                sorted({s["meta"].get("cuisine") for s in scored if s["meta"].get("cuisine")}),
                key="tpl_filter_cuisine")
        with fc2:
            filter_audience = st.multiselect("Στόχος πελάτη:",
                sorted({s["meta"].get("audience") for s in scored if s["meta"].get("audience")}),
                key="tpl_filter_audience")

    if filter_cuisine:
        scored = [s for s in scored if s["meta"].get("cuisine") in filter_cuisine]
    if filter_audience:
        scored = [s for s in scored if s["meta"].get("audience") in filter_audience]

    if not scored:
        st.warning("Κανένα template δεν ταιριάζει στα φίλτρα.")
        return

    # ── Top match highlight ───────────────────────────────
    if scored[0]["score"] >= 50:
        top = scored[0]
        st.success(
            f"💡 **Καλύτερο match:** `{top['name']}` "
            f"({top['score']}/100) — {' · '.join(top['reasons'])}"
        )

    st.markdown("##### 📚 Διαθέσιμα Πρότυπα")

    # ── Cards layout ──────────────────────────────────────
    for i, item in enumerate(scored):
        meta     = item["meta"]
        cuisine  = meta.get("cuisine", "—")
        audience = meta.get("audience", "—")
        conds    = meta.get("conditions", [])
        score    = item["score"]

        # Color border by score
        if score >= 70:    border = "#1a7f5a"
        elif score >= 40:  border = "#d97706"
        else:              border = "#cbd5e1"

        with st.container(border=False):
            st.markdown(
                f"<div style='border:1px solid {border};border-left:4px solid {border};"
                f"border-radius:8px;padding:12px 16px;margin-bottom:10px;background:#fff;'>"
                f"<div style='display:flex;justify-content:space-between;align-items:start;'>"
                f"<div style='flex:1;'>"
                f"<div style='font-weight:700;font-size:14px;color:#1b263b;'>{item['name']}</div>"
                f"<div style='font-size:11.5px;color:#64748b;margin-top:4px;'>"
                f"🍽️ {cuisine} · 🎯 {audience} · 🔥 {item['avg_kcal']:.0f} kcal/ημέρα"
                + (f" · 🩺 {', '.join(conds)}" if conds else "")
                + f"</div>"
                f"</div>"
                f"<div style='background:{border};color:#fff;padding:3px 10px;border-radius:12px;"
                f"font-size:11px;font-weight:700;align-self:start;'>{score}/100</div>"
                f"</div>"
                f"</div>",
                unsafe_allow_html=True
            )

            bcol1, bcol2, bcol3 = st.columns([2, 2, 1])
            with bcol1:
                if st.button(f"⬇️ Φόρτωση (αυτούσιο)", key=f"tpl_load_raw_{i}", use_container_width=True):
                    weekly_plan = load_template_into_plan(item["value"], auto_scale=False)
                    on_load_callback(weekly_plan)
                    st.success(f"Φορτώθηκε: {item['name']}")
                    st.rerun()
            with bcol2:
                if st.button(f"⚡ Φόρτωση + Auto-Scale ({int(target_kcal)} kcal)",
                             key=f"tpl_load_scaled_{i}", use_container_width=True, type="primary"):
                    weekly_plan = load_template_into_plan(item["value"],
                                                          target_kcal=target_kcal,
                                                          auto_scale=True)
                    on_load_callback(weekly_plan)
                    st.success(f"Φορτώθηκε & κλιμακώθηκε: {item['name']}")
                    st.rerun()
            with bcol3:
                if st.button("🗑️", key=f"tpl_del_{i}", help="Διαγραφή προτύπου"):
                    if "_confirm_del" not in st.session_state:
                        st.session_state["_confirm_del"] = item["name"]
                        st.warning(f"Πάτα ξανά για επιβεβαίωση διαγραφής: {item['name']}")
                    elif st.session_state["_confirm_del"] == item["name"]:
                        del templates_db[item["name"]]
                        del st.session_state["_confirm_del"]
                        st.rerun()
