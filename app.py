import streamlit as st
import json
import os
from PIL import Image
from google import genai
from github import Github, GithubException
import urllib.request
import xml.etree.ElementTree as ET
import urllib.parse
from gtts import gTTS
import io
import time

# પેજ સેટિંગ
st.set_page_config(page_title="All-Rounder AI", page_icon="🧠", layout="wide")

# --- Custom CSS for Gemini-like Clean Mobile App UI & Hide Toolbar/Footer ---
st.markdown("""
    <style>
        /* Overscroll fix to prevent accidental page refresh/bounce on mobile */
        html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
            overscroll-behavior-y: contain !important;
            overscroll-behavior: none !important;
        }

        /* Hide Streamlit Header, Footer, Hamburger Menu, and Toolbar (Fork/GitHub/Three dots) */
        #MainMenu {visibility: hidden;}
        footer {visibility: hidden;}
        header {visibility: hidden;}
        [data-testid="stToolbarActions"] {display: none !important;}
        [data-testid="stDecoration"] {display: none !important;}
        [data-testid="stSidebar"] {display: none !important;} /* Sidebar છુપાવેલ છે કારણ કે હવે કસ્ટમ ટોપ બાર અને પોપઓવર મેનુ છે */

        /* Reduce top padding for a clean, mobile-app-like view */
        .block-container {
            padding-top: 0.5rem !important;
            padding-bottom: 2rem !important;
        }
        
        /* Custom Styling for Gemini-like Look */
        .main-title-container {
            text-align: center;
            padding: 20px 10px 10px 10px;
        }
        .main-title {
            font-size: 2.2rem;
            font-weight: 700;
            background: linear-gradient(90deg, #4285F4, #9B51E0, #EA4335);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }
        .sub-title {
            color: #777;
            font-size: 1rem;
        }

        /* Rounded Chat Bubbles & Input styling */
        [data-testid="stChatMessage"] {
            border-radius: 15px;
            padding: 10px;
            margin-bottom: 10px;
        }
        
        /* Top Navigation Bar Styling */
        .gemini-top-bar {
            display: flex;
            align-items: center;
            justify-content: space-between;
            border-bottom: 1px solid #eee;
            padding-bottom: 10px;
            margin-bottom: 15px;
        }
    </style>
""", unsafe_allow_html=True)

# API Keys (Streamlit Secrets માંથી)
GEMINI_API_KEY = st.secrets["GEMINI_API_KEY"]
GITHUB_TOKEN = st.secrets.get("GITHUB_TOKEN", "")
REPO_NAME = st.secrets.get("REPO_NAME", "")

client = genai.Client(api_key=GEMINI_API_KEY)
MODEL = "gemini-3.5-flash-lite"
MEMORY_FILE = "ai_memory.json"
HISTORY_FILE = "chat_history.json"

# --- ફ્રી લાઈવ ઈન્ટરનેટ સર્ચ (Google News RSS & Fallback Web Search) ---
def live_web_search(query, max_results=5):
    try:
        if "AI" in query or "news" in query or "models" in query or "ChatGPT" in query:
            rss_url = "https://news.google.com/rss/search?q=Artificial+Intelligence+AI+models&hl=en-IN&gl=IN&ceid=IN:en"
            req = urllib.request.Request(
                rss_url, 
                headers={'User-Agent': 'Mozilla/5.0'}
            )
            with urllib.request.urlopen(req, timeout=10) as response:
                xml_data = response.read()
            
            root = ET.fromstring(xml_data)
            items = root.findall('./channel/item')
            formatted = ""
            count = 0
            for item in items:
                if count >= max_results:
                    break
                title = item.find('title').text if item.find('title') is not None else ''
                link = item.find('link').text if item.find('link') is not None else ''
                pub_date = item.find('pubDate').text if item.find('pubDate') is not None else ''
                formatted += f"- **{title}** (Date: {pub_date})\n  Link: {link}\n\n"
                count += 1
            if formatted:
                return formatted

        fallback_url = f"https://news.google.com/rss/search?q={urllib.parse.quote(query)}&hl=en-IN&gl=IN&ceid=IN:en"
        req = urllib.request.Request(fallback_url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=10) as response:
            xml_data = response.read()
        root = ET.fromstring(xml_data)
        items = root.findall('./channel/item')
        formatted = ""
        count = 0
        for item in items:
            if count >= max_results:
                break
            title = item.find('title').text if item.find('title') is not None else ''
            link = item.find('link').text if item.find('link') is not None else ''
            formatted += f"- **{title}**\n  Link: {link}\n\n"
            count += 1
        return formatted if formatted else "ઈન્ટરનેટ પરથી કોઈ પરિણામ મળ્યું નથી."
    except Exception as e:
        return f"Search error: {e}"

