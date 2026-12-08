import streamlit as st

_CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Noto+Sans+Gujarati:wght@400;500;600&display=swap');

:root {
    --bg: #ffffff;
    --s1: #f0f4f9;
    --s2: #dde5f2;
    --tx: #1f1f1f;
    --sub: #5f6368;
    --ln: #e3e3e3;
}
@media (prefers-color-scheme: dark) {
    :root {
        --bg: #131314;
        --s1: #1e1f20;
        --s2: #2b2d30;
        --tx: #e3e3e3;
        --sub: #9aa0a6;
        --ln: #37393b;
    }
}

/* Base & Smooth Mobile Scrolling */
html, body, .stApp, [data-testid="stAppViewContainer"] {
    background: var(--bg) !important;
    color: var(--tx) !important;
    overscroll-behavior: none !important;
    -webkit-overflow-scrolling: touch !important;
    -webkit-tap-highlight-color: transparent !important;
}
.stApp, .stApp p, .stApp label, .stApp li, .stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp input, .stApp textarea, .stApp button {
    font-family: 'Inter', 'Noto Sans Gujarati', system-ui, sans-serif !important;
    color: var(--tx) !important;
}

/* Hide Streamlit Chrome */
[data-testid="stHeader"] { background: transparent !important; }
[data-testid="stToolbar"], [data-testid="stToolbarActions"], [data-testid="stDecoration"], #MainMenu, footer {
    display: none !important;
}
.block-container {
    max-width: 760px;
    padding: .6rem 1rem 6rem !important;
}
hr { margin: .6rem 0 !important; border-color: var(--ln) !important; }
h1, h2, h3 { font-weight: 500 !important; font-size: 1.3rem !important; }

/* Greeting */
.gemini-greeting {
    text-align: left;
    font-size: 2rem;
    font-weight: 500;
    line-height: 1.3;
    margin: 2.2rem 0 1rem;
}
.gem-hi {
    background: linear-gradient(90deg, #4285F4, #9B72CB, #D96570);
    -webkit-background-clip: text;
    background-clip: text;
    -webkit-text-fill-color: transparent;
}
.gem-ask { color: var(--sub) !important; opacity: .85; }
.gemini-sub { color: var(--sub) !important; font-size: .95rem; margin-bottom: 1.2rem; }
.gem-title {
    color: var(--tx) !important;
    font-size: 1.05rem !important;
    font-weight: 500 !important;
    text-align: center;
    margin: 0;
    padding-top: 6px;
}

/* Top bar stays in one row on phones */
div[data-testid="stHorizontalBlock"]:has(.gem-title) {
    flex-wrap: nowrap !important;
    align-items: center;
    gap: .25rem !important;
}
div[data-testid="stHorizontalBlock"]:has(.gem-title) > div { min-width: 0 !important; width: auto !important; }
div[data-testid="stHorizontalBlock"]:has(.gem-title) > div:nth-child(2) { flex: 1 1 0 !important; }
div[data-testid="stHorizontalBlock"]:has(.gem-title) > div:not(:nth-child(2)) { flex: 0 0 52px !important; }
div[data-testid="stHorizontalBlock"]:has([class*="st-key-up_"]) { flex-wrap: nowrap !important; }
div[data-testid="stHorizontalBlock"]:has([class*="st-key-up_"]) > div { flex: 0 0 auto !important; width: auto !important; min-width: 0 !important; }

/* Buttons, inputs, cards */
.stButton > button, [data-testid="stBaseButton-secondary"], [data-testid="stPopoverButton"] {
    border-radius: 22px !important;
    border: 1px solid var(--ln) !important;
    background: var(--s1) !important;
    color: var(--tx) !important;
    transition: background 0.15s ease;
}
.stButton > button:active, [data-testid="stPopoverButton"]:active {
    background: var(--s2) !important;
}
[data-testid="stPopoverBody"] {
    background: var(--bg) !important;
    border-radius: 20px !important;
    border: 1px solid var(--ln) !important;
    box-shadow: 0 4px 24px rgba(0,0,0,.18) !important;
}
[data-baseweb="input"], [data-baseweb="textarea"], [data-baseweb="select"] > div {
    border-radius: 16px !important;
    background: var(--s1) !important;
    border-color: transparent !important;
}
[data-testid="stExpander"] details {
    border: none !important;
    border-radius: 16px !important;
    background: var(--s1) !important;
}
[data-testid="stAlert"] { border-radius: 16px !important; border: none !important; }
[data-testid="stFileUploaderDropzone"] {
    background: var(--s1) !important;
    border: 1px dashed var(--ln) !important;
    border-radius: 16px !important;
}

/* Chat messages: user = right bubble, AI = plain text */
[data-testid="stChatMessage"] { background: transparent !important; padding: .4rem 0 !important; }
[data-testid="stChatMessage"]:has([data-testid*="AvatarUser"]) { flex-direction: row-reverse; }
[data-testid="stChatMessage"]:has([data-testid*="AvatarUser"]) [data-testid="stChatMessageContent"] {
    background: var(--s1);
    border-radius: 20px 20px 4px 20px;
    padding: .6rem 1rem;
    max-width: 85%;
    margin-left: auto;
}
[data-testid*="AvatarUser"] { display: none !important; }
[data-testid*="AvatarAssistant"] {
    background: linear-gradient(135deg, #4285F4, #9B72CB, #D96570) !important;
    border-radius: 50% !important;
    color: #fff !important;
}

/* Bottom input pill */
[data-testid="stBottom"] > div { background: var(--bg) !important; }
[data-testid="stChatInput"] {
    background: var(--s1) !important;
    border: none !important;
    border-radius: 28px !important;
    box-shadow: none !important;
}
[data-testid="stChatInput"] * {
    background-color: transparent !important;
    border: none !important;
    box-shadow: none !important;
    color: var(--tx) !important;
}
[data-testid="stChatInput"] textarea::placeholder { color: var(--sub) !important; }
[data-testid="stChatInputSubmitButton"] {
    background-color: var(--s2) !important;
    border-radius: 50% !important;
}
</style>"""


def apply_gemini_style():
    st.markdown(_CSS, unsafe_allow_html=True)
