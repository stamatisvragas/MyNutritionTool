import streamlit as st
import pandas as pd
import json
import os
import datetime
import plotly.graph_objects as go

ADHERENCE_FILE = "adherence.json"

DAYS_GR   = ["Δευτέρα","Τρίτη","Τετάρτη","Πέμπτη","Παρασκευή","Σάββατο","Κυριακή"]
ALL_MEALS = ["Πρωινό","Δεκατιανό","Μεσημεριανό","Απογευματινό","Βραδινό","Προ-υπνικό σνακ","Προ-προπονητικό","Μετα-προπονητικό"]

def load_adherence_db():
    if os.path.exists(ADHERENCE_FILE):
        with open(ADHERENCE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_adherence_db(db):
    with open(ADHERENCE_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)

# ── Α. ΣΥΜΜΟΡΦΩΣΗ ΠΛΑΝΟΥ ──────────────────────────────────────────────
def score_meal_compliance(planned_foods: list, logged_foods: list):
    if not planned_foods:
        return None
    if not logged_foods:
        return 0.0
    logged_names = [lf.get("Τρόφιμο", "").lower() for lf in logged_foods]
    matches = sum(
        1 for pf in planned_foods
        if any(pf.lower() in ln or ln in pf.lower() for ln in logged_names)
    )
    return round((matches / len(planned_foods)) * 100, 1)

def score_day_compliance(day_plan_df, day_log):
    scores = []
    for meal in ALL_MEALS:
        planned = day_plan_df[day_plan_df["Γεύμα"] == meal]["Τρόφιμο"].tolist() \
                  if not day_plan_df.empty else []
        logged  = day_log.get(meal, [])
        s = score_meal_compliance(planned, logged)
        if s is not None:
            scores.append(s)
    return round(sum(scores) / len(scores), 1) if scores else None

# ── Β. LOGGING SCORE ───────────────────────────────────────────────────
def calc_logging_stats(client_data, week_keys, weekly_plan):
    per_day = []
    total_planned = 0
    total_logged  = 0
    days_any_log  = 0

    for day_gr, date_key in zip(DAYS_GR, week_keys):
        day_plan = weekly_plan.get(day_gr, pd.DataFrame())
        day_log  = client_data.get(date_key, {})
        planned_meals_today = day_plan["Γεύμα"].unique().tolist() if not day_plan.empty else []
        planned_count = len(planned_meals_today)
        logged_count  = sum(1 for meal in planned_meals_today if day_log.get(meal))
        if logged_count > 0:
            days_any_log += 1
        total_planned += planned_count
        total_logged  += logged_count
        per_day.append({
            "day": day_gr, "date_key": date_key,
            "planned_count": planned_count, "logged_count": logged_count,
            "pct": round(logged_count / planned_count * 100) if planned_count else 0,
        })

    return {
        "total_planned_meals": total_planned,
        "total_logged_meals":  total_logged,
        "days_any_log":        days_any_log,
        "per_day":             per_day,
        "logging_pct":         round(total_logged / total_planned * 100) if total_planned else 0,
        "streak":              _calc_streak(client_data),
    }

def _calc_streak(client_data):
    streak = 0
    d = datetime.date.today()
    for _ in range(365):
        key = d.strftime("%Y-%m-%d")
        if any(v for v in client_data.get(key, {}).values() if v):
            streak += 1
            d -= datetime.timedelta(days=1)
        else:
            break
    return streak

def badge(score):
    if score is None:  return "⚪", "#e9ecef"
    if score >= 80:    return "🟢", "#d4edda"
    if score >= 50:    return "🟡", "#fff3cd"
    return                    "🔴", "#f8d7da"

def get_week_dates(ref=None):
    if ref is None:
        ref = datetime.date.today()
    mon = ref - datetime.timedelta(days=ref.weekday())
    return [mon + datetime.timedelta(days=i) for i in range(7)]

# ══════════════════════════════════════════════════════════════════════
# MAIN UI
# ══════════════════════════════════════════════════════════════════════
def render_adherence_ui(client_name, weekly_plan, target_cals, food_db):
    if not client_name or client_name.strip() == "":
        st.info("Φορτώστε πρώτα έναν πελάτη από το CRM.")
        return

    adherence_db = load_adherence_db()
    if client_name not in adherence_db:
        adherence_db[client_name] = {}
    client_data = adherence_db[client_name]
    food_list = food_db["Τρόφιμο"].dropna().tolist() if "Τρόφιμο" in food_db.columns else []

    # WEEK SELECTOR
    ref_date   = st.date_input("📅 Εβδομάδα αναφοράς:", datetime.date.today(), key="adh_date")
    week_dates = get_week_dates(ref_date)
    week_keys  = [d.strftime("%Y-%m-%d") for d in week_dates]
    week_label = f"{week_dates[0].strftime('%d/%m')} – {week_dates[6].strftime('%d/%m/%Y')}"
    st.caption(f"Εβδομάδα: **{week_label}**  ·  Πελάτης: **{client_name}**")

    # PRE-COMPUTE
    day_compliance = []
    for day_gr, date_key in zip(DAYS_GR, week_keys):
        dp = weekly_plan.get(day_gr, pd.DataFrame())
        dl = client_data.get(date_key, {})
        day_compliance.append(score_day_compliance(dp, dl))

    valid_comp  = [s for s in day_compliance if s is not None]
    weekly_comp = round(sum(valid_comp) / len(valid_comp), 1) if valid_comp else 0.0
    log_stats   = calc_logging_stats(client_data, week_keys, weekly_plan)

    # ── PANEL Α: ΣΥΜΜΟΡΦΩΣΗ ΠΛΑΝΟΥ ────────────────────────────────────
    st.markdown("### 📋 Συμμόρφωση Πλάνου")
    st.caption("Πόσο ακριβώς ακολούθησε ο ασθενής αυτό που είχε οριστεί.")

    cols7 = st.columns(7)
    for col, day_gr, score, date in zip(cols7, DAYS_GR, day_compliance, week_dates):
        em, color = badge(score)
        label = f"{score:.0f}%" if score is not None else "—"
        dot   = "·" if date == datetime.date.today() else ""
        with col:
            st.markdown(
                f"<div style='text-align:center;background:{color};border-radius:10px;"
                f"padding:10px 2px;border:1px solid #dee2e6;'>"
                f"<div style='font-size:18px;'>{em}</div>"
                f"<div style='font-size:11px;font-weight:700;color:#333;'>{dot}{day_gr[:3]}</div>"
                f"<div style='font-size:10.5px;color:#666;'>{date.strftime('%d/%m')}</div>"
                f"<div style='font-size:15px;font-weight:800;color:#222;margin-top:2px;'>{label}</div>"
                f"</div>", unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    comp_color = "#1a7f5a" if weekly_comp >= 80 else "#d97706" if weekly_comp >= 50 else "#dc2626"
    low_days   = sum(1 for s in day_compliance if s is not None and s < 50)

    for col, val, label, color in zip(
        st.columns(3),
        [f"{weekly_comp:.0f}%", f"{len(valid_comp)}/7", str(low_days)],
        ["Εβδ. Συμμόρφωση Πλάνου", "Ημέρες με Πλάνο & Δεδομένα", "Ημέρες <50% Συμμόρφωσης"],
        [comp_color, "#1b263b", "#dc2626"]
    ):
        with col:
            st.markdown(
                f"<div style='background:#f8f9fa;border-radius:10px;padding:14px;"
                f"text-align:center;border:1px solid #e2e6ed;'>"
                f"<div style='font-size:10px;font-weight:700;letter-spacing:1px;"
                f"text-transform:uppercase;color:#64748b;'>{label}</div>"
                f"<div style='font-size:34px;font-weight:800;color:{color};"
                f"line-height:1.1;margin-top:4px;'>{val}</div></div>", unsafe_allow_html=True)

    st.markdown("---")

    # ── PANEL Β: LOGGING SCORE ─────────────────────────────────────────
    st.markdown("### ⭐ Logging Score — Συνέπεια Καταγραφής")
    st.caption("Πόσο τακτικά κατέγραψε ο ασθενής — ανεξάρτητα από συμμόρφωση.")

    cols7b = st.columns(7)
    for col, pd_info, date in zip(cols7b, log_stats["per_day"], week_dates):
        logged  = pd_info["logged_count"]
        planned = pd_info["planned_count"]
        if planned == 0:         color = "#e9ecef"; label = "—"
        elif logged == 0:        color = "#f8d7da"; label = f"0/{planned}"
        elif logged == planned:  color = "#d4edda"; label = f"{logged}/{planned}"
        else:                    color = "#fff3cd"; label = f"{logged}/{planned}"
        dot = "·" if date == datetime.date.today() else ""
        with col:
            st.markdown(
                f"<div style='text-align:center;background:{color};border-radius:10px;"
                f"padding:10px 2px;border:1px solid #dee2e6;'>"
                f"<div style='font-size:11px;font-weight:700;color:#333;'>{dot}{pd_info['day'][:3]}</div>"
                f"<div style='font-size:10.5px;color:#666;'>{date.strftime('%d/%m')}</div>"
                f"<div style='font-size:14px;font-weight:800;color:#222;margin-top:4px;'>{label}</div>"
                f"<div style='font-size:10px;color:#555;'>γεύματα</div></div>", unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    streak    = log_stats["streak"]
    streak_em = "🔥" if streak >= 3 else "📅"
    log_color = "#1a7f5a" if log_stats["logging_pct"] >= 80 else "#d97706" if log_stats["logging_pct"] >= 50 else "#dc2626"

    for col, val, label, color in zip(
        st.columns(4),
        [f"{log_stats['logging_pct']}%",
         f"{log_stats['total_logged_meals']}/{log_stats['total_planned_meals']}",
         f"{log_stats['days_any_log']}/7",
         f"{streak_em} {streak}"],
        ["Γεύματα Καταγεγραμμένα", "Σύνολο Γευμάτων", "Ημέρες ≥1 Καταγραφή", "Streak Ημερών"],
        [log_color, "#1b263b", "#415a77", "#1b263b"]
    ):
        with col:
            st.markdown(
                f"<div style='background:#f8f9fa;border-radius:10px;padding:12px;"
                f"text-align:center;border:1px solid #e2e6ed;'>"
                f"<div style='font-size:10px;font-weight:700;letter-spacing:1px;"
                f"text-transform:uppercase;color:#64748b;'>{label}</div>"
                f"<div style='font-size:28px;font-weight:800;color:{color};"
                f"line-height:1.1;margin-top:4px;'>{val}</div></div>", unsafe_allow_html=True)

    if streak >= 7:
        st.success(f"🏆 Εξαιρετικό! {client_name} έχει {streak} συνεχόμενες ημέρες καταγραφής!")
    elif streak >= 3:
        st.info(f"🔥 {streak} ημέρες σερί! Συνέχισε έτσι.")

    # TREND CHART
    all_scores = {}
    for date_key, day_data in client_data.items():
        try:
            d      = datetime.date.fromisoformat(date_key)
            day_gr = DAYS_GR[d.weekday()]
            dp     = weekly_plan.get(day_gr, pd.DataFrame())
            s      = score_day_compliance(dp, day_data)
            if s is not None:
                all_scores[date_key] = s
        except Exception:
            continue

    if len(all_scores) >= 3:
        st.markdown("---")
        st.markdown("#### 📈 Ιστορικό Συμμόρφωσης")
        sorted_items = sorted(all_scores.items())
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=[k for k, _ in sorted_items], y=[v for _, v in sorted_items],
            mode="lines+markers", line=dict(color="#1b263b", width=2),
            marker=dict(size=8, color=[
                "#1a7f5a" if v >= 80 else "#d97706" if v >= 50 else "#dc2626"
                for _, v in sorted_items
            ]),
        ))
        fig.add_hline(y=80, line_dash="dot", line_color="#1a7f5a",
                      annotation_text="Στόχος 80%", annotation_position="bottom right")
        fig.update_layout(height=180, margin=dict(t=10,b=10,l=10,r=10),
                          yaxis=dict(range=[0,105], ticksuffix="%"),
                          plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    st.markdown("---")

    # ── ΚΑΤΑΓΡΑΦΗ ΓΕΥΜΑΤΩΝ ────────────────────────────────────────────
    st.markdown("### 📝 Καταγραφή Γευμάτων")

    log_day_idx = st.selectbox(
        "Επιλογή Ημέρας:",
        range(7),
        format_func=lambda i: (
            f"{DAYS_GR[i]}  ({week_dates[i].strftime('%d/%m')})  —  "
            f"{log_stats['per_day'][i]['logged_count']}/"
            f"{log_stats['per_day'][i]['planned_count']} γεύματα καταγεγραμμένα"
        ),
        key="adh_log_day"
    )
    log_date_key = week_keys[log_day_idx]
    log_day_gr   = DAYS_GR[log_day_idx]

    if log_date_key not in client_data:
        client_data[log_date_key] = {}

    day_plan_df   = weekly_plan.get(log_day_gr, pd.DataFrame())
    planned_meals = day_plan_df["Γεύμα"].unique().tolist() if not day_plan_df.empty else []
    visible_meals = [m for m in ALL_MEALS if m in planned_meals or client_data[log_date_key].get(m)]

    if not visible_meals:
        st.info("Δεν υπάρχει πλάνο για αυτή την ημέρα.")

    for meal in visible_meals:
        planned_df   = day_plan_df[day_plan_df["Γεύμα"] == meal] if not day_plan_df.empty else pd.DataFrame()
        planned_list = planned_df["Τρόφιμο"].tolist()
        logged_list  = client_data[log_date_key].get(meal, [])
        ms           = score_meal_compliance(planned_list, logged_list)
        em, _        = badge(ms)
        log_status   = "✅ Καταγεγραμμένο" if logged_list else "⬜ Μη καταγεγραμμένο"
        score_txt    = f" — {ms:.0f}% συμμόρφωση" if ms is not None else ""

        with st.expander(f"{em}  {meal}  ·  {log_status}{score_txt}",
                         expanded=(bool(logged_list) or ms == 0)):
            lc, rc = st.columns(2)

            with lc:
                st.markdown("**📋 Πλάνο:**")
                if not planned_df.empty:
                    for _, row in planned_df.iterrows():
                        st.markdown(
                            f"<div style='padding:4px 8px;background:#f0f4f8;border-radius:5px;"
                            f"margin-bottom:4px;font-size:12.5px;'>"
                            f"• {row['Τρόφιμο']} — <b>{int(row.get('Ποσότητα_γρ',0))}g</b>"
                            f" 🔥{int(row.get('Θερμίδες',0))}kcal</div>", unsafe_allow_html=True)
                else:
                    st.caption("Κανένα τρόφιμο στο πλάνο.")

            with rc:
                st.markdown("**✅ Τι έφαγε:**")
                if logged_list:
                    for j, lf in enumerate(logged_list):
                        d1, d2, d3 = st.columns([4, 2, 1])
                        d1.write(f"• {lf.get('Τρόφιμο','')}")
                        d2.write(f"{lf.get('Ποσότητα_γρ',0)}g")
                        if d3.button("❌", key=f"del_{log_date_key}_{meal}_{j}"):
                            client_data[log_date_key][meal].pop(j)
                            adherence_db[client_name] = client_data
                            save_adherence_db(adherence_db)
                            st.rerun()
                else:
                    st.caption("Δεν έχει καταχωρηθεί τίποτα.")

                a1, a2, a3 = st.columns([4, 2, 1])
                with a1:
                    new_food = st.selectbox("", ["— επιλογή —"] + food_list,
                                            key=f"af_{log_date_key}_{meal}",
                                            label_visibility="collapsed")
                with a2:
                    new_qty = st.number_input("g", 1, 2000, 100,
                                              key=f"aq_{log_date_key}_{meal}",
                                              label_visibility="collapsed")
                with a3:
                    st.write("")
                    if st.button("➕", key=f"add_{log_date_key}_{meal}") and new_food != "— επιλογή —":
                        if meal not in client_data[log_date_key]:
                            client_data[log_date_key][meal] = []
                        client_data[log_date_key][meal].append(
                            {"Τρόφιμο": new_food, "Ποσότητα_γρ": new_qty})
                        adherence_db[client_name] = client_data
                        save_adherence_db(adherence_db)
                        st.rerun()

            if not planned_df.empty:
                if st.button("⚡ Ακολούθησε πλήρως το πλάνο",
                             key=f"copy_{log_date_key}_{meal}", use_container_width=True):
                    client_data[log_date_key][meal] = [
                        {"Τρόφιμο": row["Τρόφιμο"], "Ποσότητα_γρ": int(row.get("Ποσότητα_γρ",100))}
                        for _, row in planned_df.iterrows()
                    ]
                    adherence_db[client_name] = client_data
                    save_adherence_db(adherence_db)
                    st.rerun()

    st.markdown("---")

    # ── AI INSIGHTS ───────────────────────────────────────────────────
    st.markdown("### 🧠 AI Insights")

    if log_stats["total_logged_meals"] < 3:
        st.info("Καταχωρήστε δεδομένα τουλάχιστον 2–3 ημερών για AI insights.")
    else:
        if st.button("✨ Ανάλυση Συνέπειας με AI", type="primary",
                     use_container_width=True, key="adh_ai"):
            lines = [
                f"Πελάτης: {client_name}",
                f"Συμμόρφωση πλάνου: {weekly_comp:.0f}%",
                f"Logging score: {log_stats['logging_pct']}% "
                f"({log_stats['total_logged_meals']}/{log_stats['total_planned_meals']} γεύματα)",
                f"Streak: {log_stats['streak']} ημέρες", ""
            ]
            for day_gr, date_key, comp_score, log_info in zip(
                DAYS_GR, week_keys, day_compliance, log_stats["per_day"]
            ):
                day_log = client_data.get(date_key, {})
                lines.append(
                    f"▸ {day_gr} — Συμμόρφωση: {comp_score if comp_score is not None else '—'}%"
                    f" | Κατέγραψε: {log_info['logged_count']}/{log_info['planned_count']} γεύματα"
                )
                for meal in ALL_MEALS:
                    dp      = weekly_plan.get(day_gr, pd.DataFrame())
                    planned = dp[dp["Γεύμα"] == meal]["Τρόφιμο"].tolist() if not dp.empty else []
                    logged  = [lf["Τρόφιμο"] for lf in day_log.get(meal, [])]
                    if planned or logged:
                        lines.append(f"   {meal}: Πλάνο={planned or '—'} | Έφαγε={logged or '—'}")

            prompt = f"""Είσαι κλινικός διαιτολόγος. Αναλύεις τη συμμόρφωση ασθενούς.
ΣΗΜΑΝΤΙΚΟ: Διαχώρισε "Συμμόρφωση Πλάνου" (έφαγε αυτό που είχε οριστεί;) 
από "Logging Score" (κατέγραψε τακτικά;). Είναι δύο διαφορετικά πράγματα.

{chr(10).join(lines)}

Γράψε στα ελληνικά με markdown headers:
## Αξιολόγηση Εβδομάδας
2-3 προτάσεις.
## Μοτίβα που Παρατηρούνται
Bullets: ποια γεύματα παραλείπει, ποιες ημέρες είναι χειρότερες, τι τρώει αντί για το πλάνο.
## Συστάσεις για τον Διαιτολόγο
2-3 συγκεκριμένες ενέργειες.
## Μήνυμα Επιβράβευσης για τον Ασθενή
1 πρόταση που αναγνωρίζει την προσπάθεια καταγραφής ανεξάρτητα από συμμόρφωση."""

            with st.spinner("Ανάλυση..."):
                try:
                    import google.generativeai as genai
                    insight_model = genai.GenerativeModel("gemini-flash-latest")
                    res = insight_model.generate_content(prompt)
                    st.markdown(res.text)
                except Exception as e:
                    st.error(f"Σφάλμα AI: {e}")

    st.markdown("---")
    if st.button("📥 Λήψη Αναφοράς HTML", use_container_width=True, key="adh_export"):
        rows = ""
        for day_gr, date_key, comp_score, log_info in zip(
            DAYS_GR, week_keys, day_compliance, log_stats["per_day"]
        ):
            em, color = badge(comp_score)
            comp_txt  = f"{comp_score:.0f}%" if comp_score is not None else "—"
            log_txt   = f"{log_info['logged_count']}/{log_info['planned_count']}"
            day_log   = client_data.get(date_key, {})
            meal_rows = ""
            for meal in ALL_MEALS:
                dp      = weekly_plan.get(day_gr, pd.DataFrame())
                planned = ", ".join(dp[dp["Γεύμα"] == meal]["Τρόφιμο"].tolist()) if not dp.empty else "—"
                logged  = ", ".join([lf["Τρόφιμο"] for lf in day_log.get(meal, [])]) or "—"
                ms      = score_meal_compliance(
                    dp[dp["Γεύμα"] == meal]["Τρόφιμο"].tolist() if not dp.empty else [],
                    day_log.get(meal, []))
                if planned == "—" and logged == "—":
                    continue
                ms_txt = f"{ms:.0f}%" if ms is not None else "—"
                meal_rows += (
                    f"<tr><td style='padding:4px 10px;font-size:12px;color:#555;'>{meal}</td>"
                    f"<td style='padding:4px 10px;font-size:12px;'>{planned}</td>"
                    f"<td style='padding:4px 10px;font-size:12px;'>{logged}</td>"
                    f"<td style='padding:4px 10px;font-size:12px;text-align:center;'>{ms_txt}</td></tr>"
                )
            rows += (
                f"<tr style='background:{color};'>"
                f"<td style='padding:8px 12px;font-weight:700;'>{em} {day_gr}</td>"
                f"<td style='padding:8px 12px;'>{datetime.date.fromisoformat(date_key).strftime('%d/%m/%Y')}</td>"
                f"<td style='padding:8px 12px;font-weight:700;text-align:center;'>{comp_txt}</td>"
                f"<td style='padding:8px 12px;text-align:center;'>{log_txt} γεύματα</td></tr>" + meal_rows
            )

        html_report = f"""<!DOCTYPE html><html><head><meta charset='UTF-8'>
<style>body{{font-family:sans-serif;padding:40px;max-width:900px;}}
table{{border-collapse:collapse;width:100%;}}
th{{background:#1b263b;color:#fff;padding:8px 12px;text-align:left;font-size:12px;}}
td{{border-bottom:1px solid #eee;vertical-align:top;}}
h2{{color:#1b263b;}} .kpi{{display:inline-block;background:#f4f6f9;border-radius:8px;
padding:12px 20px;margin:0 8px 16px 0;text-align:center;}}
.kpi .val{{font-size:28px;font-weight:800;color:#1b263b;}}
.kpi .lbl{{font-size:11px;color:#64748b;text-transform:uppercase;letter-spacing:1px;}}</style>
</head><body>
<h2>Αναφορά Συνέπειας Διαιτολογίου</h2>
<p><b>Πελάτης:</b> {client_name} | <b>Εβδομάδα:</b> {week_label}</p>
<div>
<div class='kpi'><div class='val'>{weekly_comp:.0f}%</div><div class='lbl'>Συμμόρφωση Πλάνου</div></div>
<div class='kpi'><div class='val'>{log_stats['logging_pct']}%</div><div class='lbl'>Logging Score</div></div>
<div class='kpi'><div class='val'>{log_stats['total_logged_meals']}/{log_stats['total_planned_meals']}</div><div class='lbl'>Γεύματα Καταγεγραμμένα</div></div>
<div class='kpi'><div class='val'>{log_stats['days_any_log']}/7</div><div class='lbl'>Ημέρες Καταγραφής</div></div>
</div>
<table><thead><tr><th>Ημέρα</th><th>Ημερομηνία</th><th>Συμμόρφωση</th><th>Καταγραφή</th></tr></thead>
<tbody>{rows}</tbody></table>
<p style='font-size:11px;color:#aaa;margin-top:30px;'>Δημιουργήθηκε από Pro Nutrition Suite</p>
</body></html>"""
        st.download_button("📥 Λήψη", html_report,
            f"{client_name}_Adherence_{week_dates[0].strftime('%d%m%Y')}.html",
            "text/html", key="adh_dl")