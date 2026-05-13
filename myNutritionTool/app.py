import streamlit as st
import google.generativeai as genai
import pandas as pd
import json
import os
import datetime
import uuid
import time
import base64
import plotly.graph_objects as go
from PIL import Image
from clinical_master import render_clinical_ui, build_clinical_prompt
from clinical_food_filter import (
    filter_foods_by_conditions,
    render_filter_report,
    render_limits_editor,
    load_limits,
)
from adherence_tracker import render_adherence_ui
from auto_scale        import render_auto_scale_ui
from plan_migration    import render_migration_ui
from template_manager  import render_template_browser, load_template_into_plan
from plan_generation   import generate_with_retry, render_variety_report, render_regenerate_day_ui
from calculator        import render_macro_breakdown, render_preset_selector, render_goal_adjuster, render_formula_selector, render_editable_macros
from manual_edit_tools import render_copy_meal_ui, render_swap_suggestion, render_duplicate_day_ui
from db_manager        import render_full_db_editor, render_csv_import_ui
from smart_sample      import smart_sample_db, render_sample_report
from serving_formatter import format_food_line, aggregate_for_shopping, build_serving_hint_for_ai

# ================= CUSTOM CSS =================
st.set_page_config(page_title="Pro Nutrition Suite", layout="wide", initial_sidebar_state="expanded")
st.markdown("""
<style>
    /* ═══════════════════════════════════════════ */
    /*  FONTS & RESET                              */
    /* ═══════════════════════════════════════════ */
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=DM+Serif+Display&display=swap');

    html, body, [class*="css"], button, input, select, textarea {
        font-family: 'Inter', -apple-system, sans-serif !important;
        -webkit-font-smoothing: antialiased;
    }

    /* Hide Streamlit chrome */
    #MainMenu, footer, .stAppDeployButton, header[data-testid="stHeader"] {
        visibility: hidden !important;
        height: 0 !important;
    }

    /* Page background */
    .stApp {
        background: linear-gradient(180deg, #fafbfc 0%, #f4f6f9 100%);
    }
    .main .block-container {
        padding-top: 2rem !important;
        padding-bottom: 4rem !important;
        max-width: 1400px;
    }

    /* ═══════════════════════════════════════════ */
    /*  TYPOGRAPHY                                  */
    /* ═══════════════════════════════════════════ */
    h1 {
        font-family: 'DM Serif Display', serif !important;
        font-weight: 400 !important;
        color: #0d1b2a !important;
        font-size: 34px !important;
        letter-spacing: -0.5px !important;
        margin-bottom: 6px !important;
    }
    h2 {
        font-weight: 700 !important;
        color: #1b263b !important;
        letter-spacing: -0.3px !important;
        font-size: 22px !important;
    }
    h3 {
        font-weight: 700 !important;
        color: #1b263b !important;
        font-size: 17px !important;
        margin-top: 18px !important;
    }
    h4, h5 {
        font-weight: 600 !important;
        color: #1b263b !important;
    }

    /* Section dividers */
    hr {
        margin: 24px 0 !important;
        border: none !important;
        height: 1px !important;
        background: linear-gradient(90deg, transparent, #e2e6ed 50%, transparent) !important;
    }

    /* ═══════════════════════════════════════════ */
    /*  BUTTONS                                     */
    /* ═══════════════════════════════════════════ */
    .stButton > button {
        border-radius: 8px !important;
        font-weight: 600 !important;
        font-size: 13.5px !important;
        padding: 8px 16px !important;
        border: 1px solid #e2e6ed !important;
        background: #ffffff !important;
        color: #1b263b !important;
        transition: all 0.18s cubic-bezier(0.4, 0, 0.2, 1) !important;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04) !important;
        letter-spacing: -0.1px !important;
    }
    .stButton > button:hover {
        transform: translateY(-1px) !important;
        box-shadow: 0 4px 12px rgba(15, 23, 42, 0.10) !important;
        border-color: #cbd5e1 !important;
        background: #fafbfc !important;
    }
    .stButton > button:active {
        transform: translateY(0) !important;
    }

    /* PRIMARY button — Brand navy */
    .stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #1b263b 0%, #0d1b2a 100%) !important;
        color: #ffffff !important;
        border: none !important;
        box-shadow: 0 2px 8px rgba(27, 38, 59, 0.25), inset 0 1px 0 rgba(255,255,255,0.1) !important;
    }
    .stButton > button[kind="primary"]:hover {
        background: linear-gradient(135deg, #0d1b2a 0%, #000814 100%) !important;
        box-shadow: 0 6px 18px rgba(27, 38, 59, 0.40), inset 0 1px 0 rgba(255,255,255,0.1) !important;
    }

    /* Download button styling */
    .stDownloadButton > button {
        background: linear-gradient(135deg, #e8a838 0%, #d4961f 100%) !important;
        color: #1b263b !important;
        border: none !important;
        font-weight: 700 !important;
        box-shadow: 0 2px 8px rgba(232, 168, 56, 0.30) !important;
    }
    .stDownloadButton > button:hover {
        box-shadow: 0 6px 18px rgba(232, 168, 56, 0.45) !important;
        transform: translateY(-1px) !important;
    }

    /* ═══════════════════════════════════════════ */
    /*  INPUTS — Refined                            */
    /* ═══════════════════════════════════════════ */
    .stTextInput input,
    .stNumberInput input,
    .stTextArea textarea,
    .stDateInput input,
    .stSelectbox div[data-baseweb="select"] > div,
    .stMultiSelect div[data-baseweb="select"] > div {
        border-radius: 7px !important;
        border: 1px solid #d8dde6 !important;
        background: #ffffff !important;
        font-size: 13.5px !important;
        transition: all 0.15s ease !important;
    }
    .stTextInput input:focus,
    .stNumberInput input:focus,
    .stTextArea textarea:focus,
    .stDateInput input:focus {
        border-color: #1b263b !important;
        box-shadow: 0 0 0 3px rgba(27, 38, 59, 0.10) !important;
        outline: none !important;
    }
    .stTextInput label,
    .stNumberInput label,
    .stTextArea label,
    .stSelectbox label,
    .stMultiSelect label,
    .stDateInput label,
    .stRadio label,
    .stCheckbox label {
        font-size: 12.5px !important;
        font-weight: 600 !important;
        color: #475569 !important;
        margin-bottom: 4px !important;
    }

    /* ═══════════════════════════════════════════ */
    /*  CARDS / CONTAINERS                          */
    /* ═══════════════════════════════════════════ */
    div[data-testid="stForm"] {
        background: #ffffff !important;
        border-radius: 14px !important;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04), 0 8px 24px rgba(15, 23, 42, 0.04) !important;
        border: 1px solid #eef0f4 !important;
        padding: 24px !important;
    }
    /* st.container(border=True) */
    div[data-testid="stVerticalBlockBorderWrapper"] {
        border-radius: 12px !important;
        border: 1px solid #eef0f4 !important;
        background: #ffffff !important;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.03) !important;
    }

    /* Expanders */
    .streamlit-expanderHeader,
    div[data-testid="stExpander"] > details > summary {
        background: #ffffff !important;
        border: 1px solid #eef0f4 !important;
        border-radius: 8px !important;
        font-weight: 600 !important;
        font-size: 13.5px !important;
        color: #1b263b !important;
        transition: all 0.15s !important;
    }
    div[data-testid="stExpander"] > details > summary:hover {
        background: #fafbfc !important;
        border-color: #cbd5e1 !important;
    }
    div[data-testid="stExpander"] > details[open] > summary {
        border-radius: 8px 8px 0 0 !important;
    }
    div[data-testid="stExpander"] > details > div {
        border: 1px solid #eef0f4 !important;
        border-top: none !important;
        border-radius: 0 0 8px 8px !important;
        background: #fafbfc !important;
    }

    /* ═══════════════════════════════════════════ */
    /*  SIDEBAR — High contrast                    */
    /* ═══════════════════════════════════════════ */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0d1b2a 0%, #1b263b 100%) !important;
        border-right: none !important;
    }
    [data-testid="stSidebar"] h1,
    [data-testid="stSidebar"] h2,
    [data-testid="stSidebar"] h3,
    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] span,
    [data-testid="stSidebar"] div {
        color: #ffffff !important;
    }
    [data-testid="stSidebar"] h1 {
        font-family: 'DM Serif Display', serif !important;
        font-size: 26px !important;
        color: #ffffff !important;
    }
    [data-testid="stSidebar"] .stRadio > label {
        color: rgba(255,255,255,0.55) !important;
        font-size: 11px !important;
        text-transform: uppercase !important;
        letter-spacing: 1.8px !important;
        font-weight: 700 !important;
        margin-bottom: 12px !important;
    }
    [data-testid="stSidebar"] .stRadio > div {
        gap: 6px !important;
    }
    [data-testid="stSidebar"] [role="radiogroup"] label {
        background: rgba(255,255,255,0.04) !important;
        border: 1px solid rgba(255,255,255,0.08) !important;
        padding: 11px 14px !important;
        border-radius: 8px !important;
        transition: all 0.2s !important;
        cursor: pointer !important;
        margin: 0 !important;
    }
    [data-testid="stSidebar"] [role="radiogroup"] label * {
        color: rgba(255,255,255,0.85) !important;
        font-weight: 500 !important;
        font-size: 14px !important;
    }
    [data-testid="stSidebar"] [role="radiogroup"] label:hover {
        background: rgba(255,255,255,0.10) !important;
        border-color: rgba(255,255,255,0.20) !important;
        transform: translateX(2px) !important;
    }
    [data-testid="stSidebar"] [role="radiogroup"] label:hover * {
        color: #ffffff !important;
    }
    [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {
        background: linear-gradient(135deg, rgba(232,168,56,0.25) 0%, rgba(232,168,56,0.15) 100%) !important;
        border: 1px solid rgba(232,168,56,0.55) !important;
        box-shadow: 0 0 0 1px rgba(232,168,56,0.20), 0 4px 12px rgba(0,0,0,0.20) !important;
    }
    [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) * {
        color: #ffd97a !important;
        font-weight: 700 !important;
    }
    [data-testid="stSidebar"] [role="radiogroup"] label > div:first-child {
        display: none !important;
    }
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"],
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"] * {
        color: rgba(255,255,255,0.45) !important;
        font-size: 10.5px !important;
    }
    [data-testid="stSidebar"] hr {
        background: rgba(255,255,255,0.10) !important;
        margin: 16px 0 !important;
    }

    /* ═══════════════════════════════════════════ */
    /*  METRICS                                     */
    /* ═══════════════════════════════════════════ */
    [data-testid="stMetric"] {
        background: #ffffff !important;
        border: 1px solid #eef0f4 !important;
        border-radius: 10px !important;
        padding: 14px 16px !important;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.03) !important;
    }
    [data-testid="stMetricLabel"] {
        font-size: 11px !important;
        font-weight: 600 !important;
        color: #64748b !important;
        text-transform: uppercase !important;
        letter-spacing: 0.8px !important;
    }
    [data-testid="stMetricValue"] {
        font-size: 26px !important;
        font-weight: 800 !important;
        color: #1b263b !important;
        line-height: 1.1 !important;
    }

    /* ═══════════════════════════════════════════ */
    /*  TABS                                        */
    /* ═══════════════════════════════════════════ */
    .stTabs [data-baseweb="tab-list"] {
        gap: 4px !important;
        border-bottom: 1px solid #e2e6ed !important;
        margin-bottom: 16px !important;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 6px 6px 0 0 !important;
        padding: 10px 18px !important;
        font-weight: 600 !important;
        font-size: 13px !important;
        color: #64748b !important;
        background: transparent !important;
        border: none !important;
    }
    .stTabs [data-baseweb="tab"]:hover {
        background: #f4f6f9 !important;
        color: #1b263b !important;
    }
    .stTabs [data-baseweb="tab"][aria-selected="true"] {
        color: #1b263b !important;
        background: #ffffff !important;
        border-bottom: 2px solid #e8a838 !important;
    }

    /* ═══════════════════════════════════════════ */
    /*  ALERTS / TOASTS                             */
    /* ═══════════════════════════════════════════ */
    div[data-testid="stAlert"] {
        border-radius: 10px !important;
        border: none !important;
        padding: 12px 18px !important;
        font-weight: 500 !important;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05) !important;
    }
    /* Success: green */
    div[data-testid="stAlert"][data-baseweb="notification"][kind="success"],
    div[role="alert"]:has(svg[fill="currentColor"]) {
        background: #ecfdf5 !important;
    }

    /* ═══════════════════════════════════════════ */
    /*  TABLES & DATAFRAME                          */
    /* ═══════════════════════════════════════════ */
    .stDataFrame, [data-testid="stDataFrame"], .stDataEditor {
        border-radius: 10px !important;
        overflow: hidden !important;
        border: 1px solid #eef0f4 !important;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04) !important;
    }

    /* ═══════════════════════════════════════════ */
    /*  PROGRESS BARS                               */
    /* ═══════════════════════════════════════════ */
    .stProgress > div > div > div > div {
        background: linear-gradient(90deg, #1b263b 0%, #415a77 100%) !important;
        border-radius: 4px !important;
    }
    .stProgress > div > div > div {
        background: #eef0f4 !important;
        border-radius: 4px !important;
        height: 8px !important;
    }

    /* ═══════════════════════════════════════════ */
    /*  CAPTIONS & SECONDARY TEXT                   */
    /* ═══════════════════════════════════════════ */
    .stCaption, [data-testid="stCaptionContainer"] {
        color: #64748b !important;
        font-size: 12.5px !important;
        line-height: 1.55 !important;
    }

    /* ═══════════════════════════════════════════ */
    /*  RADIO / CHECKBOX  styling                   */
    /* ═══════════════════════════════════════════ */
    .stRadio > div {
        gap: 8px !important;
    }
    .stRadio [role="radiogroup"] label {
        background: #ffffff !important;
        border: 1px solid #e2e6ed !important;
        padding: 8px 14px !important;
        border-radius: 7px !important;
        transition: all 0.15s !important;
        cursor: pointer !important;
    }
    .stRadio [role="radiogroup"] label:hover {
        border-color: #1b263b !important;
        background: #fafbfc !important;
    }

    /* ═══════════════════════════════════════════ */
    /*  POLISHED TOOLTIPS / POPOVERS                */
    /* ═══════════════════════════════════════════ */
    [data-baseweb="tooltip"] {
        background: #1b263b !important;
        color: #ffffff !important;
        font-size: 12px !important;
        border-radius: 6px !important;
        padding: 8px 12px !important;
        box-shadow: 0 4px 12px rgba(15, 23, 42, 0.25) !important;
    }

    /* ═══════════════════════════════════════════ */
    /*  COLOR PICKER                                */
    /* ═══════════════════════════════════════════ */
    .stColorPicker > div > div {
        border-radius: 7px !important;
        border: 1px solid #d8dde6 !important;
    }

    /* ═══════════════════════════════════════════ */
    /*  SCROLLBARS                                  */
    /* ═══════════════════════════════════════════ */
    ::-webkit-scrollbar {
        width: 10px;
        height: 10px;
    }
    ::-webkit-scrollbar-track {
        background: transparent;
    }
    ::-webkit-scrollbar-thumb {
        background: #cbd5e1;
        border-radius: 10px;
        border: 2px solid transparent;
        background-clip: padding-box;
    }
    ::-webkit-scrollbar-thumb:hover {
        background: #94a3b8;
        background-clip: padding-box;
    }
</style>
""", unsafe_allow_html=True)

