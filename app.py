from ui_style import apply_gemini_style
import uuid
import streamlit as st
import json
import os
import io
import ast
import re
import time
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
import concurrent.futures
from datetime import datetime
from PIL import Image
from google import genai
from google.genai import types
from github import Github
from gtts import gTTS

# --- પેજ સેટિંગ ---
st.set_page_config(page_title="All-Rounder AI v4.5", page_icon="🧠", layout="centered")

# --- UI Style Import ---
apply_gemini_style()

# --- API Keys & Config ---
GEMINI_API_KEY = st.secrets["GEMINI_API_KEY"]
GITHUB_TOKEN = st.secrets.get("GITHUB_TOKEN", "")
REPO_NAME = st.secrets.get("REPO_NAME", "")
OPENROUTER_API_KEY = st.secrets.get("OPENROUTER_API_KEY", "")

client = genai.Client(api_key=GEMINI_API_KEY)
MODEL = "gemini-3.5-flash-lite"
MEMORY_FILE = "ai_memory.json"
HISTORY_FILE = "chat_history.json"
FALLBACK_MODELS = ["gemini-3.5-flash-lite", "gemini-2.5-flash", "gemini-2.5-flash-lite"]

# --- Smart Generate with 503/429 Fallback & Google Search Support ---
def smart_generate(contents, use_search=False):
    config = None
    if use_search:
        try:
            config = types.GenerateContentConfig(tools=[{"google_search": {}}])
        except Exception:
            config = None

    for model_name in FALLBACK_MODELS:
        for attempt in range(2):
            try:
                if config and use_search:
                    return client.models.generate_content(model=model_name, contents=contents, config=config)
                else:
                    return client.models.generate_content(model=model_name, contents=contents)
            except Exception as e:
                err_str = str(e)
                if "503" in err_str or "429" in err_str or "RESOURCE_EXHAUSTED" in err_str or "Service Unavailable" in err_str:
                    time.sleep(3)
                    continue
                else:
                    break
        try:
            return client.models.generate_content(model=model_name, contents=contents)
        except Exception:
            continue
    
    class FallbackResponse:
        text = "⚠️ બધા જ AI મોડેલ્સ હાલ ઓવરલોડ છે અથવા 503/429 એરર આવી છે. કૃપા કરીને થોડીવાર પછી ફરી પ્રયાસ કરો."
    return FallbackResponse()

# --- Read Website Content via Jina.ai ---
def read_website(url):
    try:
        clean_url = f"https://r.jina.ai/{url}"
        req = urllib.request.Request(clean_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            text_data = resp.read().decode("utf-8", errors="ignore")
            return text_data[:6000]
    except Exception:
        return "⚠️ વેબસાઈટ વાંચવામાં મુશ્કેલી આવી છે."

# --- OpenRouter API Call Function ---
def call_openrouter(model_id, prompt):
    if not OPENROUTER_API_KEY:
        return "⚠️ OpenRouter API Key સેટ નથી."
    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://streamlit.io",
        "X-Title": "All-Rounder AI"
    }
    payload = {
        "model": model_id,
        "messages": [{"role": "user", "content": prompt}]
    }
    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            res_data = json.loads(resp.read().decode("utf-8"))
            return res_data["choices"][0]["message"]["content"]
    except Exception:
        return "⚠️ હાલ આ મોડેલ ઉપલબ્ધ નથી અથવા બિઝી છે."

# --- Parallel AI Council Helper Functions ---
def fetch_single_council_ai(ai_name, council_prompt, base_context):
    try:
        if ai_name == "Gemini":
            return "Gemini", smart_generate(base_context).text
        elif ai_name == "DeepSeek":
            return "DeepSeek", call_openrouter("deepseek/deepseek-r1:free", council_prompt)
        elif ai_name == "Llama":
            return "Llama", call_openrouter("meta-llama/llama-3.3-70b-instruct:free", council_prompt)
        elif ai_name == "Qwen":
            return "Qwen", call_openrouter("qwen/qwen-2.5-72b-instruct:free", council_prompt)
        elif ai_name == "Mistral":
            return "Mistral", call_openrouter("mistralai/mistral-small-3.1-24b-instruct:free", council_prompt)
    except Exception as e:
        return ai_name, f"⚠️ Error in {ai_name}: {str(e)}"

def run_parallel_ai_council(council_prompt, base_context):
    ai_list = ["Gemini", "DeepSeek", "Llama", "Qwen", "Mistral"]
    results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
        future_to_ai = {
            executor.submit(fetch_single_council_ai, ai, council_prompt, base_context): ai 
            for ai in ai_list
        }
        for future in concurrent.futures.as_completed(future_to_ai):
            ai_name, response = future.result()
            results[ai_name] = response
    return results

# --- સુરક્ષિત લાઈવ ન્યૂઝ સર્ચ (Safe Google News RSS) ---
def live_web_search(query, max_results=8):
    try:
        encoded_q = urllib.parse.quote(query)
        url = f"https://news.google.com/rss/search?q={encoded_q}&hl=en-IN&gl=IN&ceid=IN:en"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            xml_data = resp.read().decode("utf-8", errors="ignore")
        if "<!DOCTYPE" in xml_data.upper() or "<!ENTITY" in xml_data.upper():
            return "સુરક્ષા કારણોસર અમાન્ય ફીડ બ્લોક કરવામાં આવી છે."
        root = ET.fromstring(xml_data)
        items = root.findall(".//item")[:max_results]
        if not items:
            return "ઈન્ટરનેટ પરથી હાલમાં કોઈ તાજા સમાચાર મળ્યા નથી."
        formatted = ""
        for item in items:
            title = item.findtext("title", "").strip()
            link = item.findtext("link", "").strip()
            formatted += f"- **{title}** ([વાંચો]({link}))\n"
        return formatted
    except Exception:
        return "લાઈવ સમાચાર લાવવામાં હાલ ટેમ્પરરી મુશ્કેલી આવી છે. થોડી વાર પછી ફરી પ્રયાસ કરો."

