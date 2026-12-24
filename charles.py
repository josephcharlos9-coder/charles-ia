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
    initial_sidebar_state="expanded",
)

SUPABASE_URL = st.secrets.get("SUPABASE_URL", "")
SUPABASE_KEY = st.secrets.get("SUPABASE_SERVICE_ROLE_KEY", "")
GROQ_API_KEY = st.secrets.get("GROQ_API_KEY", "")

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
    :root {
        color-scheme: dark;
    }
    .stApp {
        background: #08090b;
        color: #f4f4f5;
    }
    [data-testid="stHeader"] {
        background: rgba(8, 9, 11, 0.95);
    }
    [data-testid="stSidebar"] {
        background: #101114;
        border-right: 1px solid #24262b;
    }
    [data-testid="stSidebar"] > div:first-child {
        background: #101114;
    }
    .block-container {
        max-width: 980px;
        padding-top: 2rem;
        padding-bottom: 5rem;
    }
    h1, h2, h3, p, label, span {
        color: #f4f4f5;
    }
    .brand-title {
        font-size: 2rem;
        font-weight: 750;
        letter-spacing: -1px;
        margin-bottom: 0;
    }
    .brand-subtitle {
        color: #92949c;
        margin-top: 4px;
        font-size: 0.92rem;
    }
    .auth-card {
        max-width: 460px;
        margin: 7vh auto 0 auto;
        padding: 2rem;
        background: #111216;
        border: 1px solid #292b31;
        border-radius: 18px;
    }
    div[data-testid="stChatMessage"] {
        background: #111216;
        border: 1px solid #22242a;
        border-radius: 16px;
        padding: 0.8rem 1rem;
        margin-bottom: 0.8rem;
    }
    div[data-testid="stChatInput"] textarea {
        background: #15161a !important;
        color: #ffffff !important;
    }
    .stTextInput input, .stPasswordInput input {
        background: #17181d !important;
        color: #ffffff !important;
        border: 1px solid #30323a !important;
        border-radius: 10px !important;
    }
    .stButton > button, .stFormSubmitButton > button {
        border-radius: 10px;
        border: 1px solid #34363e;
        background: #1a1b20;
        color: #f4f4f5;
        min-height: 2.5rem;
    }
    .stButton > button:hover, .stFormSubmitButton > button:hover {
        border-color: #777b87;
        color: #ffffff;
        background: #25262c;
    }
    [data-testid="stFileUploader"] {
        background: #111216;
        border: 1px dashed #34363e;
        border-radius: 12px;
        padding: 0.5rem;
    }
    .muted {
        color: #92949c;
        font-size: 0.85rem;
    }
    hr {
        border-color: #292b31;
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

        # Connexion automatique dès la création du compte.
        st.session_state.authenticated = True
        st.session_state.account_id = account["id"]
        st.session_state.username = account["username"]
        st.session_state.active_conversation_id = None
        st.session_state.auth_mode = "chat"
        return True, "Compte créé. Bienvenue sur Charles IA !"
    except Exception:
        # Ne pas révéler les détails internes de la base à l'utilisateur.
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
                # Réinitialiser le compteur après expiration du blocage.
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


def ask_groq(history, user_text, image_bytes=None, image_mime="image/jpeg"):
    if not GROQ_API_KEY:
        raise RuntimeError("La clé GROQ_API_KEY n'est pas configurée dans les secrets Streamlit.")

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    # Contexte récent pour limiter la taille des requêtes.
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
    """Affiche le chat dès l'ouverture, sans imposer une connexion."""
    st.markdown(
        """
        <div style="text-align:center; padding:9vh 0 24px 0;">
            <div style="font-size:52px;">🤖</div>
            <div class="brand-title">Charles IA</div>
            <div class="brand-subtitle">Votre assistant intelligent</div>
            <p style="color:#a1a1aa; margin-top:18px;">Pose ta question. Connecte-toi lorsque tu veux l'envoyer et retrouver tes conversations.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    left, center, right = st.columns([1, 1.5, 1])
    with center:
        if st.button("Se connecter", use_container_width=True):
            st.session_state.auth_mode = "login"
            st.rerun()
        if st.button("Créer un compte", use_container_width=True):
            st.session_state.auth_mode = "register"
            st.rerun()

    prompt = st.chat_input("Écris ta question à Charles IA...")
    if prompt and prompt.strip():
        st.session_state.pending_prompt = prompt.strip()
        st.session_state.auth_mode = "choice"
        st.rerun()

    st.markdown(
        "<p class='muted' style='text-align:center;margin-top:22px;'>Charles IA • Learn, create and explore</p>",
        unsafe_allow_html=True,
    )


def render_auth():
    st.markdown("<div style='height:4vh'></div>", unsafe_allow_html=True)
    left, center, right = st.columns([1, 1.15, 1])

    with center:
        st.markdown(
            """
            <div style="text-align:center; margin-bottom:25px;">
                <div style="font-size:48px;">🤖</div>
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
            "<p class='muted' style='text-align:center;margin-top:22px;'>Charles IA • Learn, create and explore</p>",
            unsafe_allow_html=True,
        )


# ============================================================
# CHAT APPLICATION
# ============================================================

def render_sidebar():
    with st.sidebar:
        st.markdown(
            """
            <div style="padding:8px 0 18px 0;">
                <div style="font-size:25px;font-weight:750;">🤖 Charles IA</div>
                <div class="muted">Votre assistant personnel</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown(f"**{st.session_state.username}**")
        st.caption("Compte personnel")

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
        if query:
            conversations = [
                item for item in conversations
                if query in item.get("title", "").lower()
            ]

        st.caption("HISTORIQUE")
        if not conversations:
            st.caption("Aucune discussion enregistrée.")
        else:
            for conversation in conversations:
                is_active = (
                    conversation["id"] == st.session_state.active_conversation_id
                )
                label = ("● " if is_active else "") + conversation["title"]
                if st.button(
                    label,
                    key=f"conversation_{conversation['id']}",
                    use_container_width=True,
                ):
                    st.session_state.active_conversation_id = conversation["id"]
                    st.rerun()

        st.divider()

        active_id = st.session_state.active_conversation_id
        if active_id and conversation_belongs_to_user(active_id):
            with st.expander("Gérer cette discussion"):
                current = next(
                    (c for c in list_conversations() if c["id"] == active_id),
                    None,
                )
                if current:
                    with st.form("rename_form"):
                        new_title = st.text_input(
                            "Nouveau titre",
                            value=current["title"],
                            max_chars=70,
                        )
                        rename_clicked = st.form_submit_button("Renommer")
                    if rename_clicked:
                        if rename_conversation(active_id, new_title):
                            st.success("Discussion renommée.")
                            st.rerun()

                    if st.button(
                        "Supprimer cette discussion",
                        key="delete_active_conversation",
                        use_container_width=True,
                    ):
                        delete_conversation(active_id)
                        st.rerun()

        st.divider()
        if st.button("Se déconnecter", use_container_width=True):
            logout()
            st.rerun()


def render_chat():
    render_sidebar()

    st.markdown(
        """
        <div style="text-align:center; padding:12px 0 24px 0;">
            <div class="brand-title">Charles IA</div>
            <div class="brand-subtitle">Comment puis-je t'aider aujourd'hui ?</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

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

    for message in messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    # L'image est traitée côté serveur. Elle n'est pas conservée dans l'historique
    # pour le moment : seule la mention [Image jointe] est enregistrée.
    uploaded_image = st.file_uploader(
        "Joindre une image (facultatif)",
        type=["png", "jpg", "jpeg", "webp"],
        key="chat_image_upload",
        label_visibility="collapsed",
    )

    if uploaded_image:
        st.image(uploaded_image, caption="Image prête à être envoyée", width=220)

    # Après connexion ou inscription, reprendre automatiquement la question
    # que le visiteur avait envoyée avant de s'authentifier.
    pending_prompt = st.session_state.pending_prompt
    prompt = pending_prompt if pending_prompt else st.chat_input("Écris ton message à Charles IA...")

    if prompt:
        if not prompt.strip() and not uploaded_image:
            st.warning("Écris un message ou joins une image.")
            return

        user_text = prompt.strip()
        stored_user_text = user_text or "Analyse cette image."
        if uploaded_image:
            stored_user_text += "\n\n[Image jointe]"

        try:
            if not active_id:
                active_id = create_conversation(stored_user_text)

            # Sauvegarde du message utilisateur avant l'appel au modèle.
            save_message(active_id, "user", stored_user_text)

            with st.chat_message("user"):
                st.markdown(stored_user_text)
                if uploaded_image:
                    st.image(uploaded_image, width=220)

            with st.chat_message("assistant"):
                with st.spinner("Charles IA réfléchit..."):
                    # Ne pas renvoyer le marqueur [Image jointe] comme texte
                    # lorsque le contenu réel de l'image est fourni.
                    api_text = user_text or "Analyse cette image."
                    image_bytes = uploaded_image.getvalue() if uploaded_image else None
                    image_mime = uploaded_image.type if uploaded_image else "image/jpeg"

                    # L'historique contient déjà le message utilisateur courant.
                    history_for_model = load_messages(active_id)[:-1]
                    answer = ask_groq(
                        history_for_model,
                        api_text,
                        image_bytes=image_bytes,
                        image_mime=image_mime,
                    )
                    st.markdown(answer)

            save_message(active_id, "assistant", answer)
            if pending_prompt:
                st.session_state.pending_prompt = None
            st.rerun()

        except Exception as error:
            st.error(f"Une erreur est survenue : {error}")


# ============================================================
# MAIN
# ============================================================

if not supabase:
    st.error(
        "Configuration Supabase manquante. Ajoute SUPABASE_URL et "
        "SUPABASE_SERVICE_ROLE_KEY dans les secrets de ton application Streamlit."
    )
elif not st.session_state.authenticated:
    if st.session_state.auth_mode == "chat" and not st.session_state.pending_prompt:
        render_public_chat()
    else:
        render_auth()
else:
    try:
        render_chat()
    except Exception as error:
        st.error(f"Erreur de l'application : {error}")