# ================= API & MODELS =================
API_KEY = "AIzaSyBPSQCauXdLgFJNw11EKivF4tgSLVbqCcY"
genai.configure(api_key=API_KEY)

FOOD_CATEGORIES = ["Πρωτεΐνες", "Λίπη", "Υδατάνθρακες", "Φρέσκα τρόφιμα (Λαχανικά/Φρούτα)", "Γαλακτοκομικά", "Βότανα & Μπαχαρικά", "Ελληνικά Πιάτα", "Σνακ & Ροφήματα", "Ροφήματα", "Αλκοολούχα", "Έτοιμα/Μαγειρευτά", "Συνταγές", "Άλλο"]
MEAL_HINTS = {
    "Προ-προπονητικό":  "💡 Εστίασε σε εύπεπτους υδατάνθρακες. Κράτα χαμηλά τις φυτικές ίνες και τα λιπαρά.",
    "Μετα-προπονητικό": "💡 Εστίασε σε γρήγορη πηγή πρωτεΐνης και απλούς υδατάνθρακες για αναπλήρωση γλυκογόνου.",
    "Προ-υπνικό σνακ":  "💡 Εστίασε σε πρωτεΐνη αργής πέψης (π.χ. καζεΐνη, cottage) ή λίγα καλά λιπαρά.",
}

def safe_float(val):
    if pd.isna(val) or val == 'None' or val is None: return 0.0
    try: return float(str(val).replace(',', '.').strip())
    except ValueError: return 0.0

def get_image_base64(uploaded_file):
    if uploaded_file is not None:
        bytes_data = uploaded_file.getvalue()
        return f"data:{uploaded_file.type};base64,{base64.b64encode(bytes_data).decode()}"
    return None

def clean_json_response(text):
    t = text.strip()
    if t.startswith("```json"): t = t[7:]
    elif t.startswith("```"):   t = t[3:]
    if t.endswith("```"):       t = t[:-3]
    return json.loads(t.strip())

def quality_badge(actual_kcal, target_kcal):
    if target_kcal <= 0: return "⚪", 0.0
    dev = (actual_kcal - target_kcal) / target_kcal * 100
    if abs(dev) <= 5:  return "🟢", dev
    elif abs(dev) <= 10: return "🟡", dev
    else: return "🔴", dev

def render_quality_validation(target_kcal):
    has_any = any(not st.session_state['weekly_plan'][d].empty for d in DAYS)
    if not has_any: return
    st.markdown("### 📊 Quality Validation — Έλεγχος Θερμίδων")
    cols = st.columns(7)
    red_days = []
    for i, day in enumerate(DAYS):
        df = st.session_state['weekly_plan'][day]
        actual = pd.to_numeric(df['Θερμίδες'], errors='coerce').sum() if not df.empty else 0
        badge, dev = quality_badge(actual, target_kcal)
        if badge == "🔴": red_days.append(day)
        with cols[i]:
            st.metric(label=day[:3], value=f"{badge} {int(actual)}", delta=f"{dev:+.1f}%", delta_color="off")
    if not red_days:
        st.success(f"✅ Όλες οι ημέρες εντός ±5% (target: {int(target_kcal)} kcal)")
    elif all(quality_badge(pd.to_numeric(st.session_state['weekly_plan'][d]['Θερμίδες'], errors='coerce').sum(), target_kcal)[0] != "🔴" for d in DAYS if not st.session_state['weekly_plan'][d].empty):
        st.warning(f"⚠️ Μερικές ημέρες σε ±10%: {', '.join(red_days)}")
    else:
        st.error(f"🔴 Ημέρες με απόκλιση >10%: {', '.join(red_days)} — Εκτέλεσε Auto-Scale")

# ================= ΒΑΣΗ ΤΡΟΦΙΜΩΝ =================
DB_FILE = "foods.xlsx"
if not os.path.exists(DB_FILE):
    pd.DataFrame(columns=["Κατηγορία","Τρόφιμο","Θερμίδες","Πρωτεΐνη","Υδατάνθρακες","Λιπαρά"]).to_excel(DB_FILE, index=False)

try:
    food_db = pd.read_excel(DB_FILE)
    food_db.columns = food_db.columns.str.strip()
    if 'Κατηγορία' not in food_db.columns: food_db.insert(0, 'Κατηγορία', 'Άλλο')
    col_mapping = {}
    for c in food_db.columns:
        cl = c.lower()
        if 'κατηγ' in cl or 'category' in cl:  col_mapping[c] = 'Κατηγορία'
        elif 'τροφ' in cl or 'όνομα' in cl or 'name' in cl: col_mapping[c] = 'Τρόφιμο'
        elif 'θερμ' in cl or 'kcal' in cl or 'cal' in cl:   col_mapping[c] = 'Θερμίδες'
        elif 'πρωτ' in cl or 'prot' in cl:      col_mapping[c] = 'Πρωτεΐνη'
        elif 'υδατ' in cl or 'carb' in cl:      col_mapping[c] = 'Υδατάνθρακες'
        elif 'λιπ'  in cl or 'fat'  in cl:      col_mapping[c] = 'Λιπαρά'
    food_db.rename(columns=col_mapping, inplace=True)
    db_text   = food_db.to_string(index=False)
    food_list = food_db['Τρόφιμο'].dropna().tolist() if 'Τρόφιμο' in food_db.columns else []
except Exception:
    food_db   = pd.DataFrame(columns=["Κατηγορία","Τρόφιμο","Θερμίδες","Πρωτεΐνη","Υδατάνθρακες","Λιπαρά"])
    db_text   = ""
    food_list = []

# ================= JSON FILES =================
CLIENTS_FILE, BRANDS_FILE, NOTES_FILE, COMBOS_FILE, RECIPES_FILE, TEMPLATES_FILE = (
    "clients.json","brands.json","notes.json","combos.json","recipes.json","templates.json"
)

def load_json(fp, default):
    if os.path.exists(fp):
        with open(fp,"r",encoding="utf-8") as f: return json.load(f)
    return default

def save_json(fp, data):
    with open(fp,"w",encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, indent=4)

