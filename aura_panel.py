import requests
import streamlit as st

AURA_BASE = "https://allrounder-ai-servers.onrender.com/aura"


def render_aura_panel():
    st.subheader("🧠 AURA Control Panel")
    st.caption("Autonomous Research, Planning, Self-Healing & 8-Agent Council")

    mode = st.selectbox(
        "AURA મોડ પસંદ કરો:",
        ["Plan & Simulate", "8-Agent Council", "AI Research", "Self-Heal Error", "Memory Logs"]
    )

    if mode == "Plan & Simulate":
        cmd = st.text_area("નવું ફીચર કે ફેરફાર લખો:", placeholder="દા.ત. Add a rate limit check to chat endpoint")
        fpath = st.text_input("ફાઈલનું નામ:", value="main.py")
        if st.button("🚀 Run AURA Plan", use_container_width=True):
            if not cmd.strip():
                st.warning("પહેલાં કમાન્ડ લખો.")
            else:
                with st.spinner("AURA AST Analysis અને Simulation કરી રહ્યું છે..."):
                    try:
                        r = requests.post(f"{AURA_BASE}/plan", json={"command": cmd, "file_path": fpath}, timeout=90).json()
                        st.markdown(r.get("simulation", {}).get("response", str(r)))
                    except Exception as e:
                        st.error(f"Error: {e}")

    elif mode == "8-Agent Council":
        task = st.text_area("જટિલ ટાસ્ક લખો (8 નિષ્ણાત એજન્ટ્સ માટે):")
        if st.button("🏛️ Run 8-Agent Council", use_container_width=True):
            if not task.strip():
                st.warning("પહેલાં ટાસ્ક લખો.")
            else:
                with st.spinner("8-Agent ટીમ ચર્ચા કરીને અંતિમ નિર્ણય બનાવી રહી છે..."):
                    try:
                        r = requests.post(f"{AURA_BASE}/council", json={"task": task}, timeout=120).json()
                        st.markdown("### ⚖️ Judge Agent નો અંતિમ નિર્ણય")
                        st.markdown(r.get("final_verdict", str(r)))
                        with st.expander("🔍 Round 1 & Round 2 ની વિગતો જુઓ"):
                            st.markdown("**Round 1 (Design):**\n" + r.get("round1_design", ""))
                            st.markdown("**Round 2 (Review & Critic):**\n" + r.get("round2_review", ""))
                    except Exception as e:
                        st.error(f"Error: {e}")

    elif mode == "AI Research":
        topic = st.text_input("રિસર્ચનો વિષય:")
        if st.button("🔍 Start Research", use_container_width=True):
            if not topic.strip():
                st.warning("પહેલાં વિષય લખો.")
            else:
                with st.spinner("AURA રિસર્ચ કરી રહ્યું છે..."):
                    try:
                        r = requests.post(f"{AURA_BASE}/research", json={"topic": topic}, timeout=90).json()
                        st.markdown(r.get("response", str(r)))
                    except Exception as e:
                        st.error(f"Error: {e}")

    elif mode == "Self-Heal Error":
        err = st.text_area("Error Log પેસ્ટ કરો:")
        fpath = st.text_input("ફાઈલનું નામ:", value="main.py")
        if st.button("🛠️ Auto-Heal", use_container_width=True):
            if not err.strip():
                st.warning("પહેલાં Error Log પેસ્ટ કરો.")
            else:
                with st.spinner("મૂળ કારણ અને સુરક્ષિત ફિક્સ શોધાઈ રહ્યું છે..."):
                    try:
                        r = requests.post(f"{AURA_BASE}/heal", json={"error_log": err, "file_path": fpath}, timeout=90).json()
                        st.markdown(r.get("response", str(r)))
                    except Exception as e:
                        st.error(f"Error: {e}")

    elif mode == "Memory Logs":
        if st.button("📜 Load Supabase Memory", use_container_width=True):
            with st.spinner("Supabase માંથી મેમરી લોડ થઈ રહી છે..."):
                try:
                    r = requests.get(f"{AURA_BASE}/memory", timeout=30).json()
                    logs = r.get("logs", [])
                    if not logs:
                        st.info("હજુ સુધી કોઈ મેમરી સેવ થઈ નથી.")
                    else:
                        for item in logs:
                            with st.expander(f"[{item.get('category', '').upper()}] {item.get('title', '')}"):
                                st.caption(f"Model: {item.get('model_used', '')} | Time: {item.get('created_at', '')}")
                                st.markdown(item.get("content", ""))
                except Exception as e:
                    st.error(f"Error: {e}")