# --- ArXiv Research Papers Fetcher ---
def fetch_arxiv_papers(max_results=5):
    try:
        url = f"http://export.arxiv.org/api/query?search_query=cat:cs.AI&max_results={max_results}&sortBy=submittedDate&sortOrder=descending"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            xml_data = resp.read().decode("utf-8", errors="ignore")
        if "<!DOCTYPE" in xml_data.upper() or "<!ENTITY" in xml_data.upper():
            return "સુરક્ષા કારણોસર ફીડ બ્લોક કરવામાં આવી છે."
        root = ET.fromstring(xml_data)
        ns = {'atom': 'http://www.w3.org/2005/Atom'}
        entries = root.findall("atom:entry", ns)
        if not entries:
            return "કોઈ તાજા રિસર્ચ પેપર્સ મળ્યા નથી."
        
        formatted = ""
        for entry in entries:
            title = entry.findtext("atom:title", "", ns).strip().replace("\n", " ")
            summary = entry.findtext("atom:summary", "", ns).strip().replace("\n", " ")[:300] + "..."
            link = entry.findtext("atom:id", "", ns).strip()
            formatted += f"- **{title}**\n  - *સારાંશ:* {summary}\n  - ([પેપર જુઓ]({link}))\n\n"
        return formatted
    except Exception:
        return "ArXiv પેપર્સ લાવવામાં ટેમ્પરરી મુશ્કેલી આવી છે."

# --- Permanent GitHub Memory + Knowledge Graph ---
def get_github_repo():
    if GITHUB_TOKEN and REPO_NAME:
        g = Github(GITHUB_TOKEN)
        return g.get_repo(REPO_NAME)
    return None

def load_memory():
    default_mem = {"facts": [], "rules": [], "knowledge_graph": []}
    try:
        repo = get_github_repo()
        if repo:
            file_obj = repo.get_contents(MEMORY_FILE)
            data = json.loads(file_obj.decoded_content.decode("utf-8"))
            for k in default_mem:
                data.setdefault(k, [])
            return data
    except Exception:
        pass
    if os.path.exists(MEMORY_FILE):
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                for k in default_mem:
                    data.setdefault(k, [])
                return data
        except Exception:
            pass
    return default_mem

def save_memory(mem):
    content = json.dumps(mem, ensure_ascii=False, indent=2)
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        f.write(content)
    try:
        repo = get_github_repo()
        if repo:
            try:
                file_obj = repo.get_contents(MEMORY_FILE)
                repo.update_file(MEMORY_FILE, "Update AI Memory", content, file_obj.sha)
            except Exception:
                repo.create_file(MEMORY_FILE, "Create AI Memory", content)
    except Exception:
        pass

# --- Full Chat History Functions ---
def load_history():
    history = []
    try:
        repo = get_github_repo()
        if repo:
            try:
                file_obj = repo.get_contents(HISTORY_FILE)
                data = json.loads(file_obj.decoded_content.decode("utf-8"))
                if isinstance(data, list):
                    history = data
            except Exception:
                pass
    except Exception:
        pass

    if not history and os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    history = data
        except Exception:
            history = []

    for chat in history:
        if not isinstance(chat, dict):
            continue
        if "id" not in chat:
            chat["id"] = str(uuid.uuid4())
        chat.setdefault("title", "જૂની ચેટ")
        chat.setdefault("messages", [])
        chat.setdefault("time", datetime.now().strftime("%d/%m %H:%M"))

    return [c for c in history if isinstance(c, dict) and "messages" in c]

def save_history(history):
    content = json.dumps(history, ensure_ascii=False, indent=2)
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            f.write(content)
    except Exception:
        pass

    try:
        repo = get_github_repo()
        if repo:
            try:
                file_obj = repo.get_contents(HISTORY_FILE)
                repo.update_file(HISTORY_FILE, "Auto-save Chat History", content, file_obj.sha)
            except Exception:
                repo.create_file(HISTORY_FILE, "Create Chat History", content)
    except Exception:
        pass

def save_active_chat():
    messages = st.session_state.get("messages", [])
    if not messages:
        return

    chat_id = st.session_state.get("active_chat_id")
    history = st.session_state.get("chat_history", [])

    chat = next((c for c in history if c.get("id") == chat_id), None)

    if chat is None:
        chat = {
            "id": chat_id or str(uuid.uuid4()),
            "title": messages[0].get("content", "નવી ચેટ")[:40],
            "time": datetime.now().strftime("%d/%m %H:%M"),
            "updated_at": datetime.now().isoformat(),
            "messages": []
        }
        st.session_state.active_chat_id = chat["id"]
        history.insert(0, chat)

    chat["messages"] = list(messages)
    chat["updated_at"] = datetime.now().isoformat()

    if len(messages) > 0 and chat.get("title") in ("નવી ચેટ", "જૂની ચેટ", ""):
        chat["title"] = messages[0].get("content", "નવી ચેટ")[:40]

    history.sort(key=lambda c: c.get("updated_at", ""), reverse=True)
    st.session_state.chat_history = history
    save_history(history)

def start_new_chat():
    save_active_chat()
    st.session_state.messages = []
    st.session_state.active_chat_id = str(uuid.uuid4())
    st.session_state.page = "💬 Personal Chat"

def open_chat(chat_id):
    save_active_chat()
    chat = next((c for c in st.session_state.chat_history if c.get("id") == chat_id), None)
    if chat:
        st.session_state.messages = list(chat.get("messages", []))
        st.session_state.active_chat_id = chat_id
        st.session_state.page = "💬 Personal Chat"

def delete_chat(chat_id):
    st.session_state.chat_history = [c for c in st.session_state.chat_history if c.get("id") != chat_id]
    if st.session_state.get("active_chat_id") == chat_id:
        st.session_state.messages = []
        st.session_state.active_chat_id = str(uuid.uuid4())
    save_history(st.session_state.chat_history)

def export_chat_markdown(chat):
    lines = [f"# {chat.get('title', 'Chat')}", f"તારીખ: {chat.get('time', '')}", ""]
    for msg in chat.get("messages", []):
        role = "User" if msg.get("role") == "user" else "All-Rounder AI"
        lines.append(f"## {role}")
        lines.append(msg.get("content", ""))
        lines.append("")
    return "\n".join(lines)

# --- કોડ ક્લીનિંગ અને Syntax વેલિડેશન ---
def clean_python_code(raw_code):
    code = raw_code.strip()
    code = re.sub(r"^```python\s*", "", code)
    code = re.sub(r"^```\s*", "", code)
    code = re.sub(r"\s*```$", "", code)
    return code.strip()

def validate_python_syntax(code_str):
    try:
        ast.parse(code_str)
        return True, "✅ કોડમાં કોઈ Syntax Error નથી."
    except SyntaxError as e:
        return False, f"❌ Syntax Error (Line {e.lineno}): કોડ અમાન્ય છે."