clients_db  = load_json(CLIENTS_FILE,  {})
brands_db   = load_json(BRANDS_FILE,   {})
notes_db    = load_json(NOTES_FILE,    {"Ενυδάτωση": "💧 Καταναλώστε τουλάχιστον 2.5 - 3 λίτρα νερό ημερησίως."})
combos_db   = load_json(COMBOS_FILE,   {})
recipes_db  = load_json(RECIPES_FILE,  {})
templates_db= load_json(TEMPLATES_FILE,{})

# ================= SESSION STATE =================
default_state = {
    "c_name": "", "c_gender": "Άνδρας", "c_age": 30, "c_weight": 75.0,
    "c_height": 175, "c_activity": "Μέτρια (1.55)", "c_target_cals": 2000,
    "c_protein_g": 1.8, "c_fat_percent": 30, "c_history": "", "c_dislikes": "",
    "c_notes": "", "primary_color": "#1b263b", "secondary_color": "#0d1b2a",
    "brand_logo": None, "dietitian_name": "Σταμάτης Βράγκας",
    "current_recipe_items": [],
    "selected_conditions": [],   # ← ΝΕΟ
}
for k, v in default_state.items():
    if k not in st.session_state: st.session_state[k] = v

plan_model = genai.GenerativeModel(
    model_name="gemini-flash-latest",
    system_instruction="Είσαι ένας κορυφαίος κλινικός διαιτολόγος. Το αποτέλεσμα σου πρέπει να είναι ένα έγκυρο JSON Array.",
    generation_config={"response_mime_type": "application/json"}
)
recipe_ai_model = genai.GenerativeModel(
    model_name="gemini-flash-latest",
    generation_config={"response_mime_type": "application/json"}
)

DAYS     = ["Δευτέρα","Τρίτη","Τετάρτη","Πέμπτη","Παρασκευή","Σάββατο","Κυριακή"]
ALL_MEALS= ["Πρωινό","Δεκατιανό","Μεσημεριανό","Απογευματινό","Βραδινό","Προ-υπνικό σνακ","Προ-προπονητικό","Μετα-προπονητικό"]
COLS     = ["ID","Γεύμα","Τρόφιμο","Ποσότητα_γρ","Θερμίδες","Πρωτεΐνη","Υδατάνθρακες","Λιπαρά"]

if 'weekly_plan' not in st.session_state:
    st.session_state['weekly_plan'] = {day: pd.DataFrame(columns=COLS) for day in DAYS}

def sort_day_plan(day):
    df = st.session_state['weekly_plan'][day]
    if not df.empty:
        meal_dict = {m: i for i, m in enumerate(ALL_MEALS)}
        df['Sort_Order'] = df['Γεύμα'].map(meal_dict).fillna(99)
        df = df.sort_values('Sort_Order').drop(columns=['Sort_Order']).reset_index(drop=True)
        st.session_state['weekly_plan'][day] = df

# ================= SIDEBAR =================
with st.sidebar:
    st.image("https://cdn-icons-png.flaticon.com/512/2964/2964514.png", width=60)
    st.title("Pro Dietitian")
    st.markdown("---")
    app_mode = st.radio("Πλοήγηση:", [
    "🍏 Εργαστήριο Πλάνων",
    "📈 Adherence Tracker",
    "⚙️ Βάση Τροφίμων",
    "🍳 Μηχανή Συνταγών",
    "🎨 Ρυθμίσεις & Branding"
])
    st.markdown("---")
    st.caption("Έκδοση 10.12.7 - Clinical Rules Edition")

# =============================================================================
# ΔΩΜΑΤΙΟ: ΜΗΧΑΝΗ ΣΥΝΤΑΓΩΝ
# =============================================================================
if app_mode == "🍳 Μηχανή Συνταγών":
    st.title("🍳 Μηχανή Συνταγών (Recipe Engine)")
    recipe_mode = st.radio(
        "Επιλογή Τρόπου Καταχώρησης:",
        ["Αυτόματος Υπολογισμός (Από έτοιμα Υλικά)","Χειροκίνητη Καταχώρηση","🪄 AI Magic Import (Από Εικόνα/Κείμενο)"],
        horizontal=True
    )
    st.markdown("---")

    if recipe_mode == "🪄 AI Magic Import (Από Εικόνα/Κείμενο)":
        col_ai1, col_ai2 = st.columns([1.5,1])
        with col_ai1:
            st.subheader("1. Εισαγωγή Πηγής")
            ai_text      = st.text_area("Επικόλληση Κειμένου:", height=120, placeholder="Επικολλήστε το κείμενο εδώ...")
            st.markdown("**Ή εναλλακτικά:**")
            ai_images    = st.file_uploader("Ανεβάστε Screenshots:", type=["png","jpg","jpeg"], accept_multiple_files=True, key="ai_magic_imgs")
            st.markdown("---")
            ai_cover_image = st.file_uploader("Εικόνα Πιάτου (Προαιρετικό):", type=["png","jpg","jpeg"], key="ai_cover_img")
        with col_ai2:
            st.subheader("2. Υπολογισμός & Μακροθρεπτικά")
            override_macros = st.checkbox("✍️ Γνωρίζω τα μακροθρεπτικά (Παράκαμψη AI)")
            ov_cals = ov_prot = ov_carbs = ov_fat = 0.0
            if override_macros:
                cc1,cc2,cc3,cc4 = st.columns(4)
                ov_cals  = cc1.number_input("Θερμίδες",   min_value=0.0, step=1.0)
                ov_prot  = cc2.number_input("Πρωτεΐνη",   min_value=0.0, step=0.1)
                ov_carbs = cc3.number_input("Υδατάνθρακες",min_value=0.0, step=0.1)
                ov_fat   = cc4.number_input("Λιπαρά",      min_value=0.0, step=0.1)
            st.write("")
            if st.button("✨ Δημιουργία Συνταγής", type="primary", use_container_width=True):
                if not ai_text.strip() and not ai_images:
                    st.error("Βάλτε κείμενο ή ανεβάστε screenshot!")
                else:
                    with st.spinner("Το AI αναλύει τη συνταγή..."):
                        try:
                            if override_macros:
                                prompt = """Είσαι διατροφολόγος. 1. Βρες Όνομα. 2. Υλικά. 3. Εκτέλεση. ΜΗΝ υπολογίσεις θερμίδες/μακροθρεπτικά. Βάλε 0 σε όλα. Επέστρεψε ΜΟΝΟ JSON: {"Όνομα":"...","Υλικά":"...","Εκτέλεση":"...","Θερμίδες_ανά_100g":0,"Πρωτεΐνη_ανά_100g":0,"Υδατάνθρακες_ανά_100g":0,"Λιπαρά_ανά_100g":0}"""
                            else:
                                prompt = """Είσαι διατροφολόγος. 1. Βρες Όνομα. 2. Υλικά. 3. Εκτέλεση. 4. Υπολόγισε συνολικά μακροθρεπτικά, υπέθεσε απώλεια υγρασίας 15% και βρες μακροθρεπτικά ΑΝΑ 100g τελικού μαγειρεμένου. Επέστρεψε ΜΟΝΟ JSON: {"Όνομα":"...","Υλικά":"...","Εκτέλεση":"...","Θερμίδες_ανά_100g":150,"Πρωτεΐνη_ανά_100g":10.5,"Υδατάνθρακες_ανά_100g":5.2,"Λιπαρά_ανά_100g":3.1}"""
                            contents = [prompt]
                            if ai_text.strip(): contents.append(f"Κείμενο: {ai_text}")
                            if ai_images:
                                for img_file in ai_images: contents.append(Image.open(img_file))
                            res      = recipe_ai_model.generate_content(contents)
                            res_data = clean_json_response(res.text)
                            r_name   = str(res_data.get("Όνομα","AI Συνταγή")).strip()
                            if r_name in food_db['Τρόφιμο'].values: r_name += " (Από AI)"
                            new_food_row = pd.DataFrame([{
                                "Κατηγορία": "Συνταγές", "Τρόφιμο": r_name,
                                "Θερμίδες":   ov_cals  if override_macros else safe_float(res_data.get("Θερμίδες_ανά_100g",0)),
                                "Πρωτεΐνη":   ov_prot  if override_macros else safe_float(res_data.get("Πρωτεΐνη_ανά_100g",0)),
                                "Υδατάνθρακες":ov_carbs if override_macros else safe_float(res_data.get("Υδατάνθρακες_ανά_100g",0)),
                                "Λιπαρά":     ov_fat   if override_macros else safe_float(res_data.get("Λιπαρά_ανά_100g",0)),
                            }])
                            st.session_state['temp_db'] = pd.concat([food_db, new_food_row], ignore_index=True)
                            st.session_state['temp_db'].to_excel(DB_FILE, index=False)
                            recipes_db[r_name] = {
                                "ingredients": res_data.get("Υλικά",""),
                                "instructions": res_data.get("Εκτέλεση",""),
                                "image": get_image_base64(ai_cover_image) if ai_cover_image else None,
                            }
                            save_json(RECIPES_FILE, recipes_db)
                            st.success("🎉 Αποθηκεύτηκε!"); time.sleep(2); st.rerun()
                        except Exception as e: st.error(f"Σφάλμα AI: {e}")

    elif recipe_mode == "Αυτόματος Υπολογισμός (Από έτοιμα Υλικά)":
        col_rec1, col_rec2 = st.columns([1.5,1])
        with col_rec1:
            cr_add1,cr_add2,cr_add3 = st.columns([3,1.5,1.5])
            with cr_add1: rec_food = st.selectbox("Αναζήτηση:", food_list, key="rec_food")
            with cr_add2: rec_qty  = st.number_input("Γραμμάρια", 1, 5000, 100, 10, key="rec_qty")
            with cr_add3:
                st.write("")
                if st.button("➕ Προσθήκη", use_container_width=True) and rec_food:
                    st.session_state.current_recipe_items.append({"Τρόφιμο": rec_food,"Ποσότητα_γρ": rec_qty}); st.rerun()
            sum_cals=sum_prot=sum_carbs=sum_fat=sum_weight=0
            if st.session_state.current_recipe_items:
                st.markdown("---")
                for idx, item in enumerate(st.session_state.current_recipe_items):
                    food_info = food_db[food_db['Τρόφιμο']==item['Τρόφιμο']].iloc[0]
                    ratio = item['Ποσότητα_γρ']/100.0
                    i_cals = safe_float(food_info.get("Θερμίδες",0))*ratio
                    sum_cals+=i_cals; sum_prot+=safe_float(food_info.get("Πρωτεΐνη",0))*ratio
                    sum_carbs+=safe_float(food_info.get("Υδατάνθρακες",0))*ratio
                    sum_fat+=safe_float(food_info.get("Λιπαρά",0))*ratio
                    sum_weight+=item['Ποσότητα_γρ']
                    ci1,ci2,ci3 = st.columns([4,2,1])
                    ci1.write(f"• {item['Τρόφιμο']}"); ci2.write(f"{item['Ποσότητα_γρ']}g (🔥 {int(i_cals)}kcal)")
                    if ci3.button("❌", key=f"del_rec_{idx}"): st.session_state.current_recipe_items.pop(idx); st.rerun()
        with col_rec2:
            with st.container(border=True):
                r_name         = st.text_input("Όνομα Συνταγής:")
                r_cooked_weight= st.number_input("Βάρος ΑΦΟΥ μαγειρευτεί:", min_value=1, value=max(1,int(sum_weight)))
                r_instructions = st.text_area("Οδηγίες:", height=150)
                r_image        = st.file_uploader("Εικόνα:", type=["png","jpg","jpeg"], key="auto_img")
                if st.button("💾 Αποθήκευση", type="primary", use_container_width=True):
                    if r_name and st.session_state.current_recipe_items and r_name not in food_db['Τρόφιμο'].values:
                        ratio_100 = 100.0/r_cooked_weight
                        new_food_row = pd.DataFrame([{
                            "Κατηγορία":"Συνταγές","Τρόφιμο":r_name.strip(),
                            "Θερμίδες":round(sum_cals*ratio_100,1),"Πρωτεΐνη":round(sum_prot*ratio_100,1),
                            "Υδατάνθρακες":round(sum_carbs*ratio_100,1),"Λιπαρά":round(sum_fat*ratio_100,1),
                        }])
                        st.session_state['temp_db'] = pd.concat([food_db,new_food_row],ignore_index=True)
                        st.session_state['temp_db'].to_excel(DB_FILE,index=False)
                        recipes_db[r_name.strip()] = {"ingredients":st.session_state.current_recipe_items,"instructions":r_instructions,"image":get_image_base64(r_image) if r_image else None}
                        save_json(RECIPES_FILE,recipes_db); st.session_state.current_recipe_items=[]
                        st.success("Αποθηκεύτηκε!"); time.sleep(1.5); st.rerun()

    else:  # Χειροκίνητη
        col_m1,col_m2 = st.columns([1.5,1])
        with col_m1:
            m_name         = st.text_input("Όνομα:")
            m_ingredients  = st.text_area("Υλικά:", height=120)
            m_instructions = st.text_area("Εκτέλεση:", height=150)
            m_image        = st.file_uploader("Εικόνα:", type=["png","jpg"], key="man_img")
        with col_m2:
            with st.container(border=True):
                m_cals=st.number_input("Θερμ.",min_value=0.0); m_prot=st.number_input("Πρωτ.",min_value=0.0)
                m_carbs=st.number_input("Υδατ.",min_value=0.0); m_fat=st.number_input("Λιπ.",min_value=0.0)
                if st.button("💾 Αποθήκευση",type="primary",use_container_width=True) and m_name.strip() and m_name not in food_db['Τρόφιμο'].values:
                    new_food_row = pd.DataFrame([{"Κατηγορία":"Συνταγές","Τρόφιμο":m_name.strip(),"Θερμίδες":m_cals,"Πρωτεΐνη":m_prot,"Υδατάνθρακες":m_carbs,"Λιπαρά":m_fat}])
                    st.session_state['temp_db'] = pd.concat([food_db,new_food_row],ignore_index=True)
                    st.session_state['temp_db'].to_excel(DB_FILE,index=False)
                    recipes_db[m_name.strip()] = {"ingredients":m_ingredients,"instructions":m_instructions,"image":get_image_base64(m_image) if m_image else None}
                    save_json(RECIPES_FILE,recipes_db); st.success("Αποθηκεύτηκε!"); time.sleep(1.5); st.rerun()

    st.markdown("---")
    with st.expander("📚 Επεξεργασία / Διαχείριση Αποθηκευμένων Συνταγών", expanded=False):
        if recipes_db:
            edit_recipe_name = st.selectbox("Επιλέξτε Συνταγή:", ["-- Καμία Επιλογή --"]+list(recipes_db.keys()))
            if edit_recipe_name != "-- Καμία Επιλογή --":
                r_data    = recipes_db[edit_recipe_name]
                food_mask = food_db['Τρόφιμο']==edit_recipe_name
                current_cals=current_prot=current_carbs=current_fat=0.0
                if food_mask.any():
                    fi = food_db[food_mask].iloc[0]
                    current_cals=safe_float(fi.get("Θερμίδες",0)); current_prot=safe_float(fi.get("Πρωτεΐνη",0))
                    current_carbs=safe_float(fi.get("Υδατάνθρακες",0)); current_fat=safe_float(fi.get("Λιπαρά",0))
                with st.form(f"edit_form_{edit_recipe_name}"):
                    ce1,ce2 = st.columns([1,2])
                    with ce1:
                        if r_data.get('image'): st.image(r_data['image'], use_column_width=True)
                        new_cover = st.file_uploader("Αλλαγή Εικόνας:", type=["png","jpg"])
                        ed_cals=st.number_input("Θερμίδες",value=float(current_cals)); ed_prot=st.number_input("Πρωτεΐνη",value=float(current_prot))
                        ed_carbs=st.number_input("Υδατάνθρακες",value=float(current_carbs)); ed_fat=st.number_input("Λιπαρά",value=float(current_fat))
                    with ce2:
                        ed_ings  = st.text_area("Υλικά:", value="\n".join([f"- {i['Ποσότητα_γρ']}g {i['Τρόφιμο']}" for i in r_data['ingredients']]) if isinstance(r_data['ingredients'],list) else str(r_data['ingredients']), height=150)
                        ed_inst  = st.text_area("Εκτέλεση:", value=str(r_data.get('instructions','')), height=250)
                        submit_edits = st.form_submit_button("💾 Αποθήκευση Αλλαγών", type="primary", use_container_width=True)
                if submit_edits:
                    if food_mask.any():
                        st.session_state['temp_db'] = food_db.copy()
                        st.session_state['temp_db'].loc[food_mask,'Θερμίδες']=ed_cals; st.session_state['temp_db'].loc[food_mask,'Πρωτεΐνη']=ed_prot
                        st.session_state['temp_db'].loc[food_mask,'Υδατάνθρακες']=ed_carbs; st.session_state['temp_db'].loc[food_mask,'Λιπαρά']=ed_fat
                        st.session_state['temp_db'].to_excel(DB_FILE,index=False)
                    recipes_db[edit_recipe_name]['ingredients']=ed_ings; recipes_db[edit_recipe_name]['instructions']=ed_inst
                    if new_cover: recipes_db[edit_recipe_name]['image']=get_image_base64(new_cover)
                    save_json(RECIPES_FILE,recipes_db); st.success("Αποθηκεύτηκαν!"); time.sleep(1.5); st.rerun()
                if st.button("🗑️ Διαγραφή Συνταγής", type="secondary"):
                    del recipes_db[edit_recipe_name]
                    if food_mask.any(): st.session_state['temp_db']=food_db[~food_mask]; st.session_state['temp_db'].to_excel(DB_FILE,index=False)
                    save_json(RECIPES_FILE,recipes_db); st.success("Διαγράφηκε!"); time.sleep(1.5); st.rerun()

