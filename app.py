import streamlit as st
import json
import os
from PIL import Image
from google import genai
from github import Github
import urllib.request
import xml.etree.ElementTree as ET
import urllib.parse
from gtts import gTTS
import io

# પેજ સેટિંગ
st.set_page_config(page_title="My Self-Evolving AI", page_icon="🧠", layout="wide")
st.title("🧠 My Self-Evolving All-Rounder AI (v2.4)")

# API Keys (Streamlit Secrets માંથી)
GEMINI_API_KEY = st.secrets["GEMINI_API_KEY"]
GITHUB_TOKEN = st.secrets.get("GITHUB_TOKEN", "")
REPO_NAME = st.secrets.get("REPO_NAME", "")

client = genai.Client(api_key=GEMINI_API_KEY)
MODEL = "gemini-3.5-flash-lite"
MEMORY_FILE = "ai_memory.json"

# --- ફ્રી લાઈવ ઈન્ટરનેટ સર્ચ (Google News RSS & Fallback Web Search) ---
def live_web_search(query, max_results=5):
    try:
        # જો કમાન્ડમાં AI News સંબંધિત હોય તો Google News RSS નો સીધો ઉપયોગ કરો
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

        # સામાન્ય સર્ચ માટે DuckDuckGo અથવા અન્ય પબ્લિક RSS ફૉલબૅક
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

# --- મેમરી સિસ્ટમ (Long-Term Memory) ---
def load_memory():
    if os.path.exists(MEMORY_FILE):
        with open(MEMORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"facts": [], "rules": []}

def save_memory(mem):
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(mem, f, ensure_ascii=False, indent=2)

memory = load_memory()

# --- ૩ મુખ્ય વિભાગો (Tabs) ---
tab1, tab2, tab3 = st.tabs([
    "💬 Personal Chat + AI Council",
    "🛠️ Developer & Self-Upgrade Chat",
    "🌐 24/7 AI News & Evolution Lab"
])

# ================= TAB 1: PERSONAL CHAT + AI COUNCIL + VISION + VOICE =================
with tab1:
    col1, col2 = st.columns([2, 1])
    with col1:
        mode = st.selectbox(
            "મોડ પસંદ કરો:",
            [
                "⚡ Fast All-Rounder", 
                "🏛️ AI Council (Top 5 AI Models + Master Judge)", 
                "🧠 Deep Thinking Engine",
                "🔍 Live Internet Deep Research"
            ]
        )
    with col2:
        uploaded_img = st.file_uploader("📷 Vision (ફોટો અપલોડ કરો)", type=["png", "jpg", "jpeg"])
    
    # Voice Intelligence Options
    voice_enabled = st.checkbox("🔊 AI બોલીને જવાબ આપે (Text-to-Speech)", value=False)
    audio_bytes_input = st.audio_input("🎤 બોલીને સવાલ પૂછો (Voice Input)")

    if "messages" not in st.session_state:
        st.session_state.messages = []

    for idx, msg in enumerate(st.session_state.messages):
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            
            # Feedback Learning for Assistant messages
            if msg["role"] == "assistant":
                feedback_key = f"feedback_{idx}"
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

    # Check for text prompt or audio input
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
        with st.chat_message("user"):
            st.markdown(active_prompt)
            if uploaded_img:
                st.image(uploaded_img, width=250)
            if is_audio_prompt:
                st.audio(audio_bytes_input)

        with st.chat_message("assistant"):
            if active_prompt.startswith("યાદ રાખ:"):
                fact = active_prompt.split(":", 1)[1].strip()
                memory["facts"].append(fact)
                save_memory(memory)
                final_ans = f"✅ મેં આ વાત મારી Long-Term Memory માં સેવ કરી લીધી છે: **{fact}**"
                st.markdown(final_ans)
            else:
                with st.spinner("વિચારી રહ્યું છું..."):
                    contents = []
                    if uploaded_img:
                        contents.append(Image.open(uploaded_img))
                    
                    if is_audio_prompt and audio_bytes_input:
                        try:
                            audio_part = genai.types.Part.from_bytes(
                                data=audio_bytes_input.getvalue(),
                                mime_type="audio/wav"
                            )
                            contents.append(audio_part)
                        except Exception as e:
                            st.warning(f"অડિયો ప్రాਸెస్ చేయడంలో ఎర్రర్: {e}")

                    base_context = f"Memory (Facts): {memory['facts']}\nRules/Corrections: {memory['rules']}\nUser Question: {active_prompt}"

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

                    # Voice Output Handling
                    if voice_enabled:
                        try:
                            tts = gTTS(text=final_ans, lang='gu', slow=False)
                            fp = io.BytesIO()
                            tts.write_to_fp(fp)
                            fp.seek(0)
                            st.audio(fp, format='audio/mp3')
                        except Exception as e:
                            # Fallback to English if Gujarati TTS fails or encounters issues
                            try:
                                tts = gTTS(text=final_ans, lang='en', slow=False)
                                fp = io.BytesIO()
                                tts.write_to_fp(fp)
                                fp.seek(0)
                                st.audio(fp, format='audio/mp3')
                            except Exception as inner_e:
                                st.error(f"TTS Error: {inner_e}")

        st.session_state.messages.append({"role": "assistant", "content": final_ans})
        st.rerun()

# ================= TAB 2: DEVELOPER & SELF-UPGRADE CHAT =================
with tab2:
    st.subheader("🛠️ Developer Chat — કોડ અને Self-Improvement Engine")
    st.info("અહીં તમે જે કમાન્ડ આપશો, AI પોતાનો `app.py` કોડ વાંચશે, Security Check કરશે અને નવો અપગ્રેડેડ કોડ બનાવશે.")

    dev_cmd = st.text_area("અપગ્રેડ કમાન્ડ લખો:", placeholder="દા.ત. ચેટમાં વોઈસ ફીચર ઉમેર અથવા કોઈ નવું ટૂલ ઉમેર...")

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
                2. જૂના કોઈ પણ ફીચર તૂટવા ન જોઈએ.
                3. કોડ સુરક્ષિત (Security Audited) અને એરર વગરનો હોવો જોઈએ.
                4. કોઈ વધારાની વાત વગર માત્ર સંપૂર્ણ અપડેટેડ Python કોડ જ આપજે. 
                5. જો મોડેલ રિસ્પોન્સમાં ```python અને ``` માર્કડાઉન ટેગ્સ આવે, તો તેને સંપૂર્ણપણે સાફ કરીને માત્ર શુદ્ધ પાયથોન કોડ જ આપજે જેથી SyntaxError ન થાય.
                """
                new_code = client.models.generate_content(model=MODEL, contents=upgrade_prompt).text
                
                # Strict code cleaning to avoid markdown and syntax errors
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
                st.success("✅ નવો કોડ તૈયાર છે! નીચે ચેક કરીને Approve કરો.")

    if "new_code" in st.session_state:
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

# ================= TAB 3: 24/7 AI NEWS & EVOLUTION LAB =================
with tab3:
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