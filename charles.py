import base64
import re
from datetime import datetime, timedelta, timezone

import bcrypt
import requests
import streamlit as st
from supabase import create_client


# ============================================================
# CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="Charles IA",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="auto",
)

SUPABASE_URL = st.secrets.get("SUPABASE_URL", "")
SUPABASE_KEY = st.secrets.get("SUPABASE_SERVICE_ROLE_KEY", "")
GROQ_API_KEY = st.secrets.get("GROQ_API_KEY", "")
LOGO_BYTES = base64.b64decode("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")

TEXT_MODEL = "openai/gpt-oss-20b"
VISION_MODEL = "qwen/qwen3.6-27b"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"

MAX_LOGIN_ATTEMPTS = 5
LOCK_MINUTES = 15


# ============================================================
# STYLE
# ============================================================

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@400;500;600;700&display=swap');
    :root { color-scheme: dark; }
    html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }
    .stApp {
        background:
          radial-gradient(ellipse at 12% 8%, rgba(42,91,180,.20), transparent 34%),
          radial-gradient(ellipse at 88% 18%, rgba(0,211,190,.11), transparent 30%),
          linear-gradient(145deg, #070a12 0%, #090d18 48%, #080a11 100%);
        color: #edf3ff;
    }
    .stApp:before {
        content:""; position:fixed; inset:0; pointer-events:none; z-index:0;
        background-image: linear-gradient(rgba(120,160,255,.025) 1px, transparent 1px), linear-gradient(90deg, rgba(120,160,255,.025) 1px, transparent 1px);
        background-size: 48px 48px; mask-image: linear-gradient(to bottom, black, transparent 82%);
    }
    [data-testid="stHeader"] { background:rgba(7,10,18,.72); }
    [data-testid="stSidebar"] { background:rgba(10,14,25,.94); border-right:1px solid rgba(130,160,220,.13); }
    [data-testid="stSidebar"] > div:first-child { background:transparent; }
    .block-container { max-width:1080px; padding-top:2.2rem; padding-bottom:5rem; position:relative; z-index:1; }
    h1,h2,h3,p,label,span { color:#edf3ff; }
    .brand-title { font-family:'Space Grotesk',sans-serif; font-size:clamp(2.2rem,5vw,3.4rem); font-weight:700; letter-spacing:-2px; margin:0; background:linear-gradient(100deg,#fff 10%,#9dc4ff 48%,#65f2df 90%); -webkit-background-clip:text; background-clip:text; color:transparent; }
    .brand-subtitle { color:#9aaac5; margin-top:8px; font-size:1rem; }
    .hero-wrap { text-align:center; padding:5vh 0 2rem; animation:riseIn .8s ease both; }
    .hero-orb { width:76px;height:76px;border-radius:24px;margin:0 auto 18px;display:grid;place-items:center;font-size:38px; background:linear-gradient(145deg,rgba(54,126,255,.28),rgba(37,226,205,.12)); border:1px solid rgba(135,183,255,.34); box-shadow:0 0 45px rgba(42,123,255,.22), inset 0 0 25px rgba(91,221,255,.08); animation:floatOrb 5s ease-in-out infinite; }
    .hero-chip { display:inline-block; padding:6px 12px; border-radius:999px; color:#9deee4; background:rgba(39,207,190,.08); border:1px solid rgba(64,224,207,.22); font-size:.78rem; letter-spacing:.08em; text-transform:uppercase; margin-bottom:14px; }
    .auth-card { max-width:460px; margin:7vh auto 0; padding:2rem; background:rgba(16,23,39,.78); border:1px solid rgba(130,165,230,.2); border-radius:22px; box-shadow:0 24px 80px rgba(0,0,0,.28); backdrop-filter:blur(18px); }
    div[data-testid="stChatMessage"] { background:rgba(17,25,42,.82); border:1px solid rgba(125,157,213,.14); border-radius:18px; padding:.9rem 1.1rem; margin-bottom:.9rem; animation:riseIn .35s ease both; box-shadow:0 8px 28px rgba(0,0,0,.12); }
    div[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) { border-color:rgba(75,151,255,.25); }
    div[data-testid="stChatInput"] textarea { background:rgba(15,23,39,.95)!important; color:#fff!important; border:1px solid rgba(116,157,225,.25)!important; border-radius:16px!important; }
    .stTextInput input,.stPasswordInput input { background:rgba(15,23,39,.95)!important; color:#fff!important; border:1px solid rgba(116,157,225,.25)!important; border-radius:11px!important; }
    .stButton>button,.stFormSubmitButton>button { border-radius:12px; border:1px solid rgba(125,165,235,.24); background:linear-gradient(110deg,rgba(38,91,178,.30),rgba(16,155,153,.20)); color:#f5f8ff; min-height:2.65rem; transition:all .22s ease; }
    .stButton>button:hover,.stFormSubmitButton>button:hover { border-color:rgba(112,222,229,.7); color:white; transform:translateY(-2px); box-shadow:0 8px 24px rgba(28,139,190,.17); }
    [data-testid="stFileUploader"] { background:rgba(14,21,36,.7); border:1px dashed rgba(120,160,220,.3); border-radius:14px; padding:.5rem; }
    .muted { color:#8f9eb8; font-size:.85rem; }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { color:#dce7fa; }
    hr { border-color:rgba(130,160,220,.15); }
    @keyframes riseIn { from {opacity:0;transform:translateY(12px)} to {opacity:1;transform:translateY(0)} }
    @keyframes floatOrb { 0%,100% {transform:translateY(0) rotate(-2deg)} 50% {transform:translateY(-8px) rotate(2deg)} }
    @media (prefers-reduced-motion: reduce) { *,*:before,*:after {animation:none!important;transition:none!important;scroll-behavior:auto!important;} }

    /* Charles IA: refined brand, responsive composer and ChatGPT-like answers */
    .brand-mark { width:116px; height:116px; object-fit:cover; border-radius:28px; border:1px solid rgba(86,224,224,.25); box-shadow:0 0 48px rgba(35,168,231,.22),0 0 90px rgba(36,220,199,.10); animation:logoFloat 6s ease-in-out infinite; }
    .hero-wrap { padding:2.4rem 0 1.5rem; }
    .hero-chip { backdrop-filter:blur(12px); }
    .brand-title { text-shadow:0 0 34px rgba(72,183,255,.12); }
    div[data-testid="stChatMessage"] { background:transparent; border:0; box-shadow:none; padding:.65rem .25rem; margin:0 auto 1.2rem; max-width:850px; }
    div[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] { line-height:1.78; font-size:1.02rem; color:#e8eefb; }
    div[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] h1,
    div[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] h2,
    div[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] h3 { font-family:'Space Grotesk',sans-serif; margin-top:1.35em; margin-bottom:.55em; color:#f5f8ff; }
    div[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] p { line-height:1.8; margin-bottom:.9em; color:#e4ebf8; }
    div[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] ul,
    div[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] ol { padding-left:1.5rem; margin:.65rem 0 1rem; }
    div[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] li { margin:.35rem 0; line-height:1.7; }
    div[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] pre { background:#080e1b!important; border:1px solid rgba(111,158,220,.22); border-radius:14px; padding:1rem; }
    div[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] code { color:#8de8e1; }
    div[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] blockquote { border-left:3px solid #43c9d2; color:#b8c8df; }
    .stTextInput input { min-height:3.35rem!important; font-size:1rem!important; background:rgba(13,20,35,.96)!important; border:1px solid rgba(91,163,224,.32)!important; border-radius:18px!important; box-shadow:0 8px 32px rgba(0,0,0,.20); }
    .stTextInput input:focus { border-color:rgba(72,218,218,.8)!important; box-shadow:0 0 0 2px rgba(45,201,204,.12),0 0 28px rgba(37,164,218,.12)!important; }
    div[data-testid="stPopover"] > button { min-height:3.25rem; width:100%; border-radius:17px; font-size:1.35rem; background:rgba(17,30,49,.9); border:1px solid rgba(91,163,224,.32); }
    .stButton>button[kind="primary"] { background:linear-gradient(110deg,#2479d8,#12b9ae)!important; border:0!important; box-shadow:0 7px 24px rgba(19,157,195,.22); font-weight:700; }
    .stButton>button[kind="primary"]:hover { box-shadow:0 10px 30px rgba(19,197,193,.30); transform:translateY(-1px); }
    [data-testid="stPopoverBody"] { background:#101a2b; border:1px solid rgba(105,166,220,.25); border-radius:16px; max-width:min(92vw,360px)!important; }
    .composer-hint { color:#8fa5c3; text-align:center; font-size:.78rem; margin-top:.35rem; }
    .think-pill { display:inline-flex; align-items:center; gap:5px; font-size:.72rem; color:#8ef2e6; background:rgba(18,185,174,.14); border:1px solid rgba(107,232,215,.32); border-radius:999px; padding:2px 8px; margin-bottom:6px; }
    .attach-chip { display:inline-flex; align-items:center; gap:6px; font-size:.78rem; color:#dce9ff; background:rgba(24,39,66,.92); border:1px solid rgba(114,164,232,.28); border-radius:12px; padding:4px 10px; margin-bottom:6px; }
    @keyframes logoFloat { 0%,100% { transform:translateY(0); } 50% { transform:translateY(-5px); } }

    @media (max-width:700px) {
      html, body, [data-testid="stAppViewContainer"] { overflow-x:hidden!important; }
      .block-container { max-width:100%!important; padding:.6rem .7rem 10.5rem!important; }
      .hero-wrap { padding:.2rem 0 .7rem!important; }
      .hero-logo { width:56px!important;height:56px!important;border-radius:16px!important;margin-bottom:6px!important; }
      .brand-title { font-size:1.68rem!important; letter-spacing:-1px!important; }
      .brand-subtitle { font-size:.82rem!important; margin-top:3px!important; }
      .hero-chip { font-size:.64rem!important; padding:4px 9px!important; margin-bottom:6px!important; }
      .stMarkdown, [data-testid="stMarkdownContainer"] { overflow-wrap:anywhere; }
      div[data-testid="stChatMessage"] { padding:.42rem .1rem!important; margin-bottom:.6rem!important; }
      div[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] { font-size:.96rem!important; line-height:1.72!important; }
      div[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] pre { max-width:100%; overflow-x:auto; white-space:pre; font-size:.82rem; }
      div[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] table { display:block; max-width:100%; overflow-x:auto; }

      /* Keep composer controls aligned on one row without squeezing */
      .st-key-chat_composer .stHorizontalBlock { flex-wrap:nowrap!important; gap:.35rem!important; align-items:flex-end!important; }
      .st-key-chat_composer .stHorizontalBlock > [data-testid="column"] { min-width:0!important; padding:0!important; }
      .st-key-chat_composer [data-testid="stPopover"] > button { min-height:2.95rem!important; min-width:2.85rem!important; padding:0!important; font-size:1.25rem!important; }
      .st-key-chat_composer .stTextInput input { min-height:2.95rem!important; height:2.95rem!important; padding:0 .7rem!important; font-size:16px!important; border-radius:15px!important; }
      .st-key-chat_composer .stButton > button { min-height:2.95rem!important; height:2.95rem!important; padding:0 .65rem!important; font-size:.82rem!important; white-space:nowrap!important; }

      /* Fixed mobile composer with safe-area support */
      .st-key-chat_composer {
        position:fixed!important; z-index:999!important; left:0!important; right:0!important; bottom:0!important;
        width:100%!important; max-height:46dvh; overflow-y:auto;
        padding:.5rem .65rem calc(.65rem + env(safe-area-inset-bottom))!important;
        background:linear-gradient(180deg,rgba(7,12,23,.86),rgba(7,12,23,.99) 22%)!important;
        border-top:1px solid rgba(104,165,226,.22)!important;
        backdrop-filter:blur(20px)!important;
        box-shadow:0 -12px 36px rgba(0,0,0,.38)!important;
        border-radius:18px 18px 0 0!important;
      }
      .composer-hint { font-size:.68rem!important; margin-top:.25rem!important; }
      [data-testid="stSidebar"] { width:min(88vw,340px)!important; }
      [data-testid="stSidebarContent"] { padding-top:.65rem!important; padding-bottom:2rem!important; }
      [data-testid="stFileUploader"] { padding:.35rem!important; }
      [data-testid="stFileUploader"] section { padding:.65rem .5rem!important; }
      .stButton>button, .stFormSubmitButton>button { min-height:2.9rem; }
    }

    @media (max-width:460px) {
      .st-key-chat_composer .stButton > button { padding:0 .52rem!important; font-size:.76rem!important; }
      .hero-chip { letter-spacing:.04em!important; }
    }

    @media (min-width:701px) {
      .st-key-chat_composer { max-width:900px; margin-left:auto; margin-right:auto; }
    }
    @media (prefers-reduced-motion: reduce) {
      *, *::before, *::after { animation-duration:.01ms!important; animation-iteration-count:1!important; transition-duration:.01ms!important; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# SUPABASE
# ============================================================

@st.cache_resource
def get_supabase():
    if not SUPABASE_URL or not SUPABASE_KEY:
        return None
    return create_client(SUPABASE_URL, SUPABASE_KEY)


supabase = get_supabase()


def utc_now():
    return datetime.now(timezone.utc)


def parse_datetime(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed
    except (ValueError, TypeError, AttributeError):
        return None


# ============================================================
# SESSION STATE
# ============================================================

def initialize_state():
    defaults = {
        "authenticated": False,
        "account_id": None,
        "username": None,
        "auth_mode": "chat",
        "pending_prompt": None,
        "active_conversation_id": None,
        "history_search": "",
        "guest_history": [],
        "image_upload_version": 0,
        "think_harder": False,
        "clear_composer": False,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


initialize_state()


# ============================================================
# AUTHENTICATION
# ============================================================

def normalize_username(username):
    return username.strip().lower()


def validate_credentials(username, password):
    username = username.strip()

    if not re.fullmatch(r"[A-Za-z0-9_]{3,20}", username):
        return False, "Le nom d'utilisateur doit contenir 3 à 20 caractères : lettres, chiffres ou _."

    if len(password) != 4:
        return False, "Le mot de passe doit contenir exactement 4 caractères."

    return True, ""


def get_login_attempt(username_key):
    result = (
        supabase.table("login_attempts")
        .select("*")
        .eq("username_key", username_key)
        .limit(1)
        .execute()
    )
    return result.data[0] if result.data else None


def register_account(username, password):
    valid, message = validate_credentials(username, password)
    if not valid:
        return False, message

    password_hash = bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt(rounds=12),
    ).decode("utf-8")

    try:
        result = (
            supabase.table("accounts")
            .insert(
                {
                    "username": username.strip().lower(),
                    "password_hash": password_hash,
                }
            )
            .select("id, username")
            .execute()
        )
        account = result.data[0]

        st.session_state.authenticated = True
        st.session_state.account_id = account["id"]
        st.session_state.username = account["username"]
        st.session_state.active_conversation_id = None
        st.session_state.auth_mode = "chat"
        return True, "Compte créé. Bienvenue sur Charles IA !"
    except Exception:
        return False, "Ce nom d'utilisateur est peut-être déjà utilisé. Essaie-en un autre."


def login_account(username, password):
    valid, message = validate_credentials(username, password)
    if not valid:
        return False, message

    username_key = normalize_username(username)

    try:
        attempt = get_login_attempt(username_key)
        if attempt:
            locked_until = parse_datetime(attempt.get("locked_until"))
            if locked_until and locked_until > utc_now():
                remaining = max(1, int((locked_until - utc_now()).total_seconds() / 60))
                return False, f"Trop de tentatives. Réessaie dans environ {remaining} minute(s)."
            if locked_until and locked_until <= utc_now():
                supabase.table("login_attempts").delete().eq(
                    "username_key", username_key
                ).execute()
                attempt = None

        result = (
            supabase.table("accounts")
            .select("id, username, password_hash")
            .eq("username", username_key)
            .limit(1)
            .execute()
        )
        account = result.data[0] if result.data else None

        password_ok = False
        if account:
            try:
                password_ok = bcrypt.checkpw(
                    password.encode("utf-8"),
                    account["password_hash"].encode("utf-8"),
                )
            except (ValueError, TypeError, KeyError):
                password_ok = False

        if not account or not password_ok:
            failed = int(attempt.get("failed_attempts", 0)) + 1 if attempt else 1
            lock_until = None
            if failed >= MAX_LOGIN_ATTEMPTS:
                lock_until = (utc_now() + timedelta(minutes=LOCK_MINUTES)).isoformat()

            supabase.table("login_attempts").upsert(
                {
                    "username_key": username_key,
                    "failed_attempts": failed,
                    "locked_until": lock_until,
                    "updated_at": utc_now().isoformat(),
                },
                on_conflict="username_key",
            ).execute()

            if failed >= MAX_LOGIN_ATTEMPTS:
                return False, f"Trop de tentatives. Compte temporairement bloqué pendant {LOCK_MINUTES} minutes."
            return False, "Nom d'utilisateur ou mot de passe incorrect."

        supabase.table("login_attempts").delete().eq(
            "username_key", username_key
        ).execute()

        st.session_state.authenticated = True
        st.session_state.account_id = account["id"]
        st.session_state.username = account["username"]
        st.session_state.active_conversation_id = None
        return True, "Connexion réussie."

    except Exception as error:
        return False, f"Erreur pendant la connexion à la base de données : {error}"


def logout():
    st.session_state.authenticated = False
    st.session_state.account_id = None
    st.session_state.username = None
    st.session_state.active_conversation_id = None
    st.session_state.history_search = ""


# ============================================================
# CONVERSATIONS AND MESSAGES
# ============================================================

def list_conversations():
    result = (
        supabase.table("conversations")
        .select("id, title, created_at, updated_at")
        .eq("account_id", st.session_state.account_id)
        .order("updated_at", desc=True)
        .execute()
    )
    return result.data or []


def conversation_belongs_to_user(conversation_id):
    if not conversation_id:
        return False
    result = (
        supabase.table("conversations")
        .select("id")
        .eq("id", conversation_id)
        .eq("account_id", st.session_state.account_id)
        .limit(1)
        .execute()
    )
    return bool(result.data)


def create_conversation(first_message):
    title = " ".join(first_message.strip().split())[:55] or "Nouvelle discussion"
    result = (
        supabase.table("conversations")
        .insert(
            {
                "account_id": st.session_state.account_id,
                "title": title,
                "updated_at": utc_now().isoformat(),
            }
        )
        .execute()
    )
    conversation = result.data[0]
    st.session_state.active_conversation_id = conversation["id"]
    return conversation["id"]


def save_message(conversation_id, role, content):
    if not conversation_belongs_to_user(conversation_id):
        raise PermissionError("Conversation non autorisée.")

    supabase.table("messages").insert(
        {
            "conversation_id": conversation_id,
            "role": role,
            "content": content,
        }
    ).execute()

    supabase.table("conversations").update(
        {"updated_at": utc_now().isoformat()}
    ).eq(
        "id", conversation_id
    ).eq(
        "account_id", st.session_state.account_id
    ).execute()


def load_messages(conversation_id):
    if not conversation_belongs_to_user(conversation_id):
        return []

    result = (
        supabase.table("messages")
        .select("id, role, content, created_at")
        .eq("conversation_id", conversation_id)
        .order("created_at")
        .execute()
    )
    return result.data or []


def rename_conversation(conversation_id, new_title):
    title = " ".join(new_title.strip().split())[:70]
    if not title or not conversation_belongs_to_user(conversation_id):
        return False

    supabase.table("conversations").update(
        {"title": title, "updated_at": utc_now().isoformat()}
    ).eq(
        "id", conversation_id
    ).eq(
        "account_id", st.session_state.account_id
    ).execute()
    return True


def delete_conversation(conversation_id):
    if not conversation_belongs_to_user(conversation_id):
        return False

    supabase.table("conversations").delete().eq(
        "id", conversation_id
    ).eq(
        "account_id", st.session_state.account_id
    ).execute()

    if st.session_state.active_conversation_id == conversation_id:
        st.session_state.active_conversation_id = None
    return True


# ============================================================
# GROQ API - SERVER SIDE ONLY
# ============================================================

SYSTEM_PROMPT = """
Tu es Charles IA, un assistant intelligent, précis et utile.
Réponds dans la langue utilisée par l'utilisateur.
Si l'utilisateur écrit en français, réponds en français.
Si l'utilisateur écrit en anglais, réponds en anglais.
Explique clairement, structure les réponses et signale les incertitudes.
Ne prétends jamais avoir effectué une action que tu n'as pas réalisée.
"""


def ask_groq(history, user_text, image_bytes=None, image_mime="image/jpeg", think_harder=False):
    if not GROQ_API_KEY:
        raise RuntimeError("La clé GROQ_API_KEY n'est pas configurée dans les secrets Streamlit.")

    system_prompt = SYSTEM_PROMPT
    if think_harder:
        system_prompt += "\nMode réflexion approfondie activé : analyse soigneusement la demande, vérifie les étapes et hypothèses, puis donne une réponse structurée et complète sans exposer de raisonnement interne privé."
    messages = [{"role": "system", "content": system_prompt}]

    for item in history[-12:]:
        if item["role"] in ("user", "assistant"):
            messages.append(
                {"role": item["role"], "content": item["content"]}
            )

    if image_bytes:
        encoded = base64.b64encode(image_bytes).decode("utf-8")
        data_url = f"data:{image_mime};base64,{encoded}"
        content = []
        if user_text.strip():
            content.append({"type": "text", "text": user_text.strip()})
        else:
            content.append({"type": "text", "text": "Décris et analyse cette image."})
        content.append(
            {
                "type": "image_url",
                "image_url": {"url": data_url},
            }
        )
        messages.append({"role": "user", "content": content})
        model = VISION_MODEL
    else:
        messages.append({"role": "user", "content": user_text})
        model = TEXT_MODEL

    response = requests.post(
        GROQ_URL,
        headers={
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "messages": messages,
            "temperature": 0.7,
            "max_tokens": 2048,
        },
        timeout=90,
    )

    if not response.ok:
        try:
            detail = response.json().get("error", {}).get("message", response.text)
        except Exception:
            detail = response.text
        raise RuntimeError(f"Erreur Groq ({response.status_code}) : {detail}")

    data = response.json()
    return data["choices"][0]["message"]["content"]


# ============================================================
# AUTH SCREEN
# ============================================================

def render_public_chat():
    render_chat()


def render_auth():
    st.markdown("<div style='height:3vh'></div>", unsafe_allow_html=True)
    left, center, right = st.columns([0.2, 1.6, 0.2])

    with center:
        st.markdown(
            """
            <div style="text-align:center; margin-bottom:20px;">
                <div style="font-size:44px;">🤖</div>
                <div class="brand-title">Charles IA</div>
                <div class="brand-subtitle">Votre assistant intelligent</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if st.session_state.auth_mode == "choice":
            st.subheader("Avant d'envoyer ta question")
            st.caption("Connecte-toi pour envoyer ta question et retrouver tes conversations, ou crée un compte gratuitement.")
            if st.session_state.pending_prompt:
                st.info(f"Ta question : {st.session_state.pending_prompt}")
            if st.button("Se connecter", use_container_width=True):
                st.session_state.auth_mode = "login"
                st.rerun()
            if st.button("Créer un compte", use_container_width=True):
                st.session_state.auth_mode = "register"
                st.rerun()
            if st.button("Retour au chat", use_container_width=True):
                st.session_state.auth_mode = "chat"
                st.session_state.pending_prompt = None
                st.rerun()

        elif st.session_state.auth_mode == "login":
            st.subheader("Connexion")
            st.caption("Connecte-toi pour retrouver tes conversations.")
            with st.form("login_form"):
                username = st.text_input("Nom d'utilisateur", max_chars=20)
                password = st.text_input(
                    "Mot de passe (4 caractères)",
                    type="password",
                    max_chars=4,
                )
                submitted = st.form_submit_button("Se connecter", use_container_width=True)

            if submitted:
                if not supabase:
                    st.error("Supabase n'est pas configuré. Vérifie les secrets Streamlit.")
                else:
                    ok, message = login_account(username, password)
                    if ok:
                        st.session_state.auth_mode = "chat"
                        st.rerun()
                    else:
                        st.error(message)

            st.markdown("---")
            st.write("Tu n'as pas encore de compte ?")
            if st.button("Créer un compte", use_container_width=True):
                st.session_state.auth_mode = "register"
                st.rerun()
            if st.button("Retour au chat", use_container_width=True):
                st.session_state.auth_mode = "chat"
                st.rerun()

        elif st.session_state.auth_mode == "register":
            st.subheader("Créer un compte")
            st.caption("Choisis un nom d'utilisateur unique.")
            with st.form("register_form"):
                username = st.text_input("Nom d'utilisateur", max_chars=20)
                password = st.text_input(
                    "Mot de passe (exactement 4 caractères)",
                    type="password",
                    max_chars=4,
                )
                password_confirm = st.text_input(
                    "Confirmer le mot de passe",
                    type="password",
                    max_chars=4,
                )
                submitted = st.form_submit_button("Créer mon compte", use_container_width=True)

            if submitted:
                if not supabase:
                    st.error("Supabase n'est pas configuré. Vérifie les secrets Streamlit.")
                elif password != password_confirm:
                    st.error("Les deux mots de passe ne correspondent pas.")
                else:
                    ok, message = register_account(username, password)
                    if ok:
                        st.session_state.auth_mode = "chat"
                        st.rerun()
                    else:
                        st.error(message)

            st.markdown("---")
            st.write("Tu as déjà un compte ?")
            if st.button("Retour à la connexion", use_container_width=True):
                st.session_state.auth_mode = "login"
                st.rerun()
            if st.button("Retour au chat", use_container_width=True):
                st.session_state.auth_mode = "chat"
                st.rerun()

        st.markdown(
            "<p class='muted' style='text-align:center;margin-top:20px;'>Charles IA • Learn, create and explore</p>",
            unsafe_allow_html=True,
        )


# ============================================================
# CHAT APPLICATION
# ============================================================

def render_sidebar():
    with st.sidebar:
        st.image(LOGO_BYTES, width=104)
        st.markdown(
            "<div style='font-family:Space Grotesk,sans-serif;font-size:1.18rem;font-weight:700;background:linear-gradient(90deg,#fff,#83c5ff,#6be8d7);-webkit-background-clip:text;background-clip:text;color:transparent;margin-top:-4px'>Charles IA</div><div class='muted'>Votre assistant intelligent</div>",
            unsafe_allow_html=True,
        )

        if st.session_state.authenticated:
            st.markdown(f"**{st.session_state.username}**")
            st.caption("Compte personnel · Historique synchronisé")
            if st.button("＋ Nouvelle discussion", use_container_width=True):
                st.session_state.active_conversation_id = None
                st.rerun()

            st.divider()
            st.text_input("Rechercher une discussion", key="history_search")
            try:
                conversations = list_conversations()
            except Exception as error:
                st.error(f"Impossible de charger l'historique : {error}")
                conversations = []

            query = st.session_state.history_search.strip().lower()
            filtered = [item for item in conversations if query in item.get("title", "").lower()] if query else conversations
            st.caption("HISTORIQUE")
            if not filtered:
                st.caption("Aucune discussion enregistrée.")
            else:
                for conversation in filtered:
                    is_active = conversation["id"] == st.session_state.active_conversation_id
                    label = ("● " if is_active else "") + conversation["title"]
                    if st.button(label, key=f"conversation_{conversation['id']}", use_container_width=True):
                        st.session_state.active_conversation_id = conversation["id"]
                        st.rerun()

            active_id = st.session_state.active_conversation_id
            if active_id and conversation_belongs_to_user(active_id):
                current = next((c for c in conversations if c["id"] == active_id), None)
                if current:
                    with st.expander("Gérer cette discussion"):
                        with st.form("rename_form"):
                            new_title = st.text_input("Nouveau titre", value=current["title"], max_chars=70)
                            rename_clicked = st.form_submit_button("Renommer")
                        if rename_clicked and rename_conversation(active_id, new_title):
                            st.success("Discussion renommée.")
                            st.rerun()
                        if st.button("Supprimer cette discussion", key="delete_active_conversation", use_container_width=True):
                            delete_conversation(active_id)
                            st.rerun()
            st.divider()
            if st.button("Se déconnecter", use_container_width=True):
                logout()
                st.rerun()
        else:
            st.markdown("<div class='muted'>Mode invité · Tes questions sont libres d'accès.</div>", unsafe_allow_html=True)
            if st.button("＋ Nouvelle discussion", use_container_width=True):
                st.session_state.guest_history = []
                st.rerun()
            st.divider()
            st.markdown("**Retrouver tes conversations**")
            st.caption("Connecte-toi volontairement pour sauvegarder ton historique sur tous tes appareils.")
            if st.button("Se connecter", use_container_width=True):
                st.session_state.auth_mode = "login"
                st.rerun()
            if st.button("Créer un compte", use_container_width=True):
                st.session_state.auth_mode = "register"
                st.rerun()


def render_chat():
    render_sidebar()
    if st.session_state.get("clear_composer"):
        st.session_state["composer_prompt"] = ""
        st.session_state["clear_composer"] = False

    logo_uri = "data:image/webp;base64," + base64.b64encode(LOGO_BYTES).decode("ascii")
    st.markdown(
        f"""
        <div class="hero-wrap" style="text-align:center">
          <img class="hero-logo" src="{logo_uri}" alt="Logo Charles IA" style="width:82px;height:82px;object-fit:cover;border-radius:22px;border:1px solid rgba(86,224,224,.25);box-shadow:0 0 38px rgba(35,168,231,.2);margin-bottom:10px" />
          <div><span class="hero-chip">✦ Votre espace d'intelligence</span></div>
          <div class="brand-title">Charles IA</div>
          <div class="brand-subtitle">Une idée, une question, un projet. Commençons.</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if st.session_state.authenticated:
        if st.session_state.guest_history and not st.session_state.active_conversation_id:
            first_user_message = next(
                (m["content"] for m in st.session_state.guest_history if m["role"] == "user"),
                "Nouvelle discussion",
            )
            migrated_id = create_conversation(first_user_message)
            for guest_message in st.session_state.guest_history:
                save_message(migrated_id, guest_message["role"], guest_message["content"])
            st.session_state.guest_history = []

        active_id = st.session_state.active_conversation_id
        messages = []
        if active_id:
            if conversation_belongs_to_user(active_id):
                try:
                    messages = load_messages(active_id)
                except Exception as error:
                    st.error(f"Erreur de chargement des messages : {error}")
            else:
                st.session_state.active_conversation_id = None
                active_id = None
    else:
        messages = st.session_state.guest_history
        active_id = None

    for message in messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"], unsafe_allow_html=False)

    upload_key = f"composer_upload_{st.session_state.image_upload_version}"
    camera_key = f"composer_camera_{st.session_state.image_upload_version}"
    with st.container(key="chat_composer"):
        camera_photo = None
        selected_file = None

        left, middle, right = st.columns([0.14, 0.66, 0.20], vertical_alignment="bottom")
        with left:
            with st.popover("＋", use_container_width=True):
                st.markdown("**Ajouter au message**")
                source_choice = st.radio(
                    "Choisir une source",
                    ["Caméra", "Photos", "Fichier"],
                    horizontal=True,
                    label_visibility="collapsed",
                    key=f"attachment_source_{st.session_state.image_upload_version}",
                )
                if source_choice == "Caméra":
                    camera_photo = st.camera_input("Prendre une photo", key=camera_key)
                elif source_choice == "Photos":
                    selected_file = st.file_uploader(
                        "Choisir une photo",
                        type=["png", "jpg", "jpeg", "webp"],
                        key=upload_key,
                    )
                else:
                    selected_file = st.file_uploader(
                        "Choisir un fichier (TXT, MD ou CSV)",
                        type=["txt", "md", "csv"],
                        key=upload_key,
                    )
                st.session_state.think_harder = st.checkbox(
                    "✦ Think harder · Réflexion approfondie",
                    value=st.session_state.get("think_harder", False),
                    help="Demande à Charles IA une analyse plus approfondie et une réponse plus structurée.",
                )
        with middle:
            prompt = st.text_input(
                "Message",
                placeholder="Pose ta question à Charles IA…",
                label_visibility="collapsed",
                key="composer_prompt",
            )
        with right:
            send_clicked = st.button("Envoyer ➤", type="primary", use_container_width=True)

        attached = camera_photo or selected_file
        badges = []
        if st.session_state.get("think_harder"):
            badges.append("<span class='think-pill'>✦ Think harder actif</span>")
        if attached:
            mime = getattr(attached, "type", "") or ""
            if mime.startswith("image/"):
                st.image(attached, caption="Image prête à être envoyée", width=120)
            else:
                badges.append(f"<span class='attach-chip'>📎 {attached.name}</span>")
        if badges:
            st.markdown(" ".join(badges), unsafe_allow_html=True)

        st.markdown(
            "<div class='composer-hint'>＋ Photo, caméra ou fichier · Think harder pour approfondir</div>",
            unsafe_allow_html=True,
        )

    if send_clicked:
        user_text = (prompt or "").strip()
        image_source = camera_photo or selected_file
        image_bytes = None
        image_mime = "image/jpeg"
        file_context = ""
        if image_source:
            mime = getattr(image_source, "type", "") or "application/octet-stream"
            if mime.startswith("image/"):
                image_bytes = image_source.getvalue()
                image_mime = mime
            else:
                try:
                    file_context = image_source.getvalue().decode("utf-8")
                except UnicodeDecodeError:
                    st.error("Ce fichier texte n'est pas encodé en UTF-8. Essaie un fichier TXT, MD ou CSV standard.")
                    return
                file_context = file_context[:18000]
                user_text = (user_text + "\n\nContenu du fichier " + image_source.name + ":\n" + file_context).strip()

        if not user_text and not image_bytes:
            st.warning("Écris une question ou ajoute une image/un fichier.")
            return

        stored_user_text = user_text or "Analyse cette image."
        if image_bytes:
            stored_user_text += "\n\n[Image jointe]"

        try:
            if st.session_state.authenticated:
                if not active_id:
                    active_id = create_conversation(stored_user_text)
                save_message(active_id, "user", stored_user_text)
                history_for_model = load_messages(active_id)[:-1]
            else:
                history_for_model = list(st.session_state.guest_history)
                st.session_state.guest_history.append({"role": "user", "content": stored_user_text})

            with st.chat_message("user"):
                st.markdown(user_text or "Analyse cette image.")
                if image_bytes:
                    st.image(image_bytes, width=220)
                elif image_source:
                    st.caption(f"Fichier joint : {image_source.name}")

            with st.chat_message("assistant"):
                with st.spinner("Charles IA prépare sa réponse…"):
                    answer = ask_groq(
                        history_for_model,
                        user_text or "Analyse cette image.",
                        image_bytes=image_bytes,
                        image_mime=image_mime,
                        think_harder=st.session_state.get("think_harder", False),
                    )
                    st.markdown(answer, unsafe_allow_html=False)

            if st.session_state.authenticated:
                save_message(active_id, "assistant", answer)
            else:
                st.session_state.guest_history.append({"role": "assistant", "content": answer})

            st.session_state.image_upload_version += 1
            st.session_state.clear_composer = True
            st.rerun()

        except Exception as error:
            st.error(f"Une erreur est survenue : {error}")


# ============================================================
# MAIN
# ============================================================

if st.session_state.authenticated and not supabase:
    st.error("La connexion au compte nécessite Supabase. Vérifie les secrets Streamlit.")
elif st.session_state.auth_mode in ("login", "register", "choice"):
    render_auth()
else:
    try:
        render_chat()
    except Exception as error:
        st.error(f"Erreur de l'application : {error}")
