"""
AI Interview Coach — Streamlit Edition
Single-file rebuild of the original FastAPI + React app, for deployment on
Streamlit Community Cloud (Render backend was suspended).

Flow: pick role -> hear question (gTTS) -> record/upload answer ->
Faster-Whisper transcribes -> Groq GPT-OSS scores -> PDF report at the end.
"""

import html
import io
import json
import os
import random
import tempfile
from datetime import datetime
from xml.sax.saxutils import escape

import streamlit as st
from dotenv import load_dotenv
from faster_whisper import WhisperModel
from groq import Groq
from gtts import gTTS
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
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

SCORING_PROMPT = """You are a strict but fair technical interview evaluator. Score the candidate's answer to the interview question below.

Role being interviewed for: {role}
Question: {question}
Candidate's Answer: {answer}

Evaluate on these 4 dimensions (each 0-10):
1. RELEVANCE: Did they answer the actual question asked?
2. CLARITY: Was the answer clear, structured, and easy to follow?
3. TECHNICAL_ACCURACY: Was the technical content correct and precise?
4. CONFIDENCE: Did the answer show confidence (avoid filler phrases like "I think maybe", "I'm not sure but")?

Return ONLY a valid JSON object with this exact structure:
{{
  "relevance": <float 0-10>,
  "clarity": <float 0-10>,
  "technical_accuracy": <float 0-10>,
  "confidence": <float 0-10>,
  "feedback": "<2-3 sentence overall feedback>",
  "keywords_matched": ["<key term 1>", "<key term 2>"],
  "improvement_tips": ["<tip 1>", "<tip 2>", "<tip 3>"]
}}"""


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


def score_answer(role: str, question: str, answer: str) -> dict:
    prompt = SCORING_PROMPT.format(role=role, question=question, answer=answer)
    response = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0.2,
        max_tokens=2048,
    )
    if not response.choices:
        raise ValueError("The scoring model returned no response. Please retry.")

    content = response.choices[0].message.content
    if not isinstance(content, str) or not content.strip():
        raise ValueError("The scoring model returned an empty response. Please retry.")

    try:
        result = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ValueError(
            "The scoring model returned invalid JSON. Please retry."
        ) from exc

    if not isinstance(result, dict):
        raise ValueError("The scoring model response must be a JSON object.")

    dims = ["relevance", "clarity", "technical_accuracy", "confidence"]
    for dimension in dims:
        score = result.get(dimension)
        if (
            isinstance(score, bool)
            or not isinstance(score, (int, float))
            or not 0 <= score <= 10
        ):
            raise ValueError(
                f"The scoring model returned an invalid {dimension} score; "
                "expected a number from 0 to 10."
            )

    result["overall"] = round(sum(result[dimension] for dimension in dims) / 4, 2)
    return result


# ──────────────────────────────────────────────────────────────────────────
# PDF report (unchanged from ReportLab service)
# ──────────────────────────────────────────────────────────────────────────

SKIPPED_ANSWER = "(skipped)"


def split_session_responses(questions, answers, scores):
    answered = []
    skipped_count = 0
    for index, (question, answer, score) in enumerate(
        zip(questions, answers, scores), 1
    ):
        if answer == SKIPPED_ANSWER:
            skipped_count += 1
        else:
            answered.append((index, question, answer, score))
    return answered, skipped_count


