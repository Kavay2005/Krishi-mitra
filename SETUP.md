# 🌾 Krishi Mitra — Setup & Run Guide

## Project Structure

```
krishi_mitra/
├── .env                          ← API keys (already filled)
├── requirements.txt
│
├── data/
│   ├── ICAR_multi-RAG.pdf        ← Source PDF (reference only)
│   ├── icar_faiss.index          ← Pre-built FAISS index (1266 vectors, dim=384)
│   ├── icar_knowledge_base.json  ← Nested KB: State→Section→Crop→[records]
│   ├── icar_vector_map.json      ← vector_id → {state,section,crop,intent,page}
│   └── history/                  ← Auto-created; stores chat sessions as JSON
│
├── backend/
│   ├── main.py       ← Orchestration pipeline (the run() function)
│   ├── router.py     ← Query classifier → 5 routes
│   ├── llm.py        ← Groq LLaMA3-70b + 3 prompt templates
│   ├── rag/
│   │   └── search.py ← FAISS semantic search with metadata filters
│   └── apis/
│       └── api_clients.py ← Weather (OWM) + Mandi (Agmarknet)
│
├── frontend/
│   └── app.py        ← Streamlit chatbot UI
│
└── utils/
    └── history_manager.py ← JSON-based persistent chat sessions
```

---

## Pipeline Architecture

```
User Query
    │
    ▼
router.route(query)          ← keyword classifier
    │
    ├─ "weather"      → OWM API  →  format_weather()
    │
    ├─ "mandi"        → Agmarknet API  →  format_mandi()
    │
    ├─ "weather+rag"  → OWM + FAISS search + Groq LLaMA3-70b
    │                   (query mentions crop + weather keyword)
    │
    ├─ "mandi+rag"    → Agmarknet + FAISS search + Groq LLaMA3-70b
    │                   (query mentions mandi + cultivation keyword)
    │
    └─ "rag"          → FAISS search → Groq LLaMA3-70b
                        (pure ICAR advisory Q&A)
```

---

## Setup

### Step 1 — Install Python dependencies

```bash
cd krishi_mitra
pip install -r requirements.txt
```

### Step 2 — Verify API keys in `.env`

```
GROQ_API_KEY=...        # https://console.groq.com
WEATHER_API_KEY=...     # https://openweathermap.org/api
MANDI_API_KEY=...       # https://data.gov.in
```

### Step 3 — Run the chatbot

```bash
streamlit run frontend/app.py
```

That's it. The FAISS index is already built — no extra build step needed.

---

## Example Queries

| Query | Route |
|-------|-------|
| `Best rice variety for Andhra Pradesh kharif?` | RAG |
| `Weather in Hyderabad today` | WEATHER |
| `Mandi price of wheat in Punjab` | MANDI |
| `Weather in Nagpur — safe to spray on cotton?` | WEATHER+RAG |
| `Wheat mandi price Rajasthan — when should I sell?` | MANDI+RAG |
| `Potato blight management in Bihar` | RAG |
| `Fertilizer for sugarcane in UP` | RAG |

---

## FAISS Index Details

| Property | Value |
|----------|-------|
| Vectors | 1,266 |
| Dimensions | 384 |
| Embedding model | `paraphrase-multilingual-MiniLM-L12-v2` |
| States covered | 29 |
| Languages | English, Hindi, Telugu, Kannada, Malayalam, Bengali, Punjabi, Gujarati |
| Index type | `IndexFlatL2` |

---

## Chat History

Sessions are saved automatically to `data/history/<session_id>.json`.
Use the sidebar to switch between sessions, delete old ones, or export a chat as `.txt`.
