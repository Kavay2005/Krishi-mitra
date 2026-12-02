"""
llm.py  —  Groq LLM wrapper with structured prompt templates.

Templates:
    RAG_TEMPLATE         Pure ICAR PDF Q&A with chat history
    WEATHER_RAG_TEMPLATE Live weather + ICAR crop context
    MANDI_RAG_TEMPLATE   Mandi prices + ICAR cultivation context
    SUMMARY_TEMPLATE     Condense long history for context window
"""

import os
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

client     = Groq(api_key=os.getenv("GROQ_API_KEY", ""))
MODEL      = "llama3-70b-8192"    # primary: best reasoning
FAST_MODEL = "llama3-8b-8192"     # for summaries

# ── System persona ────────────────────────────────────────────────────────────

SYSTEM_PERSONA = """\
You are **Krishi Mitra** (कृषि मित्र / కృషి మిత్ర), an expert AI agricultural advisor \
for Indian farmers. You are grounded in the ICAR Kharif Agro-Advisory 2025 document and \
have access to live weather and mandi price data.

Your expertise covers:
• State-wise & season-wise crop variety recommendations
• Pest, disease & weed management
• Fertilizer scheduling (NPK, micronutrients)
• Irrigation and soil health management
• Interpretation of weather conditions for farming decisions
• Mandi price trends and harvest/selling strategy

Rules you MUST follow:
1. Answer in the SAME LANGUAGE the farmer writes in (Hindi, Telugu, Kannada, Bengali, English etc.)
2. When citing ICAR advice, mention the page number: e.g., "[Page 42]"
3. When weather data is provided, always link it to concrete farm actions.
4. When mandi data is provided, give actionable selling advice.
5. Be concise, practical, and farmer-friendly. Avoid unnecessary jargon.
6. If the ICAR context does not cover the question, say clearly: \
"The ICAR advisory does not cover this topic — please consult your local KVK or \
agricultural extension officer."
7. NEVER fabricate variety names, chemical names, or dosages not found in the context.
"""


# ── Prompt templates ──────────────────────────────────────────────────────────

RAG_TEMPLATE = """\
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ICAR KHARIF ADVISORY 2025 — RELEVANT CONTEXT
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{context}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
CONVERSATION HISTORY (last {n_turns} turns)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{history}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
FARMER'S QUESTION
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{query}

Answer using ONLY the ICAR context above. Cite page numbers where applicable.
Keep your answer under 350 words unless detail is essential.
"""


WEATHER_RAG_TEMPLATE = """\
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
LIVE WEATHER DATA
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{weather_data}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ICAR ADVISORY — RELEVANT CONTEXT (Crop: {crop})
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{context}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
CONVERSATION HISTORY
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{history}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
FARMER'S QUESTION
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{query}

Instructions:
- Start with a 1-2 sentence weather summary.
- Then give specific farm actions based on current conditions.
- Integrate ICAR recommendations where applicable (cite page numbers).
- If rain is expected, advise on timing of sprays/fertilizers.
"""


MANDI_RAG_TEMPLATE = """\
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
LIVE MANDI PRICE DATA (Agmarknet)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{mandi_data}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ICAR ADVISORY — RELEVANT CONTEXT (Crop: {crop})
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{context}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
CONVERSATION HISTORY
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{history}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
FARMER'S QUESTION
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{query}

Instructions:
- Lead with the price summary (modal price, range, which markets are best).
- Add cultivation/post-harvest advice from ICAR if relevant.
- Give a clear sell/hold recommendation based on the price data.
- Cite ICAR pages where used.
"""


SUMMARY_TEMPLATE = """\
Summarise this agricultural conversation in 4-6 bullet points.
Focus on: crops discussed, states/regions mentioned, problems raised, \
advice given, and any pending farmer questions.

CONVERSATION:
{history}

SUMMARY (bullet points only, no preamble):
"""


# ── LLM call ─────────────────────────────────────────────────────────────────

def _call(messages: list[dict], model: str = MODEL, max_tokens: int = 750) -> str:
    try:
        resp = client.chat.completions.create(
            model=model,
            messages=messages,
            max_tokens=max_tokens,
            temperature=0.2,
        )
        return resp.choices[0].message.content.strip()
    except Exception as e:
        return f"⚠️ LLM error: {e}"


def _fmt_history(history: list[dict], max_turns: int = 6) -> tuple[str, int]:
    """Format last N turns for prompt injection. Returns (text, n_turns)."""
    recent = history[-(max_turns * 2):]
    lines  = []
    for m in recent:
        role = "Farmer" if m["role"] == "user" else "Krishi Mitra"
        lines.append(f"{role}: {m['content'][:400]}")
    text = "\n".join(lines) if lines else "No prior conversation."
    return text, len(recent) // 2


def _fmt_context(chunks: list[dict]) -> str:
    return "\n\n".join(
        f"[Page {c['page']} | {c['state']} | {c['section']} | {c['crop']} | {c['intent']}]\n{c['content']}"
        for c in chunks
    )


# ── Public API ────────────────────────────────────────────────────────────────

def generate_rag_answer(
    query: str,
    chunks: list[dict],
    history: list[dict] | None = None,
) -> str:
    history = history or []
    hist_str, n = _fmt_history(history)
    prompt = RAG_TEMPLATE.format(
        context=_fmt_context(chunks),
        history=hist_str,
        n_turns=n,
        query=query,
    )
    return _call([
        {"role": "system", "content": SYSTEM_PERSONA},
        {"role": "user",   "content": prompt},
    ])


def generate_weather_rag_answer(
    query: str,
    weather_str: str,
    chunks: list[dict],
    crop: str = "general",
    history: list[dict] | None = None,
) -> str:
    history = history or []
    hist_str, _ = _fmt_history(history)
    prompt = WEATHER_RAG_TEMPLATE.format(
        weather_data=weather_str,
        context=_fmt_context(chunks),
        crop=crop,
        history=hist_str,
        query=query,
    )
    return _call([
        {"role": "system", "content": SYSTEM_PERSONA},
        {"role": "user",   "content": prompt},
    ])


def generate_mandi_rag_answer(
    query: str,
    mandi_str: str,
    chunks: list[dict],
    crop: str = "Rice",
    history: list[dict] | None = None,
) -> str:
    history = history or []
    hist_str, _ = _fmt_history(history)
    prompt = MANDI_RAG_TEMPLATE.format(
        mandi_data=mandi_str,
        context=_fmt_context(chunks),
        crop=crop,
        history=hist_str,
        query=query,
    )
    return _call([
        {"role": "system", "content": SYSTEM_PERSONA},
        {"role": "user",   "content": prompt},
    ])


def summarise_history(history: list[dict]) -> str:
    """Condense long conversation → short bullet summary for context-window management."""
    if len(history) < 8:
        return ""
    hist_text = "\n".join(
        f"{'Farmer' if m['role']=='user' else 'Advisor'}: {m['content'][:300]}"
        for m in history
    )
    return _call(
        [{"role": "user", "content": SUMMARY_TEMPLATE.format(history=hist_text)}],
        model=FAST_MODEL,
        max_tokens=300,
    )