# --- Permanent GitHub Memory & Knowledge Graph System ---
def load_memory():
    default_memory = {"facts": [], "rules": [], "knowledge_graph": []}
    if GITHUB_TOKEN and REPO_NAME:
        try:
            g = Github(GITHUB_TOKEN)
            repo = g.get_repo(REPO_NAME)
            file_obj = repo.get_contents(MEMORY_FILE)
            content = file_obj.decoded_content.decode("utf-8")
            mem = json.loads(content)
            # Ensure keys exist
            if "facts" not in mem: mem["facts"] = []
            if "rules" not in mem: mem["rules"] = []
            if "knowledge_graph" not in mem: mem["knowledge_graph"] = []
            return mem
        except GithubException:
            # File might not exist yet on GitHub, fall back or try local
            pass
        except Exception:
            pass
            
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                mem = json.load(f)
                if "facts" not in mem: mem["facts"] = []
                if "rules" not in mem: mem["rules"] = []
                if "knowledge_graph" not in mem: mem["knowledge_graph"] = []
                return mem
        except:
            pass
            
    return default_memory

def save_memory(mem):
    # Save locally first
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(mem, f, ensure_ascii=False, indent=2)
        
    # Save permanently to GitHub if configured
    if GITHUB_TOKEN and REPO_NAME:
        try:
            g = Github(GITHUB_TOKEN)
            repo = g.get_repo(REPO_NAME)
            json_str = json.dumps(mem, ensure_ascii=False, indent=2)
            try:
                file_obj = repo.get_contents(MEMORY_FILE)
                repo.update_file(
                    MEMORY_FILE,
                    "Update Permanent AI Memory & Knowledge Graph",
                    json_str,
                    file_obj.sha
                )
            except GithubException:
                repo.create_file(
                    MEMORY_FILE,
                    "Create Permanent AI Memory & Knowledge Graph",
                    json_str
                )
        except Exception as e:
            print(f"GitHub Memory Sync Error: {e}")

def extract_knowledge_graph_relation(fact_text):
    # Use Gemini to extract (Subject -> Relation -> Object)
    try:
        prompt = f"""
        આ વાક્યમાંથી મુખ્ય સંબંધ (Subject, Relation, Object) શોધીને માત્ર JSON ફોર્મેટમાં જ આઉટપુટ આપો, બીજું કંઈ નહીં:
        વાક્ય: "{fact_text}"
        ફોર્મેટ: {{"subject": "...", "relation": "...", "object": "..."}}
        જો સંબંધ ન મળે તો {"subject": "General", "relation": "is", "object": "fact"} આપવું.
        """
        res = client.models.generate_content(model=MODEL, contents=prompt).text.strip()
        if res.startswith("```json"):
            res = res[7:]
        if res.endswith("```"):
            res = res[:-3]
        data = json.loads(res.strip())
        return data
    except:
        return {"subject": "User Fact", "relation": "contains", "object": fact_text}

def load_chat_histories():
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            try:
                return json.load(f)
            except:
                return {}
    return {}

