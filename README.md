# 🎙️ AI Interview Coach

![Python](https://img.shields.io/badge/Python-3.12-blue)
![Streamlit](https://img.shields.io/badge/Streamlit-1.60-FF4B4B)
![Groq](https://img.shields.io/badge/Groq-GPT--OSS_120B-F55036)
![Whisper](https://img.shields.io/badge/Faster--Whisper-Speech--to--Text-412991)
![Deployed](https://img.shields.io/badge/Live-Streamlit_Cloud-brightgreen)
[![CI](https://github.com/ayush-s-tomar/ai-interview-coach/actions/workflows/ci.yml/badge.svg)](https://github.com/ayush-s-tomar/ai-interview-coach/actions/workflows/ci.yml)
![License](https://img.shields.io/badge/License-MIT-yellow)

**Speak your answer. Get scored like a real interviewer would. Walk away with a PDF that says exactly where you lost points.**

A voice-based mock interview simulator that scores answers on relevance, clarity, technical accuracy, and confidence — then generates a personalized feedback report. Confidence is judged from the transcript's wording, not from voice or tone. Audio is temporarily written to disk for transcription and deleted afterward; reports are generated in memory.

🔗 **[Live Demo](https://mockinterview-ai.streamlit.app/)**

![AI Interview Coach recording screen with role selection](ai-interview-demo.png)

---

## 📚 Contents

[Why I Built This](#-why-i-built-this) · [Features](#-features) · [Architecture](#️-architecture) · [Tech Stack](#️-tech-stack) · [How It Works](#-how-it-works) · [Run Locally](#-run-locally) · [Tests](#-tests) · [Env Vars](#-environment-variables) · [Structure](#-project-structure) · [Known Limitations](#️-known-limitations) · [Roadmap](#️-roadmap)

---

## 💡 Why I Built This

Every fresher faces the same problem — you can grind DSA and system design, but nobody tells you how your actual spoken answers land in a real interview. I built this while prepping for my own interviews. It's the tool I wished existed: record an answer, get scored like a real interviewer would, and see exactly where you lose points.

---

## ✨ Features

- 🎯 **Role-based questions** — SDE, AI Engineer, Data Analyst
- 🔊 **Spoken questions** — gTTS reads each question aloud, like a real interviewer
- 🎤 **Voice recording** — answer verbally, right in the browser (or upload audio)
- 🤖 **AI scoring** — Groq (OpenAI GPT-OSS 120B) evaluates across 4 dimensions: Relevance · Clarity · Technical Accuracy · Confidence (judged from transcript wording, not voice or tone)
- 📄 **PDF report** — per-question breakdown with concrete improvement tips
- ⚡ **Fast transcription** — Faster-Whisper, with automatic fallback to a lighter model if the configured one fails to load
- 🔒 **Privacy-conscious** — audio is written to a temporary file for transcription and deleted afterward; the transcript is sent to Groq for scoring; PDF reports are generated in memory

---

## 🏗️ Architecture

Streamlit app with separate scoring and PDF-report modules — no separate backend or database. Audio is captured client-side and briefly written to a temporary file for Faster-Whisper transcription; that file is deleted when transcription finishes. Answers are scored by a single Groq LLM call, and the PDF is rendered in memory for download.

```
Browser mic → Faster-Whisper (temporary audio file) → Groq GPT-OSS 120B → ReportLab PDF (in-memory)
```

**Design trade-off:** the UI remains a single Streamlit entry point, while scoring and report generation are separate modules so they can be tested independently. There is no client/server split, which keeps deployment on Streamlit Cloud simple.

---

## 🛠️ Tech Stack

| Layer | Technology | Why |
|---|---|---|
| App | Streamlit | Lightweight UI and orchestration, with separate scoring and report modules |
| Transcription | Faster-Whisper | Up to 4x faster than OpenAI Whisper, runs on CPU |
| AI Scoring | Groq API (`openai/gpt-oss-120b`, configurable with `GROQ_MODEL`) | Fast inference |
| Text-to-Speech | gTTS | Lightweight, no API key needed |
| PDF Generation | ReportLab | Full control over report layout |
| Deployment | Streamlit Community Cloud | Free tier, zero DevOps |

---

## 📊 How It Works

```
1. Select role    →  SDE / AI Engineer / Data Analyst
2. Hear question  →  gTTS speaks the question aloud
3. Record answer  →  Browser mic captures audio (or upload a file)
4. Transcribe     →  Faster-Whisper converts speech to text
5. Score          →  Groq GPT-OSS 120B scores on 4 dimensions (confidence from transcript wording, not voice or tone)
6. Download       →  ReportLab generates a personalized PDF report
```

---

## 🚀 Run Locally

```bash
# Clone the repo
git clone https://github.com/ayush-s-tomar/ai-interview-coach.git
cd ai-interview-coach/streamlit_app

# Install dependencies
pip install -r requirements.txt

# Add your Groq API key
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
# Edit .streamlit/secrets.toml and add GROQ_API_KEY = "gsk_..."

# Run the app
streamlit run streamlit_app.py
```

App → http://localhost:8501

For Streamlit Community Cloud, select Python 3.12 in **Advanced settings** to match CI and the current Cloud default.

---

## 🧪 Tests

From the repository root:

```bash
pip install -r streamlit_app/requirements.txt pytest
python -m pytest -q
```

The tests use a fake Groq client, so no API key is needed. CI runs them along with Ruff and a syntax check.

---

## 🔑 Environment Variables

| Variable | Description |
|---|---|
| `GROQ_API_KEY` | Get free at [console.groq.com](https://console.groq.com) |
| `GROQ_MODEL` | Groq model ID (default: `openai/gpt-oss-120b`) |
| `WHISPER_MODEL` | `tiny` (fast) or `base` (accurate, default) |

On Streamlit Cloud, set these under **Settings → Secrets** instead of a local `.env`.

---

## 📁 Project Structure

```
ai-interview-coach/
├── .github/
│   └── workflows/
│       └── ci.yml
├── streamlit_app/
│   ├── streamlit_app.py        # UI, transcription, and session orchestration
│   ├── scoring.py              # Groq scoring request and score validation
│   ├── report.py               # PDF generation, response splitting, and report text helpers
│   ├── requirements.txt
│   └── .streamlit/
│       └── secrets.toml.example
└── tests/
    ├── test_report.py
    └── test_scoring.py
```

---

## ⚠️ Known Limitations

- **Whisper fallback trades accuracy for stability** — if the configured model fails to load (for example, under memory pressure on the free-tier host), the app shows a warning and uses the lighter `tiny` model; scoring quality depends on how much the transcript degrades.
- **Scoring has no independent second check** — a single Groq LLM call grades all four dimensions in one pass; there's no separate model or rubric-based check the way a real interview panel would cross-validate a score.
- **No session persistence** — every practice session starts fresh, so there's no way yet to track improvement across attempts (see [Roadmap](#️-roadmap) — an interview history dashboard isn't built yet).

---

## 🗺️ Roadmap

- [ ] More roles (Product Manager, Data Engineer)
- [ ] Confidence detection via audio prosody analysis
- [ ] Interview history dashboard
- [ ] Shareable report links

---

## 👤 Author

**Ayush Singh Tomar** — AI/ML Developer
[GitHub](https://github.com/ayush-s-tomar) · [Dev.to](https://dev.to/ayushsinghtomar) · [Portfolio](https://ayush-s-tomar.vercel.app)

---

## 📄 License

MIT — free to use, modify and distribute.

---

*Built to solve a real problem — I made this while preparing for interviews myself.*