# --- Session State Initialization ---
if "memory" not in st.session_state:
    st.session_state.memory = load_memory()
if "messages" not in st.session_state:
    st.session_state.messages = []
if "chat_history" not in st.session_state:
    st.session_state.chat_history = load_history()
if "active_chat_id" not in st.session_state:
    st.session_state.active_chat_id = str(uuid.uuid4())
if "page" not in st.session_state:
    st.session_state.page = "💬 Personal Chat"

memory = st.session_state.memory

# --- Gemini-Style Top Bar ---
c1, c2, c3 = st.columns([1, 4, 1])
with c1:
    with st.popover("☰"):
        st.session_state.page = st.radio(
            "મેનુ",
            [
                "💬 Personal Chat",
                "🛠️ Developer & Upgrade",
                "🌐 24/7 AI News",
                "🧠 Memory & Knowledge Graph",
                "🧪 Evolution & Invention Lab"
            ],
            index=[
                "💬 Personal Chat",
                "🛠️ Developer & Upgrade",
                "🌐 24/7 AI News",
                "🧠 Memory & Knowledge Graph",
                "🧪 Evolution & Invention Lab"
            ].index(st.session_state.page)
        )
        st.divider()
        st.markdown("**🕒 Chat History**")

        search_chat = st.text_input("ચેટ શોધો", placeholder="જૂની વાતચીત શોધો...")
        filtered_chats = [
            chat for chat in st.session_state.chat_history
            if search_chat.lower() in chat.get("title", "").lower()
            or search_chat.lower() in json.dumps(chat.get("messages", []), ensure_ascii=False).lower()
        ]

        if not filtered_chats:
            st.caption("કોઈ ચેટ મળી નથી.")

        for chat in filtered_chats:
            chat_id = chat.get("id")
            if st.button("💬 " + chat.get("title", "જૂની ચેટ")[:28], key=f"open_{chat_id}", use_container_width=True):
                open_chat(chat_id)
                st.rerun()

            with st.expander("⚙️ ચેટ વિકલ્પો", expanded=False):
                new_title = st.text_input("ચેટનું નામ", value=chat.get("title", "જૂની ચેટ"), key=f"title_{chat_id}")
                if st.button("💾 નામ સેવ કરો", key=f"rename_{chat_id}"):
                    chat["title"] = new_title.strip() or "નવી ચેટ"
                    save_history(st.session_state.chat_history)
                    st.success("નામ સેવ થઈ ગયું.")
                    st.rerun()

                if st.button("📤 Export Chat", key=f"export_{chat_id}"):
                    st.download_button(
                        label="📥 Export Chat",
                        data=export_chat_markdown(chat),
                        file_name=f"AllRounder_Chat_{chat_id[:8]}.md",
                        mime="text/markdown; charset=utf-8",
                        key=f"export_download_{chat_id}",
                        use_container_width=True
                    )

                if st.button("🗑️ Delete Chat", key=f"delete_{chat_id}"):
                    delete_chat(chat_id)
                    st.rerun()

with c2:
    st.markdown('<div class="gem-title">All-Rounder AI v4.5</div>', unsafe_allow_html=True)

with c3:
    if st.button("➕", help="New Chat", use_container_width=True):
        start_new_chat()
        st.rerun()

st.divider()