def save_chat_histories(histories):
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(histories, f, ensure_ascii=False, indent=2)

memory = load_memory()
chat_histories = load_chat_histories()

# Session State Initializations
if "current_chat_id" not in st.session_state:
    default_id = f"chat_{int(time.time())}"
    st.session_state.current_chat_id = default_id
    if default_id not in chat_histories:
        chat_histories[default_id] = {"title": "નવી ચેટ", "messages": []}
        save_chat_histories(chat_histories)

if "messages" not in st.session_state:
    st.session_state.messages = chat_histories.get(st.session_state.current_chat_id, {}).get("messages", [])

if "selected_tab" not in st.session_state:
    st.session_state.selected_tab = "💬 Personal Chat"

# --- Gemini Style Top Bar (Custom Header) ---
col_top1, col_top2, col_top3 = st.columns([1, 4, 1])

with col_top1:
    with st.popover("☰", use_container_width=True):
        st.markdown("### 🧠 All-Rounder AI (v2.8)")
        st.markdown("---")
        
        # Navigation inside Popover Menu
        nav_choice = st.radio(
            "મેનુ પસંદ કરો:",
            [
                "💬 Personal Chat",
                "🧠 Memory & Knowledge Graph",
                "🛠️ Developer & Upgrade",
                "🌐 24/7 AI News"
            ],
            index=["💬 Personal Chat", "🧠 Memory & Knowledge Graph", "🛠️ Developer & Upgrade", "🌐 24/7 AI News"].index(st.session_state.selected_tab)
        )
        if nav_choice != st.session_state.selected_tab:
            st.session_state.selected_tab = nav_choice
            st.rerun()
            
        st.markdown("---")
        st.markdown("### 🕒 Chat History")
        
        # Display list of chat histories
        all_chats = load_chat_histories()
        for cid, cdata in list(all_chats.items()):
            col_h1, col_h2 = st.columns([4, 1])
            with col_h1:
                if st.button(cdata.get("title", "ચેટ")[:20], key=f"hist_btn_{cid}", use_container_width=True):
                    st.session_state.current_chat_id = cid
                    st.session_state.messages = cdata.get("messages", [])
                    st.session_state.selected_tab = "💬 Personal Chat"
                    st.rerun()
            with col_h2:
                if st.button("🗑️", key=f"del_hist_{cid}"):
                    if cid in all_chats:
                        del all_chats[cid]
                        save_chat_histories(all_chats)
                        if st.session_state.current_chat_id == cid:
                            new_id = f"chat_{int(time.time())}"
                            st.session_state.current_chat_id = new_id
                            all_chats[new_id] = {"title": "નવી ચેટ", "messages": []}
                            save_chat_histories(all_chats)
                            st.session_state.messages = []
                        st.rerun()

with col_top2:
    st.markdown("<h3 style='text-align: center; margin: 0; background: linear-gradient(90deg, #4285F4, #9B51E0); -webkit-background-clip: text; -webkit-text-fill-color: transparent;'>All-Rounder AI</h3>", unsafe_allow_html=True)

with col_top3:
    if st.button("➕", use_container_width=True, help="New Chat"):
        # Save current messages first if any
        if st.session_state.messages:
            all_chats = load_chat_histories()
            if st.session_state.current_chat_id in all_chats:
                all_chats[st.session_state.current_chat_id]["messages"] = st.session_state.messages
                save_chat_histories(all_chats)
        
        new_id = f"chat_{int(time.time())}"
        st.session_state.current_chat_id = new_id
        st.session_state.messages = []
        all_chats = load_chat_histories()
        all_chats[new_id] = {"title": "નવી ચેટ", "messages": []}
        save_chat_histories(all_chats)
        st.session_state.selected_tab = "💬 Personal Chat"
        st.rerun()

st.markdown("---")

selected_tab = st.session_state.selected_tab

