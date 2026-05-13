"""
═══════════════════════════════════════════════════════════════════════
🎨 UI UPGRADE — Drop-in CSS Replacement
═══════════════════════════════════════════════════════════════════════

ΠΩΣ ΧΡΗΣΙΜΟΠΟΙΕΙΤΑΙ:
1. Άνοιξε το app.py
2. Ctrl+F: st.markdown(""\"
3. Βρες το ΠΡΩΤΟ st.markdown με <style>...</style> (κορυφή του αρχείου)
4. Επίλεξε ΟΛΟ το block από το st.markdown("""<style> μέχρι το \"\"", unsafe_allow_html=True)
5. Αντικατάστησε με αυτό:
"""

CSS_BLOCK = '''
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
    /*  SIDEBAR                                     */
    /* ═══════════════════════════════════════════ */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0d1b2a 0%, #1b263b 100%) !important;
        border-right: none !important;
    }
    [data-testid="stSidebar"] * {
        color: #e2e8f0 !important;
    }
    [data-testid="stSidebar"] h1,
    [data-testid="stSidebar"] h2,
    [data-testid="stSidebar"] h3 {
        color: #ffffff !important;
    }
    [data-testid="stSidebar"] .stRadio > label {
        color: rgba(255,255,255,0.5) !important;
        font-size: 11px !important;
        text-transform: uppercase !important;
        letter-spacing: 1.5px !important;
        font-weight: 700 !important;
    }
    [data-testid="stSidebar"] .stRadio > div {
        gap: 4px !important;
    }
    [data-testid="stSidebar"] .stRadio label {
        background: transparent !important;
        padding: 10px 14px !important;
        border-radius: 8px !important;
        transition: all 0.15s !important;
        cursor: pointer !important;
        margin: 0 !important;
        color: rgba(255,255,255,0.75) !important;
    }
    [data-testid="stSidebar"] .stRadio label:hover {
        background: rgba(255,255,255,0.05) !important;
        color: #ffffff !important;
    }
    [data-testid="stSidebar"] .stRadio label[data-checked="true"],
    [data-testid="stSidebar"] .stRadio input:checked + div {
        background: rgba(232, 168, 56, 0.15) !important;
        color: #e8a838 !important;
        font-weight: 600 !important;
    }
    [data-testid="stSidebar"] .stCaption {
        color: rgba(255,255,255,0.4) !important;
        font-size: 10.5px !important;
    }
    [data-testid="stSidebar"] hr {
        background: rgba(255,255,255,0.08) !important;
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
'''

if __name__ == "__main__":
    # Print the CSS block (so you can copy-paste directly)
    print(CSS_BLOCK)