# =============================================================================
# ΔΩΜΑΤΙΟ: ΡΥΘΜΙΣΕΙΣ & BRANDING
# =============================================================================
elif app_mode == "🎨 Ρυθμίσεις & Branding":
    st.title("🎨 Εταιρική Ταυτότητα & Σημειώσεις")
    col_b1,col_b2 = st.columns(2)
    with col_b1:
        sel_brand = st.selectbox("Φόρτωση Προφίλ:", ["-- Νέο / Τρέχον Προφίλ --"]+list(brands_db.keys()))
        if st.button("📂 Φόρτωση", use_container_width=True) and sel_brand != "-- Νέο / Τρέχον Προφίλ --":
            b=brands_db[sel_brand]
            st.session_state['primary_color']=b.get('primary','#1b263b'); st.session_state['secondary_color']=b.get('secondary','#0d1b2a')
            st.session_state['brand_logo']=b.get('logo',None); st.session_state['dietitian_name']=b.get('dietitian_name','Σταμάτης Βράγκας'); st.rerun()
    with col_b2:
        new_brand_name = st.text_input("Όνομα Προφίλ:")
        if st.button("💾 Αποθήκευση Προφίλ", type="primary", use_container_width=True) and new_brand_name.strip():
            brands_db[new_brand_name]={"primary":st.session_state['primary_color'],"secondary":st.session_state['secondary_color'],"logo":st.session_state['brand_logo'],"dietitian_name":st.session_state['dietitian_name']}
            save_json(BRANDS_FILE,brands_db); st.success("Αποθηκεύτηκε!")
    c_color1,c_color2,c_name_col = st.columns([1,1,2])
    with c_color1: st.session_state['primary_color']   = st.color_picker("Βασικό Χρώμα",   st.session_state['primary_color'])
    with c_color2: st.session_state['secondary_color'] = st.color_picker("Δευτερεύον Χρώμα",st.session_state['secondary_color'])
    with c_name_col: st.session_state['dietitian_name'] = st.text_input("Όνομα Διαιτολόγου:", st.session_state.get('dietitian_name','Σταμάτης Βράγκας'))
    uploaded_logo = st.file_uploader("Ανεβάστε Λογότυπο:", type=["png","jpg","jpeg"])
    if uploaded_logo: st.session_state['brand_logo']=get_image_base64(uploaded_logo); st.success("Φορτώθηκε.")
    if st.session_state.get('brand_logo'): st.image(st.session_state['brand_logo'],width=150)
    st.markdown("---")
    edited_notes_df = st.data_editor(pd.DataFrame(list(notes_db.items()),columns=["Τίτλος","Περιεχόμενο"]),num_rows="dynamic",use_container_width=True)
    if st.button("💾 Αποθήκευση Σημειώσεων",type="primary"):
        clean_df = edited_notes_df.dropna(subset=["Τίτλος","Περιεχόμενο"]); clean_df=clean_df[clean_df["Τίτλος"].str.strip()!=""]
        save_json(NOTES_FILE,dict(zip(clean_df["Τίτλος"],clean_df["Περιεχόμενο"]))); st.success("Αποθηκεύτηκαν!"); time.sleep(1); st.rerun()
# ── ΚΛΙΝΙΚΑ ΟΡΙΑ ΦΙΛΤΡΩΝ ─────────────────────────────────────────────
    st.markdown("---")
    st.markdown("### 🔬 Κλινικά Όρια Φίλτρων Βάσης")
    st.caption(
        "Τα όρια αυτά καθορίζουν ποια τρόφιμα φιλτράρονται αυτόματα από τη βάση "
        "βάσει των παθήσεων του πελάτη (Pre-AI clinical filtering)."
    )
    render_limits_editor()