# ================= TAB 1: PERSONAL CHAT + AI COUNCIL + VISION + VOICE =================
if selected_tab == "💬 Personal Chat":

    # Gemini-style Welcome Screen if chat is empty
    if len(st.session_state.messages) == 0:
        st.markdown("""
            <div class="main-title-container">
                <div class="main-title">નમસ્તે અલ્પેશ, આજે હું તમને શું મદદ કરી શકું?</div>
                <div class="sub-title">તમારા પ્રશ્નો પૂછો, AI Council થી ચર્ચા કરો અથવા ફોટો શેર કરો.</div>
            </div>
        """, unsafe_allow_html=True)

    # Expander for Advanced Tools (Mode, Photo, Voice) to keep main screen clean
    with st.expander("➕ ટૂલ્સ (Mode / Photo / Voice Settings)", expanded=False):
        mode = st.selectbox(
            "મોડ પસંદ કરો:",
            [
                "⚡ Fast All-Rounder", 
                "🏛️ AI Council (Top 5 AI Models + Master Judge)", 
                "🧠 Deep Thinking Engine",
                "🔍 Live Internet Deep Research"
            ]
        )
        uploaded_img = st.file_uploader("📷 Vision (ફોટો અપલોડ કરો)", type=["png", "jpg", "jpeg"])
        voice_enabled = st.checkbox("🔊 AI બોલીને જવાબ આપે (Text-to-Speech)", value=False)
        audio_bytes_input = st.audio_input("🎤 બોલીને સવાલ પૂછੋ (Voice Input)")
    
    if 'audio_bytes_input' not in locals():
        audio_bytes_input = None

    for idx, msg in enumerate(st.session_state.messages):
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            
            if msg["role"] == "assistant":
                col_fb1, col_fb2 = st.columns([1, 10])
                with col_fb1:
                    if st.button("👍", key=f"thumb_up_{idx}" ):
                        st.success("આભાર! પ્રતિક્રિયા નોંધાઈ ગઈ.")
                with col_fb2:
                    if st.button("👎", key=f"thumb_down_{idx}"):
                        st.session_state[f"bad_resp_{idx}"] = True
                
                if st.session_state.get(f"bad_resp_{idx}", False):
                    correction_input = st.text_input("આ જવાબમાં શું ભૂલ હતી તે જણાવો જેથી હું ભવિષ્યમાં સુધારી શકું:", key=f"correction_{idx}")
                    if st.button("સુધારો સેવ કરો", key=f"save_corr_{idx}"):
                        if correction_input:
                            memory["rules"].append(correction_input)
                            save_memory(memory)
                            st.success("✅ આ નિયમ/સુધારો મારી મેમરી (rules) માં સેવ થઈ ગયો છે!")
                            st.session_state[f"bad_resp_{idx}"] = False

    prompt = st.chat_input("સવાલ પૂછો (અથવા 'યાદ રાખ: ...' લખો)...")
    
    active_prompt = None
    is_audio_prompt = False

    if prompt:
        active_prompt = prompt
    elif audio_bytes_input:
        active_prompt = "ઓડિયો દ્વારા પૂછવામાં આવેલો સવાલ."
        is_audio_prompt = True

    if active_prompt:
        st.session_state.messages.append({"role": "user", "content": active_prompt})
        
        # Update chat title if it's the first message
        if len(st.session_state.messages) == 1:
            all_chats = load_chat_histories()
            if st.session_state.current_chat_id in all_chats:
                all_chats[st.session_state.current_chat_id]["title"] = active_prompt[:30]
                save_chat_histories(all_chats)

        with st.chat_message("user"):
            st.markdown(active_prompt)
            if 'uploaded_img' in locals() and uploaded_img:
                st.image(uploaded_img, width=250)
            if is_audio_prompt:
                st.audio(audio_bytes_input)

        with st.chat_message("assistant"):
            if active_prompt.startswith("યાદ રાખ:"):
                fact = active_prompt.split(":", 1)[1].strip()
                memory["facts"].append(fact)
                
                # Extract & add to Knowledge Graph
                rel = extract_knowledge_graph_relation(fact)
                memory["knowledge_graph"].append(rel)
                
                save_memory(memory)
                final_ans = f"✅ મેં આ વાત મારી Permanent GitHub Memory અને Knowledge Graph માં સેવ કરી લીધી છે: **{fact}**\n*(Relation: {rel.get('subject')} -> {rel.get('relation')} -> {rel.get('object')})*"
                st.markdown(final_ans)
            else:
                with st.spinner("વિચારી રહ્યું છું..."):
                    contents = []
                    if 'uploaded_img' in locals() and uploaded_img:
                        contents.append(Image.open(uploaded_img))
                    
                    if is_audio_prompt and audio_bytes_input:
                        try:
                            audio_part = genai.types.Part.from_bytes(
                                data=audio_bytes_input.getvalue(),
                                mime_type="audio/wav"
                            )
                            contents.append(audio_part)
                        except Exception as e:
                            st.warning(f"ઓડિયો પ્રોસેસ કરવામાં એરર: {e}")

                    base_context = f"Memory (Facts): {memory['facts']}\nKnowledge Graph: {memory['knowledge_graph']}\nRules/Corrections: {memory['rules']}\nUser Question: {active_prompt}"

                    if mode == "🏛️ AI Council (Top 5 AI Models + Master Judge)":
                        council_prompt = f"""
                        {base_context}
                        આ સવાલ પર ટોપ 5 AI મોડેલ્સ (Gemini, ChatGPT, Claude, Grok, DeepSeek) ની અલગ-અલગ વિચારવાની સ્ટાઈલ પ્રમાણે દરેકના ટૂંકા મંતવ્યો આપો.
                        અંતે '👑 Master Judge (All-Rounder AI)' બનીને પાંચેયનો નિચોડ કાઢીને સૌથી શ્રેષ્ઠ ફાઈનલ જવાબ આપો.
                        """
                        contents.append(council_prompt)
                        final_ans = client.models.generate_content(model=MODEL, contents=contents).text

                    elif mode == "🧠 Deep Thinking Engine":
                        deep_prompt = f"""
                        {base_context}
                        આ એક મુશ્કેલ પ્રશ્ન છે. તેને નાના ભાગોમાં વહેંચીને સ્ટેપ-બાય-સ્ટેપ ઊંડો અને તાર્કિક ઉકેલ (Deep Thinking & Step-by-Step Analysis) પ્રદાન કરો.
                        """
                        contents.append(deep_prompt)
                        final_ans = client.models.generate_content(model=MODEL, contents=contents).text

                    elif mode == "🔍 Live Internet Deep Research":
                        web_data = live_web_search(active_prompt, max_results=6)
                        research_prompt = f"""
                        {base_context}
                        નીચે ઈન્ટરનેટ પરથી Google News RSS દ્વારા મળેલો લાઈવ ડેટા છે:
                        {web_data}
                        
                        આ લાઈવ ડેટાનું ઊંડું વિશ્લેષણ (Deep Analysis) કરીને ગુજરાતીમાં સચોટ રિપોર્ટ આપો.
                        """
                        contents.append(research_prompt)
                        final_ans = client.models.generate_content(model=MODEL, contents=contents).text
                    else:
                        contents.append(base_context)
                        final_ans = client.models.generate_content(model=MODEL, contents=contents).text

                    st.markdown(final_ans)

                    if 'voice_enabled' in locals() and voice_enabled:
                        try:
                            tts = gTTS(text=final_ans, lang='gu', slow=False)
                            fp = io.BytesIO()
                            tts.write_to_fp(fp)
                            fp.seek(0)
                            st.audio(fp, format='audio/mp3')
                        except Exception as e:
                            try:
                                tts = gTTS(text=final_ans, lang='en', slow=False)
                                fp = io.BytesIO()
                                tts.write_to_fp(fp)
                                fp.seek(0)
                                st.audio(fp, format='audio/mp3')
                            except Exception as inner_e:
                                st.error(f"TTS Error: {inner_e}")

        st.session_state.messages.append({"role": "assistant", "content": final_ans})
        
        # Save chat history to JSON
        all_chats = load_chat_histories()
        if st.session_state.current_chat_id in all_chats:
            all_chats[st.session_state.current_chat_id]["messages"] = st.session_state.messages
            save_chat_histories(all_chats)
            
        st.rerun()

