"""
plan_generation.py — Βελτιωμένα AI plan generation features.
- Retry logic με αυστηρότερα prompts
- Variety post-processor (αν τρόφιμο εμφανίζεται >3x/εβδ., suggest replacement)
- Regenerate single day button
- Token counter
- "Use last plan as inspiration" mode
"""

import streamlit as st
import google.generativeai as genai
import pandas as pd
import json
import time
import uuid
from collections import Counter

DAYS = ["Δευτέρα","Τρίτη","Τετάρτη","Πέμπτη","Παρασκευή","Σάββατο","Κυριακή"]
COLS = ["ID","Γεύμα","Τρόφιμο","Ποσότητα_γρ","Θερμίδες","Πρωτεΐνη","Υδατάνθρακες","Λιπαρά"]


# ═══════════════════════════════════════════════════════════
# JSON CLEANING & RETRY LOGIC
# ═══════════════════════════════════════════════════════════

def clean_json_response(text: str):
    t = text.strip()
    if t.startswith("```json"): t = t[7:]
    elif t.startswith("```"):   t = t[3:]
    if t.endswith("```"):       t = t[:-3]
    return json.loads(t.strip())


def generate_with_retry(model, prompt: str, max_attempts: int = 3) -> tuple[list, dict]:
    """
    Generates JSON Array με retry logic.
    Returns (parsed_list, metadata_dict)
    metadata: {attempts, total_tokens, last_error}
    """
    last_error = None
    total_tokens = 0

    for attempt in range(max_attempts):
        try:
            # Stricter prompt on retry
            current_prompt = prompt
            if attempt > 0:
                current_prompt = (
                    "ΣΗΜΑΝΤΙΚΟ: Επέστρεψε ΑΥΣΤΗΡΑ έγκυρο JSON Array. "
                    "Όχι markdown, όχι ```json fences, όχι σχόλια. "
                    "Μόνο [{...},{...}].\n\n"
                ) + prompt

            res = model.generate_content(current_prompt)

            # Track tokens (Gemini returns usage_metadata)
            try:
                usage = getattr(res, "usage_metadata", None)
                if usage:
                    total_tokens += getattr(usage, "total_token_count", 0)
            except Exception:
                pass

            parsed = clean_json_response(res.text)
            if isinstance(parsed, list) and len(parsed) > 0:
                return parsed, {
                    "attempts":     attempt + 1,
                    "total_tokens": total_tokens,
                    "last_error":   None
                }
        except json.JSONDecodeError as e:
            last_error = f"JSON parse error: {e}"
        except Exception as e:
            last_error = str(e)

    raise Exception(f"Generation failed after {max_attempts} attempts: {last_error}")


# ═══════════════════════════════════════════════════════════
# VARIETY CHECK (Pure code)
# ═══════════════════════════════════════════════════════════

def analyze_variety(weekly_plan: dict, threshold: int = 4) -> dict:
    """
    Analyzes food repetition across the week.
    Returns: {
        'overused':    list[(food, count)],     # τρόφιμα >threshold φορές
        'unique_count': int,
        'total_entries': int,
        'variety_score': float                   # 0-100
    }
    """
    all_foods = []
    for day in DAYS:
        df = weekly_plan.get(day, pd.DataFrame())
        if not df.empty and "Τρόφιμο" in df.columns:
            all_foods.extend(df["Τρόφιμο"].dropna().tolist())

    if not all_foods:
        return {"overused": [], "unique_count": 0, "total_entries": 0, "variety_score": 0}

    counter = Counter(all_foods)
    overused = [(food, cnt) for food, cnt in counter.most_common() if cnt > threshold]
    unique_count = len(counter)
    variety_score = round(unique_count / len(all_foods) * 100, 1)

    return {
        "overused":      overused,
        "unique_count":  unique_count,
        "total_entries": len(all_foods),
        "variety_score": variety_score,
    }