def generate_report(session_data: dict) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        rightMargin=20 * mm, leftMargin=20 * mm,
        topMargin=20 * mm, bottomMargin=20 * mm
    )
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle("Title", parent=styles["Title"],
        fontSize=22, textColor=colors.HexColor("#1a1a2e"), spaceAfter=4)
    subtitle_style = ParagraphStyle("Subtitle", parent=styles["Normal"],
        fontSize=11, textColor=colors.HexColor("#4a4a8a"), spaceAfter=12)
    heading_style = ParagraphStyle("Heading", parent=styles["Heading2"],
        fontSize=13, textColor=colors.HexColor("#2d2d72"), spaceBefore=14, spaceAfter=6)
    body_style = ParagraphStyle("Body", parent=styles["Normal"],
        fontSize=10, leading=15, textColor=colors.HexColor("#333333"))
    tip_style = ParagraphStyle("Tip", parent=styles["Normal"],
        fontSize=9, leading=13, textColor=colors.HexColor("#555555"), leftIndent=10)

    elements = []
    role = session_data.get("role", "Software Engineer")
    candidate = session_data.get("candidate_name", "Candidate")
    date_str = datetime.now().strftime("%B %d, %Y")
    scores_list = session_data.get("scores", [])
    questions = session_data.get("questions", [])
    answers = session_data.get("answers", [])
    answered_responses, skipped_count = split_session_responses(
        questions, answers, scores_list
    )
    answered_scores = [response[3] for response in answered_responses]

    def escape_report_text(text):
        normalized_text = text.replace("\u2010", "-").replace("\u2011", "-").replace("\u2012", "-")
        return escape(normalized_text)

    elements.append(Paragraph("AI Interview Coach", title_style))
    elements.append(Paragraph(f"Performance Report — {escape_report_text(role)} | {date_str}", subtitle_style))
    elements.append(Paragraph(f"Candidate: <b>{escape_report_text(candidate)}</b>", body_style))
    elements.append(Paragraph(
        f"Questions answered: {len(answered_responses)} | Skipped: {skipped_count}",
        body_style,
    ))
    elements.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor("#2d2d72"), spaceAfter=12))

    score_dimensions = {
        "Relevance": "relevance",
        "Clarity": "clarity",
        "Technical Accuracy": "technical_accuracy",
        "Confidence": "confidence",
        "Overall": "overall",
    }
    avg_scores = {
        label: round(sum(s.get(key, 0) for s in answered_scores) / len(answered_scores), 1)
        for label, key in score_dimensions.items()
    } if answered_scores else {}

    elements.append(Paragraph("Overall Performance", heading_style))

    def score_bar(score):
        filled = int(score)
        return "#" * filled + "-" * (10 - filled)

    summary_data = [["Dimension", "Score", "Visual"]]
    if answered_scores:
        for dim, val in avg_scores.items():
            summary_data.append([dim, f"{val}/10", score_bar(val)])
    else:
        for dim in score_dimensions:
            summary_data.append([dim, "N/A", "No answers scored"])

    t = Table(summary_data, colWidths=[55 * mm, 25 * mm, 80 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2d2d72")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, 0), 10),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#f0f0f8"), colors.white]),
        ("FONTSIZE", (0, 1), (-1, -1), 9),
        ("FONTNAME", (2, 1), (2, -1), "Courier"),
        ("TEXTCOLOR", (2, 1), (2, -1), colors.HexColor("#2d2d72")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    elements.append(t)
    elements.append(Spacer(1, 10))

    elements.append(Paragraph("Question-by-Question Breakdown", heading_style))
    for i, (q, a, s) in enumerate(zip(questions, answers, scores_list), 1):
        block = []
        block.append(Paragraph(f"<b>Q{i}:</b> {escape_report_text(q)}", body_style))
        block.append(Spacer(1, 3))
        if a == SKIPPED_ANSWER:
            block.append(Paragraph("<i>Status:</i> Skipped (not included in scores).", tip_style))
        else:
            ans_text = a if len(a) <= 300 else a[:300] + "..."
            ans_text = escape_report_text(ans_text)
            block.append(Paragraph(f"<i>Answer:</i> {ans_text}", tip_style))
            block.append(Spacer(1, 4))

            scores_row = [
                ["Relevance", "Clarity", "Tech Accuracy", "Confidence", "Overall"],
                [f"{s.get('relevance',0)}/10", f"{s.get('clarity',0)}/10",
                 f"{s.get('technical_accuracy',0)}/10", f"{s.get('confidence',0)}/10",
                 f"{s.get('overall',0)}/10"],
            ]
            mini_t = Table(scores_row, colWidths=[32 * mm] * 5)
            mini_t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8e8f4")),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#bbbbcc")),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]))
            block.append(mini_t)
            block.append(Spacer(1, 4))
            block.append(Paragraph(
                f"<b>Feedback:</b> {escape_report_text(s.get('feedback', ''))}", body_style
            ))
            block.append(Spacer(1, 3))

            tips = s.get("improvement_tips", [])
            if tips:
                block.append(Paragraph("<b>Improvement Tips:</b>", body_style))
                for tip in tips:
                    block.append(Paragraph(f"• {escape_report_text(tip)}", tip_style))

        block.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#dddddd"),
                                 spaceAfter=8, spaceBefore=8))
        elements.append(KeepTogether(block))

    overall = avg_scores.get("Overall")
    if overall is None:
        verdict = "No answers were scored, so a performance verdict is unavailable."
        verdict_color = "#555555"
    elif overall >= 7.5:
        verdict = "Strong Candidate — You demonstrated solid knowledge. Focus on depth in weak areas."
        verdict_color = "#1a7a1a"
    elif overall >= 5:
        verdict = "Promising — Good foundation with room to grow. Review flagged topics before your next interview."
        verdict_color = "#8a6a00"
    else:
        verdict = "Needs Work — Revisit the fundamentals and practice structured answers using the STAR method."
        verdict_color = "#8a1a1a"

    verdict_style = ParagraphStyle("Verdict", parent=styles["Normal"],
        fontSize=11, textColor=colors.HexColor(verdict_color), leading=16)
    elements.append(Paragraph("Final Verdict", heading_style))
    elements.append(Paragraph(verdict, verdict_style))
    elements.append(Spacer(1, 6))
    elements.append(Paragraph(
        "Generated by Ayush Singh Tomar • Practice makes you perfect.",
        ParagraphStyle("Footer", parent=styles["Normal"], fontSize=8,
                       textColor=colors.grey, alignment=TA_CENTER)
    ))

    doc.build(elements)
    return buffer.getvalue()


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
        <p class="app-subtitle">Real-time voice interview simulator — scored on relevance, clarity, technical accuracy, and confidence.</p>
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
                    score = score_answer(st.session_state.role, question, transcript)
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