# ================= TAB 1.5: MEMORY & KNOWLEDGE GRAPH =================
elif selected_tab == "🧠 Memory & Knowledge Graph":
    st.subheader("🧠 Permanent GitHub Memory & Knowledge Graph Manager")
    st.info("અહીં તમારી બધી સેવ થયેલી યાદો, નિયમો અને Knowledge Graph ના સંબંધો જોઈ શકાય છે અને કાઢી શકાય છે.")

    tab_m1, tab_m2, tab_m3 = st.tabs(["💡 Facts", "📏 Rules", "🕸️ Knowledge Graph"])

    with tab_m1:
        st.markdown("### Long-Term Facts")
        if not memory["facts"]:
            st.info("કોઈ ફેક્ટ્સ સેવ નથી.")
        for i, fact in enumerate(memory["facts"]):
            col_f1, col_f2 = st.columns([5, 1])
            with col_f1:
                st.text(f"• {fact}")
            with col_f2:
                if st.button("🗑️ ડિલીટ", key=f"del_fact_{i}"):
                    memory["facts"].pop(i)
                    save_memory(memory)
                    st.success("ફેક્ટ ડિલીટ થઈ ગયો!")
                    st.rerun()

    with tab_m2:
        st.markdown("### Rules & Corrections")
        if not memory["rules"]:
            st.info("કોઈ નિયમો સેવ નથી.")
        for i, rule in enumerate(memory["rules"]):
            col_r1, col_r2 = st.columns([5, 1])
            with col_r1:
                st.text(f"• {rule}")
            with col_r2:
                if st.button("🗑️ ડિલીટ", key=f"del_rule_{i}"):
                    memory["rules"].pop(i)
                    save_memory(memory)
                    st.success("નિયમ ડિલીટ થઈ ગયો!")
                    st.rerun()

    with tab_m3:
        st.markdown("### Knowledge Graph (Subject -> Relation -> Object)")
        if not memory["knowledge_graph"]:
            st.info("કોઈ નોલેજ ગ્રાફ સંબંધો ઉપલબ્ધ નથી.")
        for i, rel in enumerate(memory["knowledge_graph"]):
            col_k1, col_k2 = st.columns([5, 1])
            with col_k1:
                st.markdown(f"**{rel.get('subject')}** ➔ *{rel.get('relation')}* ➔ **{rel.get('object')}**")
            with col_k2:
                if st.button("🗑️", key=f"del_kg_{i}"):
                    memory["knowledge_graph"].pop(i)
                    save_memory(memory)
                    st.success("સંબંધ ડિલીટ થઈ ગયો!")
                    st.rerun()