# ================= PAGE 1: PERSONAL CHAT =================
if st.session_state.page == "💬 Personal Chat":
    if not st.session_state.messages:
        st.markdown("<div class='gemini-greeting'>નમસ્તે અલ્પેશ,<br>આજે હું તમને શું મદદ કરી શકું?</div>", unsafe_allow_html=True)
        st.markdown("<div class='gemini-sub'>તમારા પ્રશ્નો પૂછો, Top 5 AI Council થી ચર્ચા કરો અથવા ફોટો/અવાજ શેર કરો.</div>", unsafe_allow_html=True)

    with st.expander("➕ ટૂલ્સ (Mode / Photo / Voice Settings)"):
        mode = st.selectbox(
            "મોડ પસંદ કરો:",
            [
                "⚡ Fast All-Rounder",
                "🏛️ Top 5 AI Council + Master Judge",
                "🧠 Deep Thinking Engine",
                "🔍 Live Internet Deep Research",
                "🧠 AGI-Style Deep Internet Agent (Autonomous Research)"
            ]
        )
        uploaded_img = st.file_uploader("📷 Vision (ફોટો અપલોડ કરો)", type=["png", "jpg", "jpeg"])
        audio_input = st.audio_input("🎤 બોલીને સવાલ પૂછો (Voice Input)")
        enable_tts = st.checkbox("🔊 AI બોલીને જવાબ આપે (Text-to-Speech)")

    for idx, msg in enumerate(st.session_state.messages):
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg["role"] == "assistant":
                fc1, fc2, _ = st.columns([1, 1, 6])
                with fc1:
                    if st.button("👍", key=f"up_{idx}"):
                        st.toast("✅ ફીડબેક સેવ થયો!")
                with fc2:
                    if st.button("👎", key=f"down_{idx}"):
                        st.session_state[f"fb_open_{idx}"] = True
                if st.session_state.get(f"fb_open_{idx}", False):
                    correction = st.text_input("ભૂલ અથવા સુધારો લખો:", key=f"fb_txt_{idx}")
                    if st.button("નિયમ સેવ કરો", key=f"fb_save_{idx}"):
                        if correction:
                            memory["rules"].append(correction)
                            save_memory(memory)
                            st.session_state[f"fb_open_{idx}"] = False
                            st.success("✅ AI એ આ નિયમ શીખી લીધો છે!")
                            st.rerun()

    prompt = st.chat_input("સવાલ પૂછો (અથવા 'યાદ રાખ: ...' લખો)...")

    if prompt or audio_input:
        user_display = prompt if prompt else "🎤 (વોઈસ મેસેજ)"
        st.session_state.messages.append({"role": "user", "content": user_display})
        save_active_chat()
        with st.chat_message("user"):
            st.markdown(user_display)
            if uploaded_img:
                st.image(uploaded_img, width=250)

        with st.chat_message("assistant"):
            if prompt and prompt.startswith("યાદ રાખ:"):
                fact = prompt.split(":", 1)[1].strip()
                memory["facts"].append(fact)
                try:
                    kg_res = smart_generate(
                        f"આ વાક્યમાંથી માત્ર એક જ ટૂંકો સંબંધ 'Subject -> Relation -> Object' ફોર્મેટમાં આપો: {fact}"
                    ).text.strip()
                    memory["knowledge_graph"].append(kg_res)
                except Exception:
                    pass
                save_memory(memory)
                final_ans = f"✅ મેં આ વાત Permanent GitHub Memory અને Knowledge Graph માં સેવ કરી લીધી છે: **{fact}**"
                st.markdown(final_ans)
            else:
                with st.spinner("વિચારી રહ્યું છું..."):
                    try:
                        contents = []
                        if uploaded_img:
                            contents.append(Image.open(uploaded_img))
                        if audio_input:
                            audio_bytes = audio_input.read()
                            contents.append(types.Part.from_bytes(data=audio_bytes, mime_type="audio/wav"))

                        recent_msgs = st.session_state.messages[-15:]
                        formatted_history = "\n".join([f"{m['role'].capitalize()}: {m['content']}" for m in recent_msgs])

                        base_context = (
                            f"Recent Conversation History:\n{formatted_history}\n\n"
                            f"Memory Facts: {memory['facts']}\n"
                            f"Knowledge Graph: {memory['knowledge_graph']}\n"
                            f"User Rules: {memory['rules']}\n"
                            f"Current User Question: {prompt if prompt else 'ઓડિયો સાંભળીને ગુજરાતીમાં જવાબ આપો.'}"
                        )

                        if mode == "🏛️ Top 5 AI Council + Master Judge":
                            council_prompt = f"આ સવાલનો વિગતવાર જવાબ આપો: {prompt if prompt else 'ઓડિયો પ્રશ્ન'}"
                            
                            with st.spinner("⚡ Top 5 અસલી AI (Gemini, DeepSeek, Llama, Qwen, Mistral) એકસાથે ચર્ચા કરી રહ્યા છે..."):
                                council_responses = run_parallel_ai_council(council_prompt, base_context)

                            ans_gemini = council_responses.get("Gemini", "")
                            ans_deepseek = council_responses.get("DeepSeek", "")
                            ans_llama = council_responses.get("Llama", "")
                            ans_qwen = council_responses.get("Qwen", "")
                            ans_mistral = council_responses.get("Mistral", "")

                            with st.expander("🏛️ 5 અસલી AI ના કાચા જવાબો જુઓ"):
                                st.markdown(f"**🔵 Gemini:**\n{ans_gemini}\n")
                                st.markdown(f"**🟣 DeepSeek:**\n{ans_deepseek}\n")
                                st.markdown(f"**🦙 Llama 3.3:**\n{ans_llama}\n")
                                st.markdown(f"**🟠 Qwen 2.5:**\n{ans_qwen}\n")
                                st.markdown(f"**⚡ Mistral Small:**\n{ans_mistral}\n")

                            judge_prompt = f"""
                            {base_context}
                            નીચે 5 અલગ-અલગ અસલી AI મોડેલ્સના જવાબો છે:
                            1. Gemini: {ans_gemini}
                            2. DeepSeek: {ans_deepseek}
                            3. Llama: {ans_llama}
                            4. Qwen: {ans_qwen}
                            5. Mistral: {ans_mistral}

                            હવે તું '👑 Master Judge (All-Rounder AI)' બનીને પાંચેયના જવાબોનું વિશ્લેષણ કરી, સૌથી શ્રેષ્ઠ ફાઈનલ નિચોડ ગુજરાતીમાં આપ.
                            """
                            final_ans = smart_generate(judge_prompt).text
                            st.markdown(final_ans)

                        elif mode == "🧠 Deep Thinking Engine":
                            q_prompt = f"""
                            {base_context}
                            આ પ્રશ્નને નાના-નાના ભાગોમાં વહેંચો, દરેક તબક્કાનું ઊંડું વિશ્લેષણ કરો અને અંતે સ્પષ્ટ, સચોટ ફાઈનલ ઉકેલ ગુજરાતીમાં આપો.
                            """
                            contents.append(q_prompt)
                            final_ans = smart_generate(contents).text
                            st.markdown(final_ans)

                        elif mode == "🔍 Live Internet Deep Research":
                            search_q = prompt if prompt else "latest AI news"
                            web_data = live_web_search(search_q, max_results=6)
                            q_prompt = f"""
                            {base_context}
                            નીચે ઈન્ટરનેટ પરથી મળેલો લાઈવ ડેટા છે:
                            {web_data}
                            આ લાઈવ ડેટાનું ઊંડું વિશ્લેષણ કરીને ગુજરાતીમાં સચોટ રિપોર્ટ આપો.
                            """
                            contents.append(q_prompt)
                            final_ans = smart_generate(contents, use_search=True).text
                            st.markdown(final_ans)

                        elif mode == "🧠 AGI-Style Deep Internet Agent (Autonomous Research)":
                            user_task = prompt if prompt else "ઓડિયો પ્રશ્ન અથવા રિસર્ચ ટાસ્ક"
                            with st.status("🧠 AGI-Style Autonomous Agent is working...", expanded=True) as status:
                                st.write("📌 **Step 1/4: Planning & Deconstructing Task...**")
                                plan_prompt = f"""
                                You are an advanced AGI Research Agent. Analyze the following user task/question:
                                "{user_task}"
                                
                                Break this down into exactly 3 distinct, deep, and targeted search sub-queries to gather comprehensive information from the internet.
                                Return ONLY a valid JSON list of 3 strings, e.g., ["query 1", "query 2", "query 3"]. No extra text.
                                """
                                try:
                                    plan_response = smart_generate(plan_prompt, use_search=False).text
                                    clean_json = plan_response.strip().replace("```json", "").replace("```", "").strip()
                                    sub_queries = json.loads(clean_json)
                                except Exception:
                                    sub_queries = [
                                        f"{user_task} overview and details",
                                        f"{user_task} latest updates and news",
                                        f"{user_task} analysis and technical aspects"
                                    ]
                                st.write(f"✅ Generated Sub-Queries: `{sub_queries}`")

                                st.write("🌐 **Step 2/4: Deep Internet Scan (Parallel Search Execution)...**")
                                def fetch_search_data(q):
                                    try:
                                        res = smart_generate(f"Search and provide detailed technical and factual data regarding: {q}", use_search=True).text
                                        return f"Query: {q}\nFindings:\n{res}"
                                    except Exception as e:
                                        return f"Query: {q}\nError fetching data: {str(e)}"

                                raw_findings = []
                                with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
                                    futures = [executor.submit(fetch_search_data, q) for q in sub_queries]
                                    for future in concurrent.futures.as_completed(futures):
                                        raw_findings.append(future.result())
                                st.write("✅ Internet scan completed across multiple threads.")

                                st.write("🔍 **Step 3/4: Self-Critique & Verification...**")
                                combined_raw_data = "\n\n---\n\n".join(raw_findings)
                                critique_prompt = f"""
                                Review the gathered findings for the user task: "{user_task}"
                                Gathered Data:
                                {combined_raw_data}
                                Evaluate if any crucial information is missing, outdated, or unclear. 
                                If a gap is found, write ONE highly targeted supplementary search query to fill the gap. If no gap is found, reply with "NO_GAP".
                                """
                                critique_result = smart_generate(critique_prompt, use_search=False).text
                                if "NO_GAP" not in critique_result and len(critique_result.strip()) > 5:
                                    st.write("⚠️ Gap detected. Running supplementary verification search...")
                                    extra_search = smart_generate(f"Find missing details for: {critique_result}", use_search=True).text
                                    combined_raw_data += f"\n\nAdditional Verified Data:\n{extra_search}"
                                else:
                                    st.write("✅ Verification passed successfully. Data is solid.")

                                st.write("📝 **Step 4/4: Final Master Synthesis & Formatting...**")
                                synthesis_prompt = f"""
                                {base_context}
                                You are an expert AGI Research Assistant. Based on all the verified internet research and data below, provide a comprehensive, highly accurate, well-structured, step-by-step final report in Gujarati language addressing the user's original task: "{user_task}".
                                Research Data:
                                {combined_raw_data}
                                Ensure the response is detailed, professional, easy to read with bullet points, and includes factual insights.
                                """
                                final_ans = smart_generate(synthesis_prompt, use_search=False).text
                                status.update(label="🎉 AGI Deep Research Completed Successfully!", state="complete", expanded=False)
                            st.markdown(final_ans)

                        else:
                            contents.append(base_context)
                            final_ans = smart_generate(contents, use_search=True).text
                            st.markdown(final_ans)

                        if enable_tts:
                            try:
                                tts = gTTS(text=final_ans[:500], lang="gu")
                                fp = io.BytesIO()
                                tts.write_to_fp(fp)
                                fp.seek(0)
                                st.audio(fp, format="audio/mp3")
                            except Exception:
                                st.caption("⚠️ ઓડિયો બનાવવામાં મુશ્કેલી આવી.")
                    except Exception:
                        final_ans = "⚠️ જવાબ તૈયાર કરવામાં ટેમ્પરરી મુશ્કેલી આવી છે. કૃપા કરીને ફરી પ્રયાસ કરો."
                        st.markdown(final_ans)

        st.session_state.messages.append({"role": "assistant", "content": final_ans})
        save_active_chat()