def render_variety_report(weekly_plan: dict):
    """Inline UI block for variety stats."""
    stats = analyze_variety(weekly_plan)
    if stats["total_entries"] == 0:
        return

    score = stats["variety_score"]
    if score >= 70:
        color, msg = "#1a7f5a", "Εξαιρετική ποικιλία"
    elif score >= 50:
        color, msg = "#d97706", "Μέτρια ποικιλία"
    else:
        color, msg = "#dc2626", "Χαμηλή ποικιλία — επανάληψη τροφίμων"

    c1, c2, c3 = st.columns(3)
    c1.markdown(
        f"<div style='background:#f8f9fa;border-radius:8px;padding:10px;text-align:center;border-left:3px solid {color};'>"
        f"<div style='font-size:10px;color:#64748b;text-transform:uppercase;letter-spacing:1px;'>Variety Score</div>"
        f"<div style='font-size:24px;font-weight:800;color:{color};'>{score}%</div>"
        f"<div style='font-size:11px;color:#666;'>{msg}</div></div>",
        unsafe_allow_html=True
    )
    c2.markdown(
        f"<div style='background:#f8f9fa;border-radius:8px;padding:10px;text-align:center;'>"
        f"<div style='font-size:10px;color:#64748b;text-transform:uppercase;letter-spacing:1px;'>Μοναδικά Τρόφιμα</div>"
        f"<div style='font-size:24px;font-weight:800;color:#1b263b;'>{stats['unique_count']}</div>"
        f"<div style='font-size:11px;color:#666;'>από {stats['total_entries']} καταχωρήσεις</div></div>",
        unsafe_allow_html=True
    )
    c3.markdown(
        f"<div style='background:#f8f9fa;border-radius:8px;padding:10px;text-align:center;'>"
        f"<div style='font-size:10px;color:#64748b;text-transform:uppercase;letter-spacing:1px;'>Επαναλαμβανόμενα</div>"
        f"<div style='font-size:24px;font-weight:800;color:{'#dc2626' if stats['overused'] else '#1a7f5a'};'>{len(stats['overused'])}</div>"
        f"<div style='font-size:11px;color:#666;'>τρόφιμα >4 φορές</div></div>",
        unsafe_allow_html=True
    )

    if stats["overused"]:
        with st.expander(f"⚠️ Επαναλαμβανόμενα τρόφιμα ({len(stats['overused'])})", expanded=False):
            for food, cnt in stats["overused"]:
                st.markdown(f"• **{food}** — εμφανίζεται **{cnt} φορές** στην εβδομάδα")


# ═══════════════════════════════════════════════════════════
# REGENERATE SINGLE DAY
# ═══════════════════════════════════════════════════════════

def render_regenerate_day_ui(model, base_prompt_context: str, target_cals: float):
    """Drop-in UI για 'Regenerate Day X' βαλμένο μετά το weekly overview."""
    st.markdown("##### 🔄 Επαναδημιουργία Μίας Ημέρας")
    rg_col1, rg_col2 = st.columns([3, 1])
    with rg_col1:
        rg_day = st.selectbox("Επιλογή Ημέρας:", DAYS, key="rg_day_select", label_visibility="collapsed")
    with rg_col2:
        if st.button("🔄 Regenerate", use_container_width=True, key="rg_btn"):
            with st.spinner(f"Επαναδημιουργία {rg_day}..."):
                try:
                    prompt = (
                        base_prompt_context +
                        f"\nΗμέρα: {rg_day}. Επέστρεψε JSON Array για ΜΟΝΟ αυτή την ημέρα. "
                        f"Στόχος: {target_cals} kcal. Schema: "
                        "[{'Γεύμα':'...','Τρόφιμο':'...','Ποσότητα_γρ':100,'Θερμίδες':100,"
                        "'Πρωτεΐνη':10,'Υδατάνθρακες':10,'Λιπαρά':5}]"
                    )
                    parsed, meta = generate_with_retry(model, prompt)
                    df_new = pd.DataFrame(parsed)
                    df_new["ID"] = [str(uuid.uuid4()) for _ in range(len(df_new))]
                    for c in COLS:
                        if c not in df_new.columns:
                            df_new[c] = "-"
                    st.session_state["weekly_plan"][rg_day] = df_new[COLS]
                    st.success(f"✅ {rg_day} ανανεώθηκε ({meta['attempts']} προσπάθειες, {meta['total_tokens']} tokens).")
                    time.sleep(1)
                    st.rerun()
                except Exception as e:
                    st.error(f"Σφάλμα: {e}")