# ================= TAB 2: DEVELOPER & SELF-UPGRADE CHAT =================
elif selected_tab == "🛠️ Developer & Upgrade":
    st.subheader("🛠️ Developer Chat — કોડ અને Self-Improvement Engine")
    st.info("અહીં તમે જે કમાન્ડ આપશો, AI પોતાનો `app.py` કોડ વાંચશે, Security Check કરશે અને નવો અપગ્રેડેડ કોડ બનાવશે.")

    dev_cmd = st.text_area("અપગ્રેડ કમાન્ડ લખો:", placeholder="દા.ત. નવું ફીચર ઉમેર...")

    if st.button("🚀 કોડ એનાલિસિસ અને અપગ્રેડ તૈયાર કરો"):
        if not GITHUB_TOKEN or not REPO_NAME:
            st.warning("⚠️ પહેલા Streamlit Secrets માં GITHUB_TOKEN અને REPO_NAME સેટ કરો.")
        elif dev_cmd:
            with st.spinner("AI પોતાનો કોડ વાંચી રહ્યું છે અને Security Audit કરી રહ્યું છે..."):
                g = Github(GITHUB_TOKEN)
                repo = g.get_repo(REPO_NAME)
                file_obj = repo.get_contents("app.py")
                current_code = file_obj.decoded_content.decode("utf-8")

                upgrade_prompt = f"""
                તું એક Self-Evolving AI Architect અને Security Auditor છે.
                તારો વર્તમાન `app.py` કોડ:
                
                {current_code}
                
                યુઝરનો અપગ્રેડ કમાન્ડ: {dev_cmd}
                
                કડક નિયમો:
                1. MODEL નું નામ ક્યારેય બદલવું નહીં — MODEL હંમેશા "gemini-3.5-flash-lite" જ રાખવું.
                2. જૂના કોઈ પણ ફીચર તૂટવા ન જોઈએ (દા.ત. AI Council, Permanent GitHub Memory, Knowledge Graph, Chat History, Top Bar, Search, Voice, Rollback).
                3. કોડ સુરક્ષિત (Security Audited) અને એરર વગરનો હોવો જોઈએ.
                4. કોઈ વધારાની વાત વગર માત્ર સંપૂર્ણ અપડેટેડ Python કોડ જ આપજે. 
                5. મોડેલ રિસ્પોન્સમાં ક્યારેય ```python કે ``` માર્કડાઉન ટેગ્સ ન હોવા જોઈએ જેથી SyntaxError ન થાય. સીધો જ શુદ્ધ પાયથોન કોડ શરૂ થવો જોઈએ.
                """
                new_code = client.models.generate_content(model=MODEL, contents=upgrade_prompt).text
                
                new_code = new_code.strip()
                if new_code.startswith("```python"):
                    new_code = new_code[9:]
                elif new_code.startswith("```"):
                    new_code = new_code[3:]
                
                if new_code.endswith("```"):
                    new_code = new_code[:-3]
                
                new_code = new_code.strip()

                st.session_state["new_code"] = new_code
                st.session_state["file_sha"] = file_obj.sha

                with st.spinner("🛡️ Self Security Audit ચાલુ છે..."):
                    audit_prompt = f"""
                    આ નવા પાયથોન કોડનું સુરક્ષા પરીક્ષણ (Security Audit) કરો:
                    {new_code}
                    
                    તપાસો કે:
                    1. કોઈ સિન્ટેક્સ એરર (Syntax Error) તો નથી ને?
                    2. કોઈ API Key અથવા સિક્રેટ ડેટા હાર્ડકોડેડ નથી ને?
                    3. જૂના જરૂરી ફીચર્સ હટાવી દેવામાં આવ્યા નથી ને?
                    
                    ટૂંકો અને સ્પષ્ટ ગુજરાતીમાં રિપોર્ટ આપો.
                    """
                    audit_report = client.models.generate_content(model=MODEL, contents=audit_prompt).text
                    st.session_state["audit_report"] = audit_report

                st.success("✅ નવો કોડ તૈયાર છે! નીચે સિક્યુરિટી ઓડિટ રિપોર્ટ ચેક કરીને Approve કરો.")

    if "new_code" in st.session_state:
        st.markdown("### 🛡️ Security Audit Report")
        st.info(st.session_state.get("audit_report", "ઓડિટ ઉપલબ્ધ નથી."))

        st.code(st.session_state["new_code"], language="python")
        if st.button("✅ Approve & Live Upgrade AI"):
            g = Github(GITHUB_TOKEN)
            repo = g.get_repo(REPO_NAME)
            repo.update_file(
                "app.py",
                f"Self-Upgrade: {dev_cmd[:40]}",
                st.session_state["new_code"],
                st.session_state["file_sha"]
            )
            st.balloons()
            st.success("🎉 AI અપગ્રેડ થઈ ગયું! GitHub પર નવું વર્ઝન સેવ થયું છે અને ૩૦ સેકન્ડમાં વેબસાઈટ અપડેટ થશે.")
            del st.session_state["new_code"]
            if "audit_report" in st.session_state:
                del st.session_state["audit_report"]

    st.markdown("---")
    st.subheader("🕒 Version History & Rollback")
    if GITHUB_TOKEN and REPO_NAME:
        if st.button("🔄 વર્ઝન હિસ્ટ્રી લોડ કરો"):
            try:
                g = Github(GITHUB_TOKEN)
                repo = g.get_repo(REPO_NAME)
                commits = list(repo.get_commits(path="app.py")[:5])
                st.session_state["commits_list"] = commits
            except Exception as e:
                st.error(f"હિસ્ટ્રી મેળવવામાં એરર: {e}")

        if "commits_list" in st.session_state:
            for commit in st.session_state["commits_list"]:
                c_msg = commit.commit.message
                c_date = commit.commit.committer.date
                c_sha = commit.sha
                
                col_c1, col_c2 = st.columns([4, 1])
                with col_c1:
                    st.text(f"📌 {c_msg} (Date: {c_date})")
                with col_c2:
                    if st.button("⏪ Rollback", key=f"rollback_{c_sha}"):
                        try:
                            g = Github(GITHUB_TOKEN)
                            repo = g.get_repo(REPO_NAME)
                            file_content = repo.get_contents("app.py", ref=c_sha)
                            old_code = file_content.decoded_content.decode("utf-8")
                            
                            current_file = repo.get_contents("app.py")
                            repo.update_file(
                                "app.py",
                                f"Rollback to commit {c_sha[:7]}",
                                old_code,
                                current_file.sha
                            )
                            st.success(f"સફળતાપૂર્વક વર્ઝન {c_sha[:7]} પર રોલબેક થઈ ગયું!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Rollback Error: {e}")
    else:
        st.info("વર્ઝન હિસ્ટ્રી જોવા માટે GitHub Secrets સેટ હોવા જરૂરી છે.")