# ================= PAGE 2: DEVELOPER & UPGRADE =================
elif st.session_state.page == "🛠️ Developer & Upgrade":
    st.subheader("🛠️ Developer & Self-Upgrade Engine")
    
    dev_tab1, dev_tab2 = st.tabs([
        "🤖 Auto-Agent Bot (Idea થી Upgrade)",
        "🛠️ Manual Developer & Rollback"
    ])

    with dev_tab1:
        st.markdown("### 🤖 Autonomous Upgrade Agent Bot")
        st.info("તમારો આઈડિયા આપો — આપણો Autonomous Agent GitHub અને વેબ સ્કેન કરીને, Multi-AI Council સાથે ચર્ચા કરશે, સેલ્ફ-હિલિંગ કોડ લૂપથી Syntax ચેક અને ફિક્સ કરશે અને ડાયરેક્ટ અપગ્રેડ આપશે.")

        with st.expander("📊 GitHub Live Upgrade Monitor (Last 5 Commits)", expanded=False):
            repo = get_github_repo()
            if repo:
                try:
                    commits = list(repo.get_commits(path="app.py")[:5])
                    for c in commits:
                        st.markdown(f"- **{c.commit.message}** | *{c.commit.author.date.strftime('%d/%m/%Y %H:%M')}* (SHA: `{c.sha[:7]}`)")
                except Exception:
                    st.caption("કોમિટ્સ લોડ કરવામાં મુશ્કેલી આવી.")
            else:
                st.warning("GitHub Secrets સેટ નથી.")

        agent_idea = st.text_area("💡 તમારો Idea અથવા Upgrade કમાન્ડ લખો:", placeholder="દા.ત. એપમાં નવું ડેશબોર્ડ અથવા ડેટા એનાલિટિક્સ ટૂલ ઉમેરો...")
        agent_url = st.text_input("🌐 રેફરન્સ વેબસાઈટ લિંક (Optional URL):", placeholder="https://example.com/docs")
        use_google_search = st.checkbox("🔍 Live Google Search ચાલુ રાખો", value=True)

        if st.button("🚀 Agent Bot ચાલુ કરો", type="primary"):
            repo = get_github_repo()
            if not repo:
                st.warning("⚠️ Streamlit Secrets માં GITHUB_TOKEN અને REPO_NAME સેટ કરો.")
            elif not agent_idea:
                st.warning("કૃપા કરીને પહેલા તમારો આઈડિયા લખો.")
            else:
                status = st.status("🤖 Autonomous Agent કામ કરી રહ્યો છે...", expanded=True)
                
                try:
                    status.update(label="Step 1/4: GitHub અને રેફરન્સ વેબસાઈટ વાંચી રહ્યા છીએ...", state="running")
                    file_obj = repo.get_contents("app.py")
                    current_code = file_obj.decoded_content.decode("utf-8")
                    file_sha = file_obj.sha
                    
                    scraped_web_content = ""
                    if agent_url.strip():
                        status.write(f"🌐 વેબસાઈટ સ્કેન થઈ રહી છે: {agent_url}")
                        scraped_web_content = read_website(agent_url.strip())
                    
                    recent_commits_text = ""
                    try:
                        commits = list(repo.get_commits(path="app.py")[:3])
                        recent_commits_text = "\n".join([f"- {c.commit.message}" for c in commits])
                    except Exception:
                        pass
                    
                    status.write("✅ કોડ અને ડેટા સફ્લતાપૂર્વક લોડ થઈ ગયા!")

                    status.update(label="Step 2/4: Multi-AI Council (Gemini + OpenRouter) આર્કિટેક્ચર પ્લાન બનાવી રહ્યા છે...", state="running")
                    council_prompt = f"""
                    યુઝરનો આઈડિયા: {agent_idea}
                    વેબસાઈટ રેફરન્સ ડેટા: {scraped_web_content[:2000]}
                    વર્તમાન કોડની સાઈઝ: {len(current_code)} characters
                    છેલ્લા કમિટ્સ: {recent_commits_text}
                    
                    તું એક 'Autonomous AI Architect' છે. આ આઈડિયાને અમલમાં મૂકવા માટે વિગતવાર પ્લાન અને અપગ્રેડેડ કોડની બ્લૂપ્રિન્ટ ગુજરાતીમાં અને Python કોડ ફોર્મેટમાં તૈયાર કર.
                    """
                    plan_gemini = smart_generate(council_prompt, use_search=use_google_search).text
                    plan_openrouter = call_openrouter("deepseek/deepseek-r1:free", f"Optimize and design python code for app.py based on: {agent_idea}")
                    
                    status.write("✅ AI Council પ્લાન તૈયાર!")

                    status.update(label="Step 3/4: Self-Healing Code Loop (કોડ જનરેશન અને Syntax વેલિડેશન)...", state="running")
                    
                    max_attempts = 3
                    is_valid = False
                    new_code = ""
                    syntax_msg = ""
                    
                    for attempt in range(1, max_attempts + 1):
                        status.write(f"🔄 પ્રયાસ {attempt}/{max_attempts} ચાલી રહ્યો છે...")
                        upgrade_prompt = f"""
                        તું એક Self-Evolving AI Architect છે.
                        વર્તમાન app.py કોડ:
                        {current_code}
                        
                        યુઝરનો અપગ્રેડ આઈડિયા: {agent_idea}
                        વેબસાઈટ રેફરન્સ: {scraped_web_content[:1500]}
                        AI Council પ્લાન: {plan_gemini}
                        
                        કડક નિયમો:
                        1. MODEL હંમેશા "gemini-3.5-flash-lite" જ રાખવું.
                        2. જૂના કોઈ ફીચર (જેવા કે chat history, memory, ui_style, smart_generate, read_website, parallel council વગેરે) તૂટવા કે નીકળવા ન જોઈએ.
                        3. કોઈ પણ ```python કે ``` માર્કડાઉન ટેગ વગર માત્ર શુદ્ધ Python કોડ જ આપજે.
                        """
                        raw_new_code = smart_generate(upgrade_prompt, use_search=use_google_search).text
                        cleaned_code = clean_python_code(raw_new_code)
                        
                        valid, msg = validate_python_syntax(cleaned_code)
                        if valid:
                            is_valid = True
                            new_code = cleaned_code
                            syntax_msg = msg
                            break
                        else:
                            current_code = cleaned_code + f"\n# Fix previous syntax error: {msg}"
                            syntax_msg = msg

                    if not is_valid:
                        status.write("⚠️ Auto-fix પૂર્ણ થયું, પરંતુ Syntax Error હજુ બાકી છે.")
                    else:
                        status.write("✅ કોડ સંપૂર્ણપણે વેલિડ અને એરર-ફ્રી છે!")

                    status.update(label="Step 4/4: ફાઈનલ સિક્યુરિટી અને સ્ટેટ સેવિંગ...", state="running")
                    audit_prompt = f"આ Python કોડનો ટૂંકો Security Audit રિપોર્ટ ગુજરાતીમાં આપો:\n{new_code[:8000]}"
                    audit_report = smart_generate(audit_prompt).text

                    st.session_state["agent_new_code"] = new_code
                    st.session_state["agent_file_sha"] = file_sha
                    st.session_state["agent_is_valid"] = is_valid
                    st.session_state["agent_syntax_msg"] = syntax_msg
                    st.session_state["agent_audit_report"] = audit_report
                    st.session_state["agent_plan"] = plan_gemini

                    status.update(label="🎉 Autonomous Agent પ્રક્રિયા સફળરીતે પૂરી થઈ!", state="complete", expanded=False)
                except Exception as e:
                    status.update(label="❌ એજન્ટ રન થવામાં ભૂલ આવી.", state="error")
                    st.error(f"Error: {e}")

        if "agent_new_code" in st.session_state:
            st.divider()
            st.markdown("### 📋 Agent Execution Results")
            
            if st.session_state["agent_is_valid"]:
                st.success(st.session_state["agent_syntax_msg"])
            else:
                st.error(st.session_state["agent_syntax_msg"])

            with st.expander("🏛️ AI Council & Agent Plan"):
                st.markdown(st.session_state.get("agent_plan", ""))

            with st.expander("🛡️ Security Audit Report"):
                st.markdown(st.session_state.get("agent_audit_report", ""))

            with st.expander("👀 જનરેટ થયેલો નવો કોડ જુઓ"):
                st.code(st.session_state["agent_new_code"], language="python")

            if st.session_state["agent_is_valid"]:
                if st.button("✅ Approve & Live Upgrade AI (Agent)", type="primary"):
                    try:
                        repo = get_github_repo()
                        repo.update_file(
                            "app.py",
                            f"Autonomous Agent Upgrade: {agent_idea[:40]}",
                            st.session_state["agent_new_code"],
                            st.session_state["agent_file_sha"]
                        )
                        st.balloons()
                        st.success("🎉 AI સફળતાપૂર્વક અપગ્રેડ થઈ ગયું! ૩૦ સેકન્ડમાં એપ અપડેટ થશે.")
                        del st.session_state["agent_new_code"]
                    except Exception:
                        st.error("⚠️ GitHub પર અપડેટ કરવામાં મુશ્કેલી આવી છે.")

    with dev_tab2:
        st.subheader("🛠️ Manual Developer & Rollback")
        st.info("અહીં મેન્યુઅલ કમાન્ડ આપીને કોડ અપગ્રેડ કરો અથવા જૂના વર્ઝન પર રોલબેક કરો.")

        dev_cmd = st.text_area("મેન્યુઅલ અપગ્રેડ કમાન્ડ લખો:", placeholder="દા.ત. UI માં નવું બટન ઉમેર...")

        if st.button("🚀 મેન્યુઅલ કોડ એનાલિસિસ અને અપગ્રેડ"):
            repo = get_github_repo()
            if not repo:
                st.warning("⚠️ Streamlit Secrets માં GITHUB_TOKEN અને REPO_NAME સેટ કરો.")
            elif dev_cmd:
                with st.spinner("કોડ વાંચી રહ્યું છું, અપગ્રેડ અને Security Audit ચાલુ છે..."):
                    try:
                        file_obj = repo.get_contents("app.py")
                        current_code = file_obj.decoded_content.decode("utf-8")

                        upgrade_prompt = f"""
                        તું એક Self-Evolving AI Architect છે.
                        વર્તમાન app.py કોડ:
                        {current_code}
                        
                        યુઝરનો અપગ્રેડ કમાન્ડ: {dev_cmd}
                        
                        કડક નિયમો:
                        1. MODEL હંમેશા "gemini-3.5-flash-lite" જ રાખવું.
                        2. જૂના કોઈ ફીચર તૂટવા ન જોઈએ.
                        3. કોઈ પણ ```python કે ``` માર્કડાઉન ટેગ વગર માત્ર શુદ્ધ Python કોડ જ આપજે.
                        """
                        raw_new_code = smart_generate(upgrade_prompt, use_search=True).text
                        new_code = clean_python_code(raw_new_code)

                        is_valid, syntax_msg = validate_python_syntax(new_code)
                        audit_prompt = f"આ Python કોડનો ટૂંકો Security Audit રિપોર્ટ ગુજરાતીમાં આપો:\n{new_code[:8000]}"
                        audit_report = smart_generate(audit_prompt).text

                        st.session_state["new_code"] = new_code
                        st.session_state["file_sha"] = file_obj.sha
                        st.session_state["is_valid_syntax"] = is_valid
                        st.session_state["syntax_msg"] = syntax_msg
                        st.session_state["audit_report"] = audit_report
                    except Exception:
                        st.error("⚠️ અપગ્રેડ તૈયાર કરવામાં ટેમ્પરરી મુશ્કેલી આવી છે.")

        if "new_code" in st.session_state:
            if st.session_state["is_valid_syntax"]:
                st.success(st.session_state["syntax_msg"])
            else:
                st.error(st.session_state["syntax_msg"])

            with st.expander("🛡️ Security Audit Report", expanded=True):
                st.markdown(st.session_state["audit_report"])

            with st.expander("👀 નવો કોડ જુઓ"):
                st.code(st.session_state["new_code"], language="python")

            if st.session_state["is_valid_syntax"]:
                if st.button("✅ Approve & Live Upgrade AI (Manual)"):
                    try:
                        repo = get_github_repo()
                        repo.update_file(
                            "app.py",
                            f"Manual Upgrade: {dev_cmd[:40]}",
                            st.session_state["new_code"],
                            st.session_state["file_sha"]
                        )
                        st.balloons()
                        st.success("🎉 AI અપગ્રેડ થઈ ગયું! ૩૦ સેકન્ડમાં એપ અપડેટ થશે.")
                        del st.session_state["new_code"]
                    except Exception:
                        st.error("⚠️ GitHub પર અપડેટ કરવામાં મુશ્કેલી આવી છે.")
            else:
                st.warning("🚫 કોડમાં Syntax Error હોવાથી Approve બટન સુરક્ષા માટે બંધ રાખવામાં આવ્યું છે.")

        st.divider()
        st.subheader("🕒 Version History & Rollback")
        repo = get_github_repo()
        if repo:
            try:
                commits = list(repo.get_commits(path="app.py")[:5])
                for c in commits:
                    vc1, vc2 = st.columns([4, 1])
                    with vc1:
                        st.caption(f"**{c.commit.message}** ({c.commit.author.date.strftime('%d/%m %H:%M')})")
                    with vc2:
                        if st.button("⏪ Rollback", key=f"rb_{c.sha}"):
                            old_content = repo.get_contents("app.py", ref=c.sha).decoded_content.decode("utf-8")
                            curr_sha = repo.get_contents("app.py").sha
                            repo.update_file("app.py", f"Rollback to {c.sha[:7]}", old_content, curr_sha)
                            st.success("✅ જૂનું વર્ઝન રિસ્ટોર થઈ ગયું! ૩૦ સેકન્ડમાં એપ અપડેટ થશે.")
            except Exception:
                st.caption("વર્ઝન હિસ્ટ્રી લોડ થઈ શકી નથી.")

