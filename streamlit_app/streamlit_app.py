"""
AI Interview Coach — Streamlit Edition
Modular rebuild of the original FastAPI + React app, for deployment on
Streamlit Community Cloud (Render backend was suspended).

Flow: pick role -> hear question (gTTS) -> record/upload answer ->
Faster-Whisper transcribes -> Groq GPT-OSS scores -> PDF report at the end.
"""

import html
import io
import os
import random
import tempfile
from datetime import datetime

import streamlit as st
from dotenv import load_dotenv
from faster_whisper import WhisperModel
from groq import Groq
from gtts import gTTS
from report import SKIPPED_ANSWER, generate_report, split_session_responses
from scoring import score_answer
from streamlit.errors import StreamlitSecretNotFoundError

load_dotenv()

# ──────────────────────────────────────────────────────────────────────────
# Config
# ──────────────────────────────────────────────────────────────────────────

st.set_page_config(page_title="AI Interview Coach", page_icon="🎙️", layout="centered")


def get_secret(name: str):
    try:
        return st.secrets.get(name)
    except StreamlitSecretNotFoundError:
        return None


def inject_css():
    st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500;600&display=swap');

    :root {
        --bg: #0B0C10;
        --surface: #15171D;
        --surface-alt: #1B1E26;
        --border: #262A33;
        --text: #ECEAE6;
        --muted: #8A8F9C;
        --coral: #FF5A4E;
        --coral-dim: #7A2E28;
        --teal: #35D0BA;
        --amber: #F5B942;
    }

    html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
    .stApp { background: var(--bg); color: var(--text); }

    h1, h2, h3, .app-title { font-family: 'Space Grotesk', sans-serif !important; letter-spacing: -0.02em; }

    /* Header */
    .coach-header { display: flex; align-items: center; gap: 16px; margin-bottom: 4px; }
    .coach-header .mic-badge {
        width: 52px; height: 52px; border-radius: 14px;
        background: linear-gradient(135deg, var(--coral), #C93A2F);
        display: flex; align-items: center; justify-content: center;
        font-size: 24px; flex-shrink: 0;
        box-shadow: 0 6px 18px rgba(255,90,78,0.25);
    }
    .app-title { font-size: 30px; font-weight: 700; color: var(--text); margin: 0; }
    .app-subtitle { color: var(--muted); font-size: 14px; margin: 6px 0 0 0; }

    .waveform { display: flex; align-items: flex-end; gap: 3px; height: 22px; margin: 18px 0 22px 0; }
    .waveform span {
        display: block; width: 3px; border-radius: 2px;
        background: linear-gradient(180deg, var(--coral), var(--teal));
        animation: wave 1.2s ease-in-out infinite;
        opacity: 0.85;
    }
    @keyframes wave { 0%,100% { height: 20%; } 50% { height: 100%; } }

    hr.coach-divider { border: none; border-top: 1px solid var(--border); margin: 18px 0; }

    /* Cards */
    .coach-card {
        background: var(--surface); border: 1px solid var(--border);
        border-radius: 16px; padding: 22px 24px; margin-bottom: 16px;
    }
    .q-badge {
        display: inline-flex; align-items: center; justify-content: center;
        background: var(--coral-dim); color: var(--coral); font-family: 'JetBrains Mono', monospace;
        font-size: 12px; font-weight: 600; padding: 4px 10px; border-radius: 999px;
        letter-spacing: 0.04em; margin-bottom: 10px;
    }
    .q-text { font-size: 19px; font-weight: 600; line-height: 1.5; color: var(--text); }

    /* Score bars */
    .score-row { margin: 10px 0; }
    .score-label {
        display: flex; justify-content: space-between; font-family: 'JetBrains Mono', monospace;
        font-size: 12px; color: var(--muted); margin-bottom: 4px;
    }
    .score-track { background: var(--surface-alt); border-radius: 6px; height: 8px; overflow: hidden; }
    .score-fill { height: 100%; border-radius: 6px; }

    /* Metric cards */
    .metric-card {
        background: var(--surface); border: 1px solid var(--border); border-radius: 14px;
        padding: 16px 18px; text-align: center;
    }
    .metric-value { font-family: 'Space Grotesk', sans-serif; font-size: 26px; font-weight: 700; color: var(--coral); }
    .metric-label { color: var(--muted); font-size: 12px; text-transform: uppercase; letter-spacing: 0.06em; margin-top: 2px; }

    .verdict-banner {
        border-radius: 14px; padding: 16px 20px; font-size: 15px; line-height: 1.5;
        border-left: 4px solid var(--coral); background: var(--surface); margin: 14px 0;
    }

    /* Streamlit widget overrides */
    .stButton > button[kind="primary"] {
        background: var(--coral); border: none; border-radius: 10px; font-weight: 600;
    }
    .stButton > button[kind="primary"]:hover { background: #E64A3F; }
    .stButton > button[kind="secondary"] { border-radius: 10px; }
    .stProgress > div > div > div > div { background: var(--coral) !important; }
    div[data-testid="stExpander"] { background: var(--surface); border: 1px solid var(--border); border-radius: 12px; }

    /* Native bordered container -> dark card */
    div[data-testid="stVerticalBlockBorderWrapper"] > div {
        background: var(--surface); border: 1px solid var(--border) !important;
        border-radius: 16px !important;
    }

    /* Trim default top padding so the header sits higher */
    .block-container { padding-top: 5rem; }

    .coach-footer {
        text-align: center; color: var(--muted); font-size: 12px;
        margin-top: 40px; padding-top: 16px; border-top: 1px solid var(--border);
    }
    </style>
    """, unsafe_allow_html=True)


def render_score_bar(label: str, value: float, color: str = "var(--coral)"):
    pct = max(0, min(100, value * 10))
    st.markdown(f"""
    <div class="score-row">
        <div class="score-label"><span>{label}</span><span>{value}/10</span></div>
        <div class="score-track"><div class="score-fill" style="width:{pct}%; background:{color};"></div></div>
    </div>
    """, unsafe_allow_html=True)


inject_css()

GROQ_API_KEY = os.getenv("GROQ_API_KEY") or get_secret("GROQ_API_KEY")
GROQ_MODEL = (
    os.getenv("GROQ_MODEL")
    or get_secret("GROQ_MODEL")
    or "openai/gpt-oss-120b"
)
WHISPER_MODEL_SIZE = os.getenv("WHISPER_MODEL", "base")
WHISPER_INITIAL_PROMPT = (
    "Technical interview vocabulary: SDE, software engineering, data structures, "
    "algorithms, Big O, time complexity, binary search, hash map, linked list, "
    "stack, queue, tree, graph, recursion, dynamic programming, API, REST, HTTP, "
    "SQL, database, schema, index, transaction, Python, Java, JavaScript, Git, "
    "Docker, Kubernetes, concurrency, cache, system design, machine learning, "
    "deep learning, neural network, transformer, large language model, LLM, RAG, "
    "embedding, vector database, tokenization, fine-tuning, inference, supervised "
    "learning, unsupervised learning, reinforcement learning, gradient descent, "
    "backpropagation, Adam, Adam optimizer, precision, recall, F1 score, "
    "overfitting, underfitting, cross-validation, feature engineering, dataset, "
    "pandas, NumPy, ETL, regression, classification, batch."
)

if not GROQ_API_KEY:
    st.error("GROQ_API_KEY is missing. Add it to `.env` locally or to Streamlit Cloud → Settings → Secrets.")
    st.stop()

client = Groq(api_key=GROQ_API_KEY)

QUESTION_BANK = {
    "SDE": [
        "Explain the difference between a stack and a queue. When would you use each?",
        "What is time complexity and why does it matter? Give an example.",
        "Explain what REST APIs are and how HTTP methods are used.",
        "What is the difference between SQL and NoSQL databases?",
        "Describe how you would debug a production issue.",
        "What is Git and explain the difference between merge and rebase.",
        "Explain object-oriented programming principles with examples.",
        "What is a memory leak and how would you identify one?",
    ],
    "AI Engineer": [
        "Explain the difference between supervised, unsupervised, and reinforcement learning.",
        "What is overfitting and how do you prevent it?",
        "Describe how transformers work in NLP.",
        "What is the difference between precision and recall?",
        "Explain gradient descent and its variants.",
        "What is RAG (Retrieval Augmented Generation) and when would you use it?",
        "How do you evaluate the performance of a language model?",
        "What is fine-tuning vs prompt engineering?",
    ],
    "Data Analyst": [
        "Explain the difference between mean, median, and mode.",
        "What is a p-value and how do you interpret it?",
        "Describe how you would handle missing data in a dataset.",
        "What is the difference between correlation and causation?",
        "Explain what A/B testing is and how you'd set one up.",
        "How would you identify outliers in a dataset?",
        "What SQL query would you write to find the top 5 customers by revenue?",
        "Explain what a pivot table is and when you'd use one.",
    ],
}

# ──────────────────────────────────────────────────────────────────────────
# Cached resources
# ──────────────────────────────────────────────────────────────────────────

@st.cache_resource(show_spinner=False)
def get_whisper_model():
    """Load the Whisper model, falling back to 'tiny' if the configured
    size fails to load (e.g. OOM on Streamlit Cloud's free 1GB tier)."""
    try:
        return WhisperModel(WHISPER_MODEL_SIZE, device="cpu", compute_type="int8")
    except Exception as e:
        if WHISPER_MODEL_SIZE != "tiny":
            st.warning(
                f"Could not load Whisper model '{WHISPER_MODEL_SIZE}' ({e}). "
                "Falling back to 'tiny'."
            )
            return WhisperModel("tiny", device="cpu", compute_type="int8")
        raise


def get_questions(role: str, count: int = 5):
    pool = QUESTION_BANK.get(role, QUESTION_BANK["SDE"])
    return random.sample(pool, min(count, len(pool)))


def text_to_speech(text: str) -> bytes:
    tts = gTTS(text=text, lang="en", slow=False)
    buf = io.BytesIO()
    tts.write_to_fp(buf)
    buf.seek(0)
    return buf.read()


def audio_file_suffix(audio_file) -> str:
    suffix = os.path.splitext(getattr(audio_file, "name", ""))[1].lower()
    if suffix in {".wav", ".mp3", ".m4a", ".webm"}:
        return suffix

    mime_type = getattr(audio_file, "type", "").lower()
    return {
        "audio/wav": ".wav",
        "audio/x-wav": ".wav",
        "audio/mpeg": ".mp3",
        "audio/mp3": ".mp3",
        "audio/mp4": ".m4a",
        "audio/x-m4a": ".m4a",
        "audio/webm": ".webm",
    }.get(mime_type, ".wav")


def transcribe_audio(audio_bytes: bytes, suffix: str = ".wav") -> str:
    model = get_whisper_model()
    tmp = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
    tmp_path = tmp.name
    try:
        with tmp:
            tmp.write(audio_bytes)

        segments, _info = model.transcribe(
            tmp_path,
            beam_size=5,
            language="en",
            vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=500),
            condition_on_previous_text=False,
            initial_prompt=WHISPER_INITIAL_PROMPT,
        )
        return " ".join(seg.text.strip() for seg in segments).strip()
    finally:
        os.unlink(tmp_path)


# ──────────────────────────────────────────────────────────────────────────
# Session state
# ──────────────────────────────────────────────────────────────────────────

def init_state():
    defaults = {
        "stage": "role_select",   # role_select -> interview -> summary
        "role": None,
        "candidate_name": "Candidate",
        "questions": [],
        "current_index": 0,
        "interview_id": 0,
        "answers": [],
        "scores": [],
        "last_audio_id": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def reset_session():
    for k in ["stage", "role", "questions", "current_index", "answers", "scores", "last_audio_id"]:
        if k in st.session_state:
            del st.session_state[k]
    init_state()


init_state()

bar_heights = [40, 70, 100, 55, 85, 45, 90, 60, 75, 50, 95, 65]
bars_html = "".join(
    f'<span style="height:{h}%; animation-delay:{i*0.08}s;"></span>' for i, h in enumerate(bar_heights)
)
st.markdown(f"""
<div class="coach-header">
    <div class="mic-badge">🎙️</div>
    <div>
        <p class="app-title">AI Interview Coach</p>
        <p class="app-subtitle">Real-time voice interview simulator — scored on relevance, clarity, technical accuracy, and confidence. Confidence is judged from the transcript's wording, not from voice or tone.</p>
    </div>
</div>
<div class="waveform">{bars_html}</div>
<hr class="coach-divider" />
""", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────────────────
# Stage 1 — role selection
# ──────────────────────────────────────────────────────────────────────────

if st.session_state.stage == "role_select":
    with st.container(border=True):
        name_input = st.text_input(
            "Your name",
            value="" if st.session_state.candidate_name == "Candidate" else st.session_state.candidate_name,
            placeholder="Candidate",
        )
        st.session_state.candidate_name = name_input.strip() if name_input.strip() else "Candidate"
        role = st.selectbox("Choose the role you're interviewing for", list(QUESTION_BANK.keys()))
        num_q = st.slider("Number of questions", 3, 8, 5)

    if st.button("Start Interview", type="primary"):
        st.session_state.interview_id += 1
        st.session_state.role = role
        st.session_state.questions = get_questions(role, num_q)
        st.session_state.current_index = 0
        st.session_state.answers = []
        st.session_state.scores = []
        st.session_state.stage = "interview"
        st.rerun()

# ──────────────────────────────────────────────────────────────────────────
# Stage 2 — interview loop
# ──────────────────────────────────────────────────────────────────────────

elif st.session_state.stage == "interview":
    idx = st.session_state.current_index
    total = len(st.session_state.questions)
    question = st.session_state.questions[idx]

    st.progress(idx / total, text=f"Question {idx + 1} of {total}")

    st.markdown(f"""
    <div class="coach-card">
        <span class="q-badge">{st.session_state.role.upper()} · Q{idx + 1}/{total}</span>
        <div class="q-text">{question}</div>
    </div>
    """, unsafe_allow_html=True)

    with st.spinner("Loading question audio..."):
        try:
            audio_bytes = text_to_speech(question)
            st.audio(audio_bytes, format="audio/mp3")
        except Exception as e:
            st.warning(f"Could not generate question audio: {e}")

    st.markdown("**Record or upload your answer:**")
    audio_widget_id = f"{st.session_state.interview_id}_{idx}"
    mic_audio = st.audio_input(
        "Record your answer",
        key=f"answer_recording_{audio_widget_id}",
    )
    uploaded_audio = st.file_uploader(
        "...or upload an audio file",
        type=["wav", "mp3", "m4a", "webm"],
        key=f"answer_upload_{audio_widget_id}",
    )

    if uploaded_audio is not None:
        answer_audio = uploaded_audio
        audio_source = "uploaded file"
        audio_name = uploaded_audio.name
    elif mic_audio is not None:
        answer_audio = mic_audio
        audio_source = "microphone recording"
        audio_name = getattr(mic_audio, "name", None) or f"recording_q{idx + 1}.wav"
    else:
        answer_audio = None

    if answer_audio is not None:
        preview_bytes = answer_audio.getvalue()
        audio_suffix = audio_file_suffix(answer_audio)
        st.caption(
            f"Using {audio_source}: `{audio_name}` "
            f"({len(preview_bytes) / 1024:.1f} KB)."
        )
        st.caption("Play it back to confirm your audio is there:")
        st.audio(preview_bytes)
        if len(preview_bytes) < 8000:
            st.warning(
                "That recording looks very short or silent. Make sure your mic isn't muted "
                "and you're speaking for at least 2–3 seconds before re-recording."
            )

    col1, col2 = st.columns([1, 1])
    with col1:
        submit = st.button("Submit Answer", type="primary", disabled=answer_audio is None)
    with col2:
        skip = st.button("Skip Question")

    if submit and answer_audio is not None:
        with st.spinner("Transcribing your answer..."):
            transcript = transcribe_audio(preview_bytes, suffix=audio_suffix)

        if not transcript:
            st.error(
                "Could not detect any speech in that recording. Common causes: mic muted at the "
                "OS/browser level, recording stopped too fast, or background noise only. "
                "Try again, or use the file-upload option instead."
            )
        else:
            st.markdown(f"""
            <div class="coach-card" style="border-left: 3px solid var(--teal);">
                <span class="q-badge" style="background:rgba(53,208,186,0.12); color:var(--teal);">TRANSCRIPT</span>
                <div style="color:var(--text); line-height:1.6;">{html.escape(transcript)}</div>
            </div>
            """, unsafe_allow_html=True)
            with st.spinner("Scoring your answer with AI..."):
                try:
                    score = score_answer(client, GROQ_MODEL, st.session_state.role, question, transcript)
                except Exception as e:
                    st.error(f"Scoring failed; no score was saved. {e}")
                    score = None

            if score:
                st.session_state.answers.append(transcript)
                st.session_state.scores.append(score)
                st.session_state.current_index += 1
                if st.session_state.current_index >= total:
                    st.session_state.stage = "summary"
                st.rerun()

    if skip:
        st.session_state.answers.append(SKIPPED_ANSWER)
        st.session_state.scores.append({
            "relevance": 0, "clarity": 0, "technical_accuracy": 0, "confidence": 0,
            "overall": 0, "feedback": "Question skipped.", "improvement_tips": []
        })
        st.session_state.current_index += 1
        if st.session_state.current_index >= total:
            st.session_state.stage = "summary"
        st.rerun()

# ──────────────────────────────────────────────────────────────────────────
# Stage 3 — summary + PDF
# ──────────────────────────────────────────────────────────────────────────

elif st.session_state.stage == "summary":
    scores = st.session_state.scores
    answered_responses, skipped_count = split_session_responses(
        st.session_state.questions, st.session_state.answers, scores
    )
    answered_scores = [response[3] for response in answered_responses]
    avg = (
        round(sum(s["overall"] for s in answered_scores) / len(answered_scores), 2)
        if answered_scores else None
    )

    if avg is None:
        verdict, vcolor = "No answers were scored. All questions were skipped.", "var(--muted)"
    elif avg >= 7.5:
        verdict, vcolor = "Strong Candidate — solid knowledge across the board. Push for depth in your weaker spots.", "var(--teal)"
    elif avg >= 5:
        verdict, vcolor = "Promising — good foundation with room to grow. Revisit the flagged topics before your next interview.", "var(--amber)"
    else:
        verdict, vcolor = "Needs Work — revisit the fundamentals and structure answers using the STAR method.", "var(--coral)"

    st.markdown(f"""
    <div class="verdict-banner" style="border-left-color:{vcolor};">
        <strong>Interview complete.</strong> {verdict}
    </div>
    """, unsafe_allow_html=True)

    c1, c2, c3, c4 = st.columns(4)
    for col, label, value in [
        (c1, "Role", st.session_state.role),
        (c2, "Questions Answered", len(answered_responses)),
        (c3, "Skipped", skipped_count),
        (c4, "Average Score", f"{avg}/10" if avg is not None else "N/A"),
    ]:
        col.markdown(f"""
        <div class="metric-card">
            <div class="metric-value">{value}</div>
            <div class="metric-label">{label}</div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    for i, (q, a, s) in enumerate(zip(st.session_state.questions, st.session_state.answers, scores), 1):
        with st.expander(f"Q{i}: {q}"):
            if a == SKIPPED_ANSWER:
                st.info("Skipped — not included in the score.")
            else:
                st.markdown(f"**Your answer:** {a}")
                render_score_bar("Relevance", s['relevance'], "var(--coral)")
                render_score_bar("Clarity", s['clarity'], "var(--teal)")
                render_score_bar("Technical Accuracy", s['technical_accuracy'], "var(--amber)")
                render_score_bar("Confidence", s['confidence'], "var(--coral)")
                st.write(f"**Feedback:** {s.get('feedback', '')}")
                tips = s.get("improvement_tips", [])
                if tips:
                    st.write("**Improvement tips:**")
                    for tip in tips:
                        st.write(f"- {tip}")

    session_data = {
        "role": st.session_state.role,
        "candidate_name": st.session_state.candidate_name,
        "questions": st.session_state.questions,
        "answers": st.session_state.answers,
        "scores": scores,
    }
    pdf_bytes = generate_report(session_data)

    st.download_button(
        "Download PDF Report",
        data=pdf_bytes,
        file_name=f"interview_report_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf",
        mime="application/pdf",
        type="primary",
    )

    if st.button("Start a New Interview"):
        reset_session()
        st.rerun()

st.markdown('<div class="coach-footer">Generated by Ayush Singh Tomar • Practice makes you perfect.</div>', unsafe_allow_html=True)