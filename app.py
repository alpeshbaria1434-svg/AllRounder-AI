import streamlit as st
import ast

st.set_page_config(page_title="Self-Evolving AI Architect", layout="wide")

def validate_safe_upgrade(old_code, new_code):
    try:
        ast.parse(new_code)
    except SyntaxError:
        return False
    
    if len(new_code) < len(old_code) * 0.85:
        return False
        
    required_keywords = ["apply_gemini_style", "smart_generate", "st.set_page_config"]
    for keyword in required_keywords:
        if keyword not in new_code:
            return False
            
    return True

def apply_gemini_style():
    st.markdown("""
        <style>
        .stButton>button { background-color: #4285F4; color: white; border-radius: 8px; }
        </style>
    """, unsafe_allow_html=True)

def smart_generate(prompt):
    return f"AI Response for: {prompt}"

apply_gemini_style()

st.title("Self-Evolving AI Architect Dashboard")
st.write("MODEL: gemini-3.5-flash-lite")

old_code = st.session_state.get('old_code', 'import streamlit as st\nst.set_page_config()\ndef apply_gemini_style(): pass\ndef smart_generate(): pass')
new_code = st.text_area("New Code Draft", value=old_code, height=300)

is_safe = validate_safe_upgrade(old_code, new_code)

if is_safe:
    st.success("Validation Passed: Safe to Upgrade")
    if st.button("Approve (Manual Developer / Auto-Agent Bot)"):
        st.session_state['old_code'] = new_code
        st.success("Code successfully upgraded and approved!")
else:
    st.error("Validation Failed: Code does not meet safety standards (Syntax, Length, or Missing Keywords).")
    st.button("Approve (Manual Developer / Auto-Agent Bot)", disabled=True)