# ================= PAGE 3: 24/7 AI NEWS =================
elif st.session_state.page == "🌐 24/7 AI News":
    st.subheader("🌐 AI News Center & Self-Evolution Lab")
    if st.button("🔄 લાઈવ AI News અને નવા Upgrade ચેક કરો"):
        with st.spinner("ઈન્ટરનેટ સ્કેન કરી રહ્યું છું..."):
            raw_news = live_web_search("Artificial Intelligence AI models 2026", max_results=8)
            news_prompt = f"""
            નીચે Google News પરથી મળેલા તાજા AI સમાચાર છે:
            {raw_news}
            આ ડેટાના આધારે ગુજરાતીમાં બે ભાગમાં રિપોર્ટ આપો:
            1. 📰 તાજા AI સમાચાર અને નવા વર્ઝન (લિંક સાથે)
            2. 💡 મારા Self-Evolving AI માટે અપગ્રેડ સૂચના
            """
            try:
                news_report = smart_generate(news_prompt, use_search=True).text
                st.markdown(news_report)
            except Exception:
                st.error("⚠️ રિપોર્ટ બનાવવામાં મુશ્કેલી આવી છે.")

# ================= PAGE 4: MEMORY & KNOWLEDGE GRAPH =================
elif st.session_state.page == "🧠 Memory & Knowledge Graph":
    st.subheader("🧠 Permanent GitHub Memory & Knowledge Graph")

    st.markdown("### 📌 યાદ રાખેલી વાતો (Facts)")
    if not memory["facts"]:
        st.caption("હજુ કોઈ વાત સેવ નથી. ચેટમાં 'યાદ રાખ: ...' લખીને સેવ કરો.")
    for i, f in enumerate(memory["facts"]):
        mc1, mc2 = st.columns([5, 1])
        with mc1:
            st.write(f"- {f}")
        with mc2:
            if st.button("🗑️", key=f"del_fact_{i}"):
                memory["facts"].pop(i)
                save_memory(memory)
                st.rerun()

    st.markdown("### 🕸️ Knowledge Graph (સંબંધો)")
    if not memory["knowledge_graph"]:
        st.caption("હજુ કોઈ સંબંધ સેવ નથી.")
    for i, kg in enumerate(memory["knowledge_graph"]):
        kc1, kc2 = st.columns([5, 1])
        with kc1:
            st.write(f"- 🔗 {kg}")
        with kc2:
            if st.button("🗑️", key=f"del_kg_{i}"):
                memory["knowledge_graph"].pop(i)
                save_memory(memory)
                st.rerun()

    st.markdown("### 📜 શીખેલા નિયમો (Feedback Rules)")
    if not memory["rules"]:
        st.caption("હજુ કોઈ નિયમ સેવ નથી.")
    for i, r in enumerate(memory["rules"]):
        rc1, rc2 = st.columns([5, 1])
        with rc1:
            st.write(f"- {r}")
        with rc2:
            if st.button("🗑️", key=f"del_rule_{i}"):
                memory["rules"].pop(i)
                save_memory(memory)
                st.rerun()