# =============================================================================
# ΔΩΜΑΤΙΟ: ΒΑΣΗ ΤΡΟΦΙΜΩΝ
# =============================================================================
elif app_mode == "📈 Adherence Tracker":
    st.title("📈 Adherence Tracker — Συνέπεια Διαιτολογίου")
    render_adherence_ui(
        client_name   = st.session_state.get("c_name", ""),
        weekly_plan   = st.session_state["weekly_plan"],
        target_cals   = st.session_state.get("c_target_cals", 2000),
        food_db       = food_db,
    )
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

# =============================================================================
# ΔΩΜΑΤΙΟ: ΕΡΓΑΣΤΗΡΙΟ ΠΛΑΝΩΝ
# =============================================================================
elif app_mode == "🍏 Εργαστήριο Πλάνων":
    st.title("🍏 Pro Nutrition Workspace")

    # ── CRM ──────────────────────────────────────────────────────────────────
    st.markdown("### 📋 Πελατολόγιο (CRM)")
    crm_col1,crm_col2 = st.columns(2)
    with crm_col1:
        selected_client = st.selectbox("Φόρτωση:",["-- Επιλέξτε Πελάτη --"]+list(clients_db.keys()),label_visibility="collapsed")
        if st.button("📂 Φόρτωση",use_container_width=True) and selected_client != "-- Επιλέξτε Πελάτη --":
            for k,v in clients_db[selected_client].items():
                if k != "selected_conditions": st.session_state[k] = v
            st.session_state.c_name = selected_client
            # ← ΝΕΟ: φόρτωση παθήσεων
            st.session_state["selected_conditions"] = clients_db[selected_client].get("selected_conditions",[])
            st.rerun()
    with crm_col2:
        new_name = st.text_input("Αποθήκευση ως:", key="c_name", label_visibility="collapsed", placeholder="Όνομα")
        if st.button("💾 Αποθήκευση Προφίλ",type="primary",use_container_width=True) and new_name.strip():
            clients_db[new_name] = {
                "c_gender":     st.session_state.c_gender,
                "c_age":        st.session_state.c_age,
                "c_weight":     st.session_state.c_weight,
                "c_height":     st.session_state.c_height,
                "c_activity":   st.session_state.c_activity,
                "c_target_cals":st.session_state.c_target_cals,
                "c_protein_g":  st.session_state.c_protein_g,
                "c_fat_percent":st.session_state.c_fat_percent,
                "c_history":    st.session_state.c_history,
                "c_dislikes":   st.session_state.c_dislikes,
                "selected_conditions": st.session_state.get("selected_conditions",[]),  # ← ΝΕΟ
            }
            save_json(CLIENTS_FILE,clients_db); st.success("Αποθηκεύτηκε!")

    st.markdown("---")

    # ── ΣΤΟΙΧΕΙΑ ΠΕΛΑΤΗ ──────────────────────────────────────────────────────
    st.markdown("### 1. Στοιχεία Πελάτη & Στόχοι")
    col1,col2,col3 = st.columns(3)
    with col1:
        gender   = st.selectbox("Φύλο",["Άνδρας","Γυναίκα"],key="c_gender")
        age      = st.number_input("Ηλικία",15,100,key="c_age")
        weight   = st.number_input("Βάρος (kg)",40.0,200.0,key="c_weight")
        height   = st.number_input("Ύψος (cm)",140,220,key="c_height")
        bmr_info = render_formula_selector(weight, height, age, gender)
        bmr      = bmr_info["bmr"]
        activity = st.selectbox("Δραστηριότητα",["Καθιστική (1.2)","Ελαφριά (1.375)","Μέτρια (1.55)","Έντονη (1.725)","Πολύ Έντονη (1.9)"],key="c_activity")
        act_mult = float(activity.split("(")[1].split(")")[0])
        tdee     = int(bmr*act_mult)
    with col2:
        st.info(f"📊 **BMR:** {int(bmr)} kcal | 🏃 **TDEE:** {tdee} kcal")
        g_c1,g_c2 = st.columns(2)
        with g_c1: goal_type    = st.selectbox("Στόχος:",["Συντήρηση","Απώλεια Βάρους","Αύξηση Βάρους"],index=0)
        with g_c2:
            rate_per_week = 0.0
            if goal_type!="Συντήρηση": rate_per_week=st.selectbox("Ρυθμός/Εβδ.",[0.25,0.5,0.75,1.0],format_func=lambda x:f"{x} kg",index=1)
        calc_cals = tdee
        if goal_type=="Απώλεια Βάρους": calc_cals=tdee-int((rate_per_week*7700)/7)
        elif goal_type=="Αύξηση Βάρους": calc_cals=tdee+int((rate_per_week*7700)/7)
        target_cals = st.number_input("Τελικός Στόχος Θερμίδων:",1000,6000,value=int(calc_cals))
        st.session_state.c_target_cals=target_cals; st.success(f"🎯 Τελικός Στόχος: {target_cals} kcal")
    with col3:
        st.markdown("**Μακροθρεπτικά:**")
        protein_g_kg   = st.number_input("Πρωτεΐνη (g/kg)",0.5,3.5,step=0.1,key="c_protein_g")
        target_protein = int(weight*protein_g_kg)
        fat_percent    = st.number_input("Λιπαρά (%)",10,80,step=5,key="c_fat_percent")
        protein_percent= round(((target_protein*4)/target_cals)*100) if target_cals>0 else 0
        carb_percent   = 100-protein_percent-fat_percent
        target_fat     = int((target_cals*(fat_percent/100))/9)
        target_carbs   = int((target_cals*(carb_percent/100))/4)
        macros_result = render_editable_macros(target_cals, weight)
        target_protein = macros_result["protein_g"]
        target_carbs   = macros_result["carbs_g"]
        target_fat     = macros_result["fat_g"]
        render_macro_breakdown(
            target_cals   = target_cals,
            weight        = weight,
            protein_g_kg  = st.session_state.get("c_protein_g", 1.8),
            fat_pct       = st.session_state.get("c_fat_percent", 30),
            activity_mult = act_mult,
        )
        render_preset_selector(weight)
        _adherence = None
        try:
            from adherence_tracker import load_adherence_db, score_day_compliance, get_week_dates, DAYS_GR as _DAYS_GR
            _adh_db = load_adherence_db()
            _client_data = _adh_db.get(st.session_state.get("c_name", ""), {})
            if _client_data:
                _week = get_week_dates()
                _scores = []
                for _d_gr, _d in zip(_DAYS_GR, _week):
                    _dp = st.session_state.get("weekly_plan", {}).get(_d_gr, pd.DataFrame())
                    _dl = _client_data.get(_d.strftime("%Y-%m-%d"), {})
                    _s = score_day_compliance(_dp, _dl)
                    if _s is not None:
                        _scores.append(_s)
                if _scores:
                    _adherence = sum(_scores) / len(_scores)
        except Exception:
            pass
        render_goal_adjuster(target_cals, weight, goal_type, _adherence)

    col_hist1,col_hist2 = st.columns(2)
    with col_hist1: history  = st.text_area("Ιατρικό Ιστορικό:", key="c_history")
    with col_hist2: dislikes = st.text_area("Αποφυγές:",         key="c_dislikes")

    # ── ΚΛΙΝΙΚΟ ΠΡΟΦΙΛ ← ΝΕΟ BLOCK ──────────────────────────────────────────
    st.markdown("---")
    clinical_block, active_conditions = render_clinical_ui()

    meals_list = st.multiselect("Ενεργά Γεύματα",ALL_MEALS,default=["Πρωινό","Δεκατιανό","Μεσημεριανό","Απογευματινό","Βραδινό"])
    meals_str  = ", ".join(meals_list)

    st.markdown("---")
    st.markdown("### 2. Πρότυπα & Εκκίνηση Πλάνου (AI Engine)")

    with st.expander("📂 Διαχείριση Πρότυπων & Migration", expanded=False):
        t_col1,t_col2 = st.columns(2)
        with t_col1:
            def _apply_template(weekly_plan_dict):
                st.session_state['weekly_plan'] = weekly_plan_dict
                for d in DAYS:
                    sort_day_plan(d)
            render_template_browser(
                templates_db      = templates_db,
                target_kcal       = target_cals,
                client_conditions = active_conditions,
                on_load_callback  = _apply_template,
            )
        with t_col2:
            render_migration_ui(food_db, templates_db, TEMPLATES_FILE, save_json)

    extra_global_prompt = st.text_area("🧠 Ειδικές Οδηγίες προς το AI:", placeholder="π.χ. Φρόντισε να υπάρχει ποικιλία στα κυρίως γεύματα...", height=80)

    system_rules = (
        "ΚΑΝΟΝΑΣ 1 — ΔΟΜΗ ΓΕΥΜΑΤΩΝ: Στα κυρίως γεύματα (Μεσημεριανό/Βραδινό), σπάς το πιάτο "
        "σε ΞΕΧΩΡΙΣΤΕΣ γραμμές (πρωτεΐνη + υδατάνθρακας + λαχανικό + λίπος). "
        "ΕΞΑΙΡΕΣΗ: τρόφιμα που ανήκουν στην κατηγορία 'Ελληνικά Πιάτα' (π.χ. Μουσακάς, Παστίτσιο, "
        "Γεμιστά, Σπανακόπιτα) είναι ολοκληρωμένα πιάτα — μπαίνουν ΩΣ ΕΝΑ line item, "
        "δεν σπάνε σε υλικά. Πρόσθεσε δίπλα μόνο σαλάτα ή ψωμί αν χρειάζεται.\n"
        "ΚΑΝΟΝΑΣ 2 — ΚΑΤΑΛΛΗΛΟΤΗΤΑ ΑΝΑ ΓΕΥΜΑ: "
        "Πρωινό/Δεκατιανό: γαλακτοκομικά, φρούτα, δημητριακά, αυγά, ψωμί, φυστικοβούτυρο — ΟΧΙ κρέας, ΟΧΙ ψάρι. "
        "Μεσημεριανό/Βραδινό: πρωτεΐνη (κρέας/ψάρι/όσπρια) + υδατάνθρακας + λαχανικά — ΟΧΙ κέικ, ΟΧΙ παγωτό. "
        "Δεκατιανό/Απογευματινό: φρούτα, γιαούρτι, ξηροί καρποί, κράκερ, μπάρα — μικρά και πρακτικά. "
        "Προ-υπνικό: πρωτεΐνη αργής πέψης (καζεΐνη, cottage, γιαούρτι) ή λίγοι ξηροί καρποί.\n"
        "ΚΑΝΟΝΑΣ 3 — ΑΛΚΟΟΛ: ΠΟΤΕ μην συμπεριλάβεις τρόφιμα από την κατηγορία 'Αλκοολούχα' "
        "εκτός αν ο διαιτολόγος το ζητήσει ρητά στις ειδικές οδηγίες.\n"
        "ΚΑΝΟΝΑΣ 4 — ΒΟΤΑΝΑ & ΜΠΑΧΑΡΙΚΑ: ΜΗΝ τα προσθέτεις στο πλάνο. Χρησιμοποιούνται μόνο "
        "για χειροκίνητη επιλογή από τον διαιτολόγο, όχι ως αυτόνομα γεύματα ή υλικά συνταγών.\n"
        "ΚΑΝΟΝΑΣ 5 — ΠΟΙΚΙΛΙΑ: Μην επαναλαμβάνεις το ίδιο κυρίως γεύμα (πρωτεΐνη) πάνω από 2 φορές "
        "την εβδομάδα. Ποικίλε ανάμεσα σε κρέας, ψάρι, όσπρια, αυγά.\n"
        "ΚΑΝΟΝΑΣ 6 — ΠΟΣΟΤΗΤΕΣ ΣΕ ΠΡΑΚΤΙΚΕΣ ΜΟΝΑΔΕΣ: Η βάση περιέχει 3 στήλες "
        "('Μονάδα Σερβιρίσματος', 'Γραμμάρια ανά Μονάδα', 'Στρογγυλοποίηση'). "
        "Όπου είναι ΣΥΜΠΛΗΡΩΜΕΝΕΣ, η Ποσότητα_γρ που θα βγάλεις ΠΡΕΠΕΙ να είναι "
        "καθαρό πολλαπλάσιο της 'Γραμμάρια ανά Μονάδα'. "
        "Παραδείγματα: Γιαούρτι (κεσεδάκι=200g) → προτίμα 100/200/300g όχι 220g. "
        "Αυγά (τεμάχιο=60g) → 60/120/180/240g. "
        "Ελαιόλαδο (κουταλιά=13g) → 13/26/39g. "
        "Ψωμί (φέτα=30g) → 30/60/90g. "
        "Μήλο (μέτριο=180g) → 90/180/270g. "
        "ΕΞΑΙΡΕΣΕΙΣ: τρόφιμα ΧΩΡΙΣ μονάδα (κρέατα/ψάρια χωρίς συγκεκριμένο serving, λαχανικά), "
        "βάλε ό,τι ποσότητα έχει κλινικό νόημα."
    )

    # ── PRE-AI CLINICAL FILTERING ─────────────────────────────────────────
    filtered_db, filter_report = filter_foods_by_conditions(food_db, active_conditions)

    if active_conditions:
        with st.expander(
            f"🔬 Κλινικό Φίλτρο Βάσης ({filter_report['total_kept']}/{filter_report['total_initial']} τρόφιμα)",
            expanded=False
        ):
            render_filter_report(filter_report)

    # ── SMART SAMPLING — όταν δεν υπάρχουν παθήσεις ───────────────────────
    # Αν έχουμε παθήσεις, στέλνουμε ΟΛΗ τη φιλτραρισμένη βάση (clinical filter δουλεύει).
    # Χωρίς παθήσεις, στέλνουμε weighted random sample (~120 τρόφιμα) για:
    # 1) τεράστια εξοικονόμηση tokens (~80%)
    # 2) μεγαλύτερη ποικιλία μεταξύ πλάνων (κάθε call → διαφορετικό sample)
    # 3) αυτόματο αποκλεισμό brands/μπαχαρικών/αλκοόλ από το AI
    if active_conditions:
        ai_db = filtered_db
    else:
        # Seed = hash(client_name + target_cals) → ίδιος πελάτης, ίδιο sample
        # στο ίδιο session. Νέος πελάτης ή νέος στόχος → νέο sample.
        sample_seed = hash(f"{st.session_state.get('c_name','')}_{target_cals}_{int(time.time()//3600)}") % (2**31)
        ai_db = smart_sample_db(filtered_db, seed=sample_seed)
        render_sample_report(ai_db, filtered_db)

    filtered_db_text = ai_db.to_string(index=False)

    # ── BASE PROMPT ───────────────────────────────────────────────────────
    base_prompt_context = (
        f"Πελάτης: {gender}, {weight}kg. Στόχος: {target_cals}kcal. Γεύματα: {meals_str}.\n"
        f"Ιατρικό Ιστορικό: {history}. Αποφυγές: {dislikes}.\n"
        f"{clinical_block}\n"
        f"{system_rules}\n"
        f"ΣΗΜΕΙΩΣΗ: Η ΒΑΣΗ ΕΧΕΙ ΗΔΗ ΦΙΛΤΡΑΡΙΣΤΕΙ ΑΥΤΟΜΑΤΑ ΓΙΑ ΤΙΣ ΠΑΘΗΣΕΙΣ ΤΟΥ ΠΕΛΑΤΗ. "
        f"Τα τρόφιμα (εκτός 'Αλκοολούχα') είναι ΗΔΗ κλινικά κατάλληλα. Μην ανησυχείς για κλινικούς περιορισμούς - "
        f"εστίασε στη σύνθεση ισορροπημένου πλάνου με τις σωστές ποσότητες.\n"
        f"ΟΔΗΓΙΕΣ: {extra_global_prompt}\n"
        f"ΒΑΣΗ (φιλτραρισμένη): {filtered_db_text}"
    )

    col_ai1,col_ai2,col_ai3 = st.columns(3)
    with col_ai1:
        target_day = st.selectbox("Ημέρα:",DAYS,key="ai_single_day",label_visibility="collapsed")
        if st.button("⚡ Μία Ημέρα",use_container_width=True):
            with st.spinner("Δημιουργία..."):
                try:
                    res=plan_model.generate_content(base_prompt_context+f"\nΗμέρα: {target_day}. Επέστρεψε JSON Array: [{{'Γεύμα':'...','Τρόφιμο':'...','Ποσότητα_γρ':100,'Θερμίδες':100,'Πρωτεΐνη':10,'Υδατάνθρακες':10,'Λιπαρά':5}}]")
                    parsed=clean_json_response(res.text)
                    df_new=pd.DataFrame(parsed); df_new['ID']=[str(uuid.uuid4()) for _ in range(len(df_new))]
                    st.session_state['weekly_plan'][target_day]=df_new; sort_day_plan(target_day); st.rerun()
                except Exception as e: st.error(f"Σφάλμα Μίας Ημέρας: {e}")
    with col_ai2:
        if st.button("✨ Δημιουργία 7 Ημερών (AI Master)",type="primary",use_container_width=True):
            with st.spinner("Σύνθεση 7 ημερών... (Περιμένετε)"):
                try:
                    res=plan_model.generate_content(base_prompt_context+f"\nΦτιάξε ΕΝΑ ενιαίο πλάνο για τις 7 Ημέρες ({', '.join(DAYS)}). Επέστρεψε ΕΝΑ JSON Array: [{{'Ημέρα':'Δευτέρα','Γεύμα':'...','Τρόφιμο':'...','Ποσότητα_γρ':100,'Θερμίδες':100,'Πρωτεΐνη':10,'Υδατάνθρακες':10,'Λιπαρά':5}}]. ΥΠΟΧΡΕΩΤΙΚΑ το κλειδί 'Ημέρα'.")
                    parsed=clean_json_response(res.text); df_new=pd.DataFrame(parsed)
                    if 'Ημέρα' in df_new.columns:
                        for d in DAYS:
                            day_data=df_new[df_new['Ημέρα']==d].copy()
                            if not day_data.empty:
                                day_data=day_data.drop(columns=['Ημέρα'],errors='ignore'); day_data['ID']=[str(uuid.uuid4()) for _ in range(len(day_data))]
                                for c in COLS:
                                    if c not in day_data.columns: day_data[c]="-"
                                st.session_state['weekly_plan'][d]=day_data[COLS]; sort_day_plan(d)
                        st.rerun()
                    else: st.error("Το AI δεν επέστρεψε τις ημέρες σωστά. Δοκιμάστε ξανά.")
                except Exception as e: st.error(f"Σφάλμα 7 Ημερών: {e}")
    with col_ai3:
        if st.button("🗑️ Καθαρισμός",use_container_width=True):
            st.session_state['weekly_plan']={day:pd.DataFrame(columns=COLS) for day in DAYS}; st.rerun()

    # ── ΕΠΙΣΚΟΠΗΣΗ ΕΒΔΟΜΑΔΑΣ ─────────────────────────────────────────────────
    st.markdown("---")
    render_quality_validation(target_cals)
    render_variety_report(st.session_state['weekly_plan'])
    render_regenerate_day_ui(plan_model, base_prompt_context, target_cals)
    st.markdown("---")
    st.markdown("### 3. Επισκόπηση Εβδομάδας & Επεξεργασία")

    all_days_list=[]
    for d in DAYS:
        df_d=st.session_state['weekly_plan'][d].copy()
        if not df_d.empty: df_d.insert(0,"Ημέρα",d); all_days_list.append(df_d)

    if all_days_list:
        fw=pd.concat(all_days_list,ignore_index=True)
        # Νέο: μορφοποίηση με μονάδες σερβιρίσματος (1 κεσεδάκι Γιαούρτι (200g))
        fw['Στοιχείο']=fw.apply(
            lambda r: format_food_line(str(r['Τρόφιμο']),
                                        pd.to_numeric(r['Ποσότητα_γρ'], errors='coerce') or 0,
                                        food_db),
            axis=1
        )
        grouped=fw.groupby(['Ημέρα','Γεύμα'])['Στοιχείο'].apply(lambda x:'<br>• '.join(x)).reset_index()
        macros=fw.groupby(['Ημέρα','Γεύμα'])[['Θερμίδες','Πρωτεΐνη','Υδατάνθρακες','Λιπαρά']].sum().reset_index()
        merged=pd.merge(grouped,macros,on=['Ημέρα','Γεύμα'])
        m_html="<br><br><span style='color:#6c757d; font-size:11px;'>"
        m_html+="🔥 "+merged['Θερμίδες'].astype(int).astype(str)+" | 🥩 "+merged['Πρωτεΐνη'].astype(int).astype(str)+" | 🌾 "+merged['Υδατάνθρακες'].astype(int).astype(str)+" | 🥑 "+merged['Λιπαρά'].astype(int).astype(str)+"</span>"
        merged['Στοιχείο']="• "+merged['Στοιχείο']+m_html
        pivot_df=merged.pivot(index='Ημέρα',columns='Γεύμα',values='Στοιχείο').reindex(
            index=[d for d in DAYS if d in merged['Ημέρα'].unique()],
            columns=[m for m in meals_list if m in merged['Γεύμα'].unique()]
        ).fillna("-")
        st.components.v1.html(
            f"""<div style="font-family:'Inter',sans-serif;font-size:13px;max-height:400px;overflow-y:auto;border-radius:8px;box-shadow:0 2px 10px rgba(0,0,0,0.05);">
            <style>table{{border-collapse:collapse;width:100%;background:#fff;}}th,td{{border:1px solid #f0f0f0;padding:12px;}}
            thead th{{background:#1b263b;color:white;position:sticky;top:0;font-weight:600;letter-spacing:0.5px;}}
            tbody th{{background:#f8f9fa;color:#333;font-weight:600;}}tr:hover{{background-color:#fcfcfc;}}</style>
            {pivot_df.to_html(escape=False)}</div>""", height=400, scrolling=True
        )

        render_auto_scale_ui(target_cals, target_protein, target_carbs, target_fat)
    else:
        st.info("Το πλάνο είναι άδειο. Προσθέστε τρόφιμα ή φορτώστε ένα πρότυπο.")

    # ── ΧΕΙΡΟΚΙΝΗΤΟ ΣΤΗΣΙΜΟ ──────────────────────────────────────────────────
    st.markdown("---")
    st.markdown("### 4. 🛠️ Χειροκίνητο Στήσιμο & Επεξεργασία Γεύματος")

    col_focus1,col_focus2 = st.columns(2)
    with col_focus1: focus_day  = st.selectbox("📅 Επιλογή Ημέρας:", DAYS)
    with col_focus2: focus_meal = st.selectbox("🍽️ Επιλογή Γεύματος:", meals_list)

    day_df   = st.session_state['weekly_plan'][focus_day]
    cur_cals = pd.to_numeric(day_df['Θερμίδες'],errors='coerce').sum()
    cur_prot = pd.to_numeric(day_df['Πρωτεΐνη'],errors='coerce').sum()
    cur_carbs= pd.to_numeric(day_df['Υδατάνθρακες'],errors='coerce').sum()
    cur_fat  = pd.to_numeric(day_df['Λιπαρά'],errors='coerce').sum()
    rem_cals = max(0,target_cals-int(cur_cals))

    st.markdown(f"**Ημερήσια Πρόοδος ({focus_day}):**")
    c_p_left,c_p_right = st.columns([2,1])
    with c_p_left:
        cp1,cp2 = st.columns(2)
        with cp1:
            st.progress(min(cur_cals/target_cals,1.0) if target_cals>0 else 0); st.caption(f"🔥 Θερμίδες: {int(cur_cals)} / {target_cals} kcal")
            st.progress(min(cur_prot/target_protein,1.0) if target_protein>0 else 0); st.caption(f"🥩 Πρωτεΐνη: {int(cur_prot)} / {target_protein} g")
        with cp2:
            st.progress(min(cur_carbs/target_carbs,1.0) if target_carbs>0 else 0); st.caption(f"🌾 Υδατάνθρακες: {int(cur_carbs)} / {target_carbs} g")
            st.progress(min(cur_fat/target_fat,1.0) if target_fat>0 else 0); st.caption(f"🥑 Λιπαρά: {int(cur_fat)} / {target_fat} g")
    with c_p_right:
        if cur_prot>0 or cur_carbs>0 or cur_fat>0:
            fig=go.Figure(data=[go.Pie(labels=['Πρωτεΐνη','Υδατάνθρακες','Λιπαρά'],values=[cur_prot,cur_carbs,cur_fat],hole=.5,marker_colors=['#ff4b4b','#faca2b','#0068c9'])])
            fig.update_layout(margin=dict(t=10,b=10,l=10,r=10),height=140,showlegend=False)
            st.plotly_chart(fig,use_container_width=True,config={'displayModeBar':False})
        else: st.caption("Προσθέστε τρόφιμα για να δείτε την κατανομή.")

    st.markdown("---")
    st.markdown(f"#### 🍽️ Επεξεργασία: {focus_meal} ({focus_day})")
    render_copy_meal_ui(focus_day, focus_meal)
    render_duplicate_day_ui()
    st.markdown("---")

    meal_df = day_df[day_df['Γεύμα']==focus_meal].copy()
    c_add0,c_add1,c_add2,c_add3,c_add4 = st.columns([2,3,1.5,1.5,3])
    with c_add0: cat_filter = st.selectbox("Κατηγορία",["Όλες"]+FOOD_CATEGORIES,key="cat_filter")
    with c_add1:
        man_food = st.selectbox(
            "Αναζήτηση & Προσθήκη",
            food_db[food_db['Κατηγορία']==cat_filter]['Τρόφιμο'].tolist() if cat_filter!="Όλες" else food_db['Τρόφιμο'].tolist(),
            key="man_food"
        )
    with c_add2:
        # ── Unit-aware add ────────────────────────────────────────────
        man_unit, man_gpu, man_step = None, None, None
        if man_food:
            mfm = food_db[food_db['Τρόφιμο']==man_food]
            if not mfm.empty:
                fi = mfm.iloc[0]
                u  = fi.get('Μονάδα Σερβιρίσματος')
                g  = pd.to_numeric(fi.get('Γραμμάρια ανά Μονάδα'), errors='coerce')
                s  = pd.to_numeric(fi.get('Στρογγυλοποίηση'), errors='coerce')
                if u and pd.notna(u) and pd.notna(g) and g > 0:
                    man_unit = str(u); man_gpu = float(g)
                    man_step = float(s) if pd.notna(s) and s > 0 else 0.5
        if man_unit:
            n_units = st.number_input(man_unit, 0.0, 20.0, 1.0, man_step, format="%.2f", key="man_units")
            man_qty = float(round(n_units * man_gpu, 1))
            st.caption(f"= {man_qty:g}g")
        else:
            man_qty = st.number_input("Γραμμάρια",1.0,1000.0,100.0,10.0, key="man_grams")
    with c_add3:
        st.write("")
        if st.button("➕ Προσθήκη",use_container_width=True) and man_food:
            food_info=food_db[food_db['Τρόφιμο']==man_food].iloc[0]; ratio=float(man_qty)/100.0
            new_row_dict={"ID":str(uuid.uuid4()),"Γεύμα":focus_meal,"Τρόφιμο":man_food,"Ποσότητα_γρ":float(man_qty),
                "Θερμίδες":round(safe_float(food_info.get("Θερμίδες",0))*ratio,1),
                "Πρωτεΐνη":round(safe_float(food_info.get("Πρωτεΐνη",0))*ratio,1),
                "Υδατάνθρακες":round(safe_float(food_info.get("Υδατάνθρακες",0))*ratio,1),
                "Λιπαρά":round(safe_float(food_info.get("Λιπαρά",0))*ratio,1)}
            current_df=st.session_state['weekly_plan'][focus_day]
            st.session_state['weekly_plan'][focus_day]=(
                pd.DataFrame([new_row_dict],columns=COLS) if current_df.empty
                else pd.concat([current_df,pd.DataFrame([new_row_dict])],ignore_index=True)
            )
            sort_day_plan(focus_day); st.rerun()
    with c_add4:
        meal_prompt=st.text_input("Οδηγία (Προαιρετικό):",placeholder="π.χ. Βάλε κάτι γλυκό",label_visibility="collapsed")
        if st.button("🤖 AI για αυτό το γεύμα",type="primary",use_container_width=True):
            if rem_cals<50: st.error("Δεν υπάρχει υπόλοιπο θερμίδων!")
            elif food_db.empty: st.error("Η βάση είναι άδεια.")
            else:
                with st.spinner("Δημιουργεί..."):
                    try:
                        res=plan_model.generate_content(base_prompt_context+f"\nΥπόλοιπο Ημέρας: {rem_cals}kcal. Φτιάξε ΜΟΝΟ το '{focus_meal}'. {meal_prompt}\nΕπέστρεψε JSON Array: [{{'Γεύμα':'...','Τρόφιμο':'...','Ποσότητα_γρ':100,'Θερμίδες':100,'Πρωτεΐνη':10,'Υδατάνθρακες':10,'Λιπαρά':5}}]")
                        parsed_meal=clean_json_response(res.text)
                        df_ai=pd.DataFrame(parsed_meal); df_ai['Γεύμα']=focus_meal; df_ai['ID']=[str(uuid.uuid4()) for _ in range(len(df_ai))]
                        st.session_state['weekly_plan'][focus_day]=pd.concat([day_df,df_ai],ignore_index=True)
                        sort_day_plan(focus_day); st.rerun()
                    except Exception as e: st.error(f"Σφάλμα AI Γεύματος: {e}")

    st.markdown("---")
    if meal_df.empty: st.info("Το γεύμα είναι άδειο.")
    else:
        for idx in meal_df.index:
            row=meal_df.loc[idx]; row_id=row['ID']
            c1,c2,c3,c4 = st.columns([5,2,2,1])
            with c1: f_val=st.selectbox("Αλλαγή:",food_list,index=food_list.index(row['Τρόφιμο']) if row['Τρόφιμο'] in food_list else 0,key=f"f_{row_id}",label_visibility="collapsed")
            with c2:
                # ── Unit-aware quantity editor ────────────────────────────
                # Αν το τρόφιμο έχει μονάδα σερβιρίσματος, το input δείχνει
                # μονάδες (τεμάχια/κεσεδάκια/...). Αλλιώς γραμμάρια.
                current_grams = float(row['Ποσότητα_γρ']) if pd.notna(row['Ποσότητα_γρ']) else 0.0
                food_match = food_db[food_db['Τρόφιμο']==f_val]
                unit_name, gpu, step_unit = None, None, None
                if not food_match.empty:
                    fi = food_match.iloc[0]
                    u  = fi.get('Μονάδα Σερβιρίσματος')
                    g  = pd.to_numeric(fi.get('Γραμμάρια ανά Μονάδα'), errors='coerce')
                    s  = pd.to_numeric(fi.get('Στρογγυλοποίηση'), errors='coerce')
                    if u and pd.notna(u) and pd.notna(g) and g > 0:
                        unit_name = str(u)
                        gpu       = float(g)
                        step_unit = float(s) if pd.notna(s) and s > 0 else 0.5

                if unit_name:
                    # Μονάδα-mode
                    current_units = current_grams / gpu
                    # Στρογγυλοποίηση στο κοντινότερο step
                    current_units = round(current_units / step_unit) * step_unit
                    new_units = st.number_input(
                        unit_name, min_value=0.0, max_value=20.0,
                        value=float(current_units), step=float(step_unit),
                        format="%.2f", key=f"q_{row_id}", label_visibility="visible"
                    )
                    q_val = round(new_units * gpu, 1)
                else:
                    # Γραμμάρια-mode
                    q_val = st.number_input(
                        "g", min_value=1.0, max_value=1000.0,
                        value=float(current_grams), step=10.0,
                        format="%.1f", key=f"q_{row_id}", label_visibility="visible"
                    )
            with c3: st.markdown(f"<div style='padding-top:8px;'>🔥 {row['Θερμίδες']} kcal</div>",unsafe_allow_html=True)
            with c4:
                if st.button("❌",key=f"del_{row_id}"):
                    st.session_state['weekly_plan'][focus_day]=st.session_state['weekly_plan'][focus_day].drop(idx).reset_index(drop=True); st.rerun()
            with st.expander("🔄 Εναλλακτικά τρόφιμα", expanded=False):
                render_swap_suggestion(food_db, focus_day, row_id, row['Τρόφιμο'])
            if f_val!=row['Τρόφιμο'] or abs(float(q_val)-float(row['Ποσότητα_γρ']))>0.01:
                food_info=food_db[food_db['Τρόφιμο']==f_val].iloc[0]; ratio=float(q_val)/100.0
                # ── Force column to float to avoid int64 cast errors ──────
                if st.session_state['weekly_plan'][focus_day]['Ποσότητα_γρ'].dtype != 'float64':
                    st.session_state['weekly_plan'][focus_day]['Ποσότητα_γρ'] = \
                        st.session_state['weekly_plan'][focus_day]['Ποσότητα_γρ'].astype(float)
                st.session_state['weekly_plan'][focus_day].loc[idx,'Τρόφιμο']=f_val
                st.session_state['weekly_plan'][focus_day].loc[idx,'Ποσότητα_γρ']=float(q_val)
                for col in ['Θερμίδες','Πρωτεΐνη','Υδατάνθρακες','Λιπαρά']:
                    if st.session_state['weekly_plan'][focus_day][col].dtype != 'float64':
                        st.session_state['weekly_plan'][focus_day][col] = \
                            st.session_state['weekly_plan'][focus_day][col].astype(float)
                    st.session_state['weekly_plan'][focus_day].loc[idx,col]=round(safe_float(food_info.get(col,0))*ratio,1)
                st.rerun()

    # ── ΕΞΑΓΩΓΗ ──────────────────────────────────────────────────────────────
    st.markdown("---")
    st.subheader("💾 5. Εξαγωγή (Smart Export)")
    col_ex1,col_ex2 = st.columns(2)
    with col_ex1:
        export_macros  = st.checkbox("Εμφάνιση Μακροθρεπτικών",value=True)
        shopping_style = st.radio("Λίστα Σούπερ Μάρκετ:",["Έξυπνη","Απλή Λίστα","Χωρίς Λίστα"],horizontal=True)
    with col_ex2:
        selected_presets = st.multiselect("Επιλέξτε σημειώσεις:", list(notes_db.keys()))
        extra_notes      = st.text_area("Πρόσθετες Σημειώσεις:", placeholder="Γράψτε εδώ...")

    if st.button("📥 Εξαγωγή σε HTML/PDF",type="primary"):
        p_color=st.session_state.get('primary_color','#1b263b')
        s_color=st.session_state.get('secondary_color','#0d1b2a')
        if all_days_list:
            if not export_macros: merged['Στοιχείο']="• "+grouped['Στοιχείο']
            pivot_ex=merged.pivot(index='Ημέρα',columns='Γεύμα',values='Στοιχείο').reindex(
                index=[d for d in DAYS if d in merged['Ημέρα'].unique()],
                columns=[m for m in meals_list if m in merged['Γεύμα'].unique()]
            ).fillna("-")
            matrix_html_export=pivot_ex.to_html(escape=False)
        else: matrix_html_export="<p>Άδειο Πλάνο</p>"

        shop_html=""
        if shopping_style!="Χωρίς Λίστα" and all_days_list:
            shop_df=pd.concat(all_days_list); shop_df['Ποσότητα_γρ']=pd.to_numeric(shop_df['Ποσότητα_γρ'],errors='coerce').fillna(0)
            fl=shop_df.groupby('Τρόφιμο')['Ποσότητα_γρ'].sum().reset_index(); fl=fl[fl['Ποσότητα_γρ']>0]
            if shopping_style=="Έξυπνη":
                food_cat_dict=dict(zip(food_db['Τρόφιμο'],food_db['Κατηγορία'])); fl['Κατηγορία']=fl['Τρόφιμο'].map(food_cat_dict).fillna('Άλλο')
                shop_html=f"<div style='margin-top:30px;padding:20px;border:1px solid #e0e0e0;border-left:6px solid #4CAF50;border-radius:8px;background:white;'><h3 style='color:#2e7d32;margin-top:0;'>🛒 Λίστα Σούπερ Μάρκετ</h3>"
                for cat,group in fl.groupby('Κατηγορία'):
                    shop_html+=f"<h4 style='color:#555;margin-bottom:5px;border-bottom:1px solid #eee;padding-bottom:3px;'>📍 {cat}</h4><ul style='columns:2;margin-bottom:15px;margin-top:5px;list-style-type:none;padding-left:0;'>"
                    for _,r in group.sort_values(by='Τρόφιμο').iterrows():
                        # Χρήση aggregate_for_shopping για μονάδες (π.χ. '3 κεσεδάκια (540g)')
                        shop_line = aggregate_for_shopping(str(r['Τρόφιμο']), float(r['Ποσότητα_γρ']), food_db)
                        shop_html+=f"<li style='margin-bottom:4px;'>☐ <b>{shop_line}</b></li>"
                    shop_html+="</ul>"
                shop_html+="</div>"
            else:
                shop_html=f"<div style='margin-top:30px;padding:20px;border:1px solid #e0e0e0;border-left:6px solid #4CAF50;border-radius:8px;background:white;'><h3 style='color:#2e7d32;margin-top:0;'>🛒 Λίστα Σούπερ Μάρκετ</h3><ul style='columns:2;margin-bottom:0;list-style-type:none;padding-left:0;'>"
                for _,r in fl.sort_values(by='Τρόφιμο').iterrows():
                    shop_line = aggregate_for_shopping(str(r['Τρόφιμο']), float(r['Ποσότητα_γρ']), food_db)
                    shop_html+=f"<li style='margin-bottom:4px;'>☐ <b>{shop_line}</b></li>"
                shop_html+="</ul></div>"

        notes_content="".join([f"<p style='margin-bottom:8px;'><b>{p}:</b> {notes_db[p]}</p>" for p in selected_presets])
        if extra_notes.strip(): notes_content+=f"<p style='margin-top:15px;'>{extra_notes.replace(chr(10),'<br>')}</p>"
        notes_section=f"<div style='margin-top:30px;padding:20px;background:#f8f9fa;border:1px solid #e0e0e0;border-left:6px solid {p_color};border-radius:8px;'><h3 style='color:{p_color};margin-top:0;'>📝 Γενικές Οδηγίες</h3>{notes_content}</div>" if notes_content else ""

        cookbook_html=""
        if all_days_list:
            recipes_in_plan=[food for food in pd.concat(all_days_list)['Τρόφιμο'].unique() if food in recipes_db]
            if recipes_in_plan:
                cookbook_html+=f"<div style='page-break-before:always;margin-top:50px;'><h2 style='color:{p_color};border-bottom:2px solid {s_color};padding-bottom:10px;'>📖 Παράρτημα: Συνταγές</h2>"
                for rec_name in recipes_in_plan:
                    rec_data=recipes_db[rec_name]
                    img_tag=f"<img src='{rec_data['image']}' style='max-width:250px;border-radius:8px;float:right;margin-left:20px;box-shadow:0 4px 8px rgba(0,0,0,0.1);'>" if rec_data.get('image') else ""
                    ing_list_html="<ul>"
                    if isinstance(rec_data['ingredients'],list):
                        for ing in rec_data['ingredients']: ing_list_html+=f"<li><b>{ing['Τρόφιμο']}</b>: {ing['Ποσότητα_γρ']}g</li>"
                    else: ing_list_html+=f"<li style='white-space:pre-wrap;list-style-type:none;'>{rec_data['ingredients']}</li>"
                    ing_list_html+="</ul>"
                    cookbook_html+=f"<div style='margin-top:30px;padding:20px;background:#ffffff;border:1px solid #eaeaea;border-radius:12px;'><h3 style='color:#d35400;margin-top:0;'>👨‍🍳 {rec_name}</h3>{img_tag}<h4 style='color:#555;'>🛒 Υλικά:</h4>{ing_list_html}<h4 style='color:#555;'>📝 Εκτέλεση:</h4><p style='white-space:pre-wrap;line-height:1.6;color:#444;'>{rec_data['instructions']}</p><div style='clear:both;'></div></div>"
                cookbook_html+="</div>"

        logo_html=f"<img src='{st.session_state['brand_logo']}' style='max-height:70px;float:right;border-radius:4px;'>" if st.session_state.get('brand_logo') else ""
        client_name   =st.session_state.get('c_name','Πελάτης')
        dietitian_name=st.session_state.get('dietitian_name','Σταμάτης Βράγκας')

        html_export=(
            f"<html><head><meta charset='UTF-8'><style>"
            f"@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=swap');"
            f"body{{font-family:'Inter',sans-serif;padding:40px;color:#2c3e50;background:#fff;line-height:1.5;}}"
            f".header{{border-bottom:2px solid {p_color};padding-bottom:15px;margin-bottom:30px;}}"
            f"table{{border-collapse:collapse;width:100%;font-size:13px;margin-bottom:30px;box-shadow:0 4px 6px rgba(0,0,0,0.05);border-radius:8px;overflow:hidden;}}"
            f"th,td{{border:1px solid #f0f0f0;padding:15px;vertical-align:top;}}"
            f"thead th{{background-color:{p_color};color:white;text-transform:uppercase;font-size:12px;letter-spacing:0.5px;font-weight:600;}}"
            f"tbody th{{background-color:{s_color};color:white;width:110px;font-weight:600;}}"
            f"tbody tr:nth-child(even) td{{background-color:#fafbfc;}}</style></head><body>"
            f"<div class='header'>{logo_html}"
            f"<h1 style='color:{p_color};margin:0;font-size:28px;font-weight:700;'>Εβδομαδιαίο Πλάνο Διατροφής</h1>"
            f"<p style='margin:8px 0 0 0;font-size:15px;color:#5c6c7c;'>"
            f"<b>Διαιτολόγος:</b> {dietitian_name} &nbsp;|&nbsp; <b>Πελάτης:</b> {client_name} &nbsp;|&nbsp; "
            f"<b>Ημερομηνία:</b> {datetime.date.today().strftime('%d/%m/%Y')}</p></div>"
            f"{matrix_html_export}{shop_html}{notes_section}{cookbook_html}"
            f"<div style='text-align:center;margin-top:60px;font-size:11px;color:#a0aec0;border-top:1px solid #eaeaea;padding-top:20px;'>"
            f"<p>Δημιουργήθηκε με το Pro Nutrition Engine.</p></div></body></html>"
        )
        st.download_button("📥 Λήψη Αρχείου", html_export, f"{client_name}_Plan.html","text/html")