# ================= TAB 3: 24/7 AI NEWS & EVOLUTION LAB =================
elif selected_tab == "🌐 24/7 AI News":
    st.subheader("🌐 AI News Center & Self-Evolution Lab")
    st.caption("Google News RSS દ્વારા તાજા 8 AI સમાચાર લાવીને તમારા AI માટે સૂચનાઓ આપશે.")

    if st.button("🔄 લાઈવ AI News અને નવા Upgrade ચેક કરો"):
        with st.spinner("ગૂગલ ન્યૂઝ આરએસએસ (Google News RSS) સ્કેન કરી રહ્યું છે..."):
            raw_news = live_web_search("Artificial Intelligence AI models", max_results=8)
            news_prompt = f"""
            નીચે Google News RSS પરથી મળેલા તાજા AI સમાચારનો ડેટા છે:
            {raw_news}
            
            આ ડેટાના આધારે ગુજરાતીમાં બે ભાગમાં રિપોર્ટ આપો:
            1. 📰 તાજા AI સમાચાર અને નવા વર્ઝન (ટાઇટલ અને લિંક સાથે)
            2. 💡 મારા Self-Evolving AI માટે અપગ્રેડ સૂચના (આમાંથી કઈ નવી ટેકનોલોજી આપણે આપણા કોડમાં ઉમેરી શકીએ?)
            """
            news_report = client.models.generate_content(model=MODEL, contents=news_prompt).text
            st.markdown(news_report)