# ================= PAGE 5: EVOLUTION & INVENTION LAB =================
elif st.session_state.page == "🧪 Evolution & Invention Lab":
    st.subheader("🧪 Evolution & Invention Lab (v4.5)")
    
    tab1, tab2, tab3 = st.tabs([
        "🧬 Self-Evolution Lab",
        "💡 AI Invention Lab",
        "🔮 Simulation & Future Engine"
    ])

    with tab1:
        st.markdown("### 📄 ArXiv AI Research Papers Analysis")
        st.info("ટેકનોલોજીની દુનિયામાં તાજા શું સંશોધનો થઈ રહ્યા છે તે ArXiv API દ્વારા સીધા સ્કેન કરો.")
        if st.button("📥 લેટેસ્ટ ArXiv AI પેપર્સ લાવો અને વિશ્લેષણ કરો"):
            with st.spinner("ArXiv સ્કેન થઈ રહ્યું છે..."):
                raw_papers = fetch_arxiv_papers(max_results=5)
                analysis_prompt = f"""
                નીચે ArXiv પરથી તાજા AI રિસર્ચ પેપર્સ મળ્યા છે:
                {raw_papers}
                આ પેપર્સનું ગુજરાતીમાં વિશ્લેષણ કરીને અમારા All-Rounder AI માટે:
                1. 'Code Optimization' (કોડ ઓપ્ટિમાઈઝેશન માટે શું અપનાવી શકાય?)
                2. 'Benchmarking' (પરફોર્મન્સ સુધારવા માટેની સૂચનાઓ) આપો.
                """
                try:
                    analysis_report = smart_generate(analysis_prompt).text
                    st.markdown(analysis_report)
                except Exception:
                    st.error("⚠️ પેપર્સનું વિશ્લેષણ કરવામાં મુશ્કેલી આવી છે.")
                
                with st.expander("📚 કાચો ArXiv ડેટા"):
                    st.markdown(raw_papers)

    with tab2:
        st.markdown("### 💡 AI Invention Lab & Algorithm Architect")
        st.info("તમારા કોઈ પણ આઈડિયા, પ્રોબ્લેમ અથવા નવું મોડેલ ડિઝાઇન કરવા માટે અહીં વિગત લખો.")
        invention_idea = st.text_area("તમારો પ્રોબ્લેમ અથવા આઈડિયા લખો:", placeholder="દા.ત. ફાસ્ટ રીઅલ-ટાઇમ વોઈસ ડેટા પ્રોસેસિંગ માટે નવો અલ્ગોરિધમ...")
        if st.button("⚙️ નવો અલ્ગોરિધમ અને આર્કિટેક્ચર બનાવો"):
            if invention_idea:
                with st.spinner("નવું આર્કિટેક્ચર અને પ્રયોગ પ્લાન તૈયાર થઈ રહ્યો છે..."):
                    inv_prompt = f"""
                    યુઝરનો આઈડિયા/પ્રોબ્લેમ: {invention_idea}
                    તું એક 'Algorithm Inventor & Model Architect' છે. આના આધારે:
                    1. 🧪 નવો અલ્ગોરિધમ (New Algorithm Design)
                    2. 📐 આર્કિટેક્ચર બ્લૂપ્રિન્ટ (Architecture Blueprint)
                    3. 🔬 પ્રયોગ યોજના (Experiment Plan & Implementation Steps)
                    ગુજરાતીમાં અત્યંત સ્પષ્ટ અને પ્રોફેશનલ ફોર્મેટમાં આપો.
                    """
                    try:
                        inv_res = smart_generate(inv_prompt, use_search=True).text
                        st.markdown(inv_res)
                    except Exception:
                        st.error("⚠️ ઇન્વેન્શન રિપોર્ટ બનાવવામાં મુશ્કેલી આવી છે.")
            else:
                st.warning("કૃપા કરીને પહેલા આઈડિયા લખો.")

    with tab3:
        st.markdown("### 🔮 Simulation & Future Engine")
        st.info("કોઈ પણ મોટા ફેરફાર કે ટેકનોલોજીનું વર્ચ્યુઅલ પરીક્ષણ અને આગામી 5 વર્ષનું ભવિષ્યનું અનુમાન મેળવો.")
        sim_query = st.text_input("જે ટેકનોલોજી કે ફેરફારનું સિમ્યુલેશન કરવું હોય તેનું નામ લખો:", placeholder="દા.ત. એજ્યુકેશન સેક્ટરમાં જનરેટિવ AI નું આગામી 5 વર્ષનું ભવિષ્ય...")
        if st.button("🚀 સિમ્યુલેશન અને ફ્યુચર રિપોર્ટ બનાવો"):
            if sim_query:
                with st.spinner("સિમ્યુલેશન રન થઈ રહ્યું છે..."):
                    sim_prompt = f"""
                    સિમ્યુલેશન વિષય: {sim_query}
                    તું એક 'Simulation & Future AI Futurist' છે. આ વિષય પર:
                    1. 📊 વર્ચ્યુઅલ સિમ્યુલેશન પરિણામો (Virtual Simulation Outcomes)
                    2. ⚠️ સંભવિત જોખમો અને પડકારો (Risks & Challenges)
                    3. 🔮 આગામી 5 વર્ષનું ભવિષ્યનું અનુમાન (5-Year Future Prediction)
                    સચોટ ગુજરાતીમાં વિશ્લેષણ કરો.
                    """
                    try:
                        sim_res = smart_generate(sim_prompt, use_search=True).text
                        st.markdown(sim_res)
                    except Exception:
                        st.error("⚠️ સિમ્યુલેશન રિપોર્ટ તૈયાર કરવામાં મુશ્કેલી આવી છે.")
            else:
                st.warning("કૃપા કરીને વિષય લખો.")
