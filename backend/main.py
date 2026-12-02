"""
main.py  —  Orchestration pipeline.

run(query, history)  →  (answer, route, metadata)

Routes:
    rag          ICAR PDF Q&A via FAISS + Groq
    weather      Live OpenWeatherMap only
    mandi        Agmarknet mandi prices only
    weather+rag  Weather data + ICAR crop context → LLM synthesis
    mandi+rag    Mandi prices + ICAR crop context → LLM synthesis
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from backend.router import route, extract_city, extract_commodity, extract_state
from backend.rag.search import search_with_context
from backend.llm import (
    generate_rag_answer,
    generate_weather_rag_answer,
    generate_mandi_rag_answer,
    summarise_history,
)
from backend.apis.api_clients import (
    get_weather, format_weather, get_agri_weather_advisory,
    get_mandi, format_mandi,
)


def run(
    query: str,
    history: list[dict] | None = None,
    state_hint: str | None = None,
    crop_hint:  str | None = None,
) -> tuple[str, str, dict]:
    """
    Parameters
    ----------
    query       : Farmer's question (any language)
    history     : List of {"role": "user"|"assistant", "content": "..."} dicts
    state_hint  : Optional state filter from UI sidebar
    crop_hint   : Optional crop filter from UI sidebar

    Returns
    -------
    (answer_text, route_taken, metadata)
    metadata keys: route, city, commodity, state, chunks_used,
                   source_chunks, weather, mandi
    """
    history = history or []

    # ── Auto-summarise very long sessions to fit context window ───────────────
    if len(history) > 18:
        summary = summarise_history(history)
        if summary:
            history = (
                [{"role": "assistant", "content": f"[Session summary]\n{summary}"}]
                + history[-6:]
            )

    # ── Classify query ────────────────────────────────────────────────────────
    decision = route(query)

    # ── Extract entities ──────────────────────────────────────────────────────
    city      = extract_city(query)
    commodity = extract_commodity(query)
    state     = extract_state(query) or state_hint   # sidebar filter overrides

    # Apply sidebar crop hint if router didn't detect one
    effective_crop = commodity if commodity != "Rice" else (crop_hint or "Rice")

    meta: dict = {
        "route":        decision,
        "city":         city,
        "commodity":    commodity,
        "state":        state,
        "chunks_used":  0,
        "source_chunks": [],
    }

    # ══════════════════════════════════════════════════════════════════════════
    # ROUTE: weather only
    # ══════════════════════════════════════════════════════════════════════════
    if decision == "weather":
        w      = get_weather(city)
        answer = format_weather(w)
        meta["weather"] = w
        return answer, "weather", meta

    # ══════════════════════════════════════════════════════════════════════════
    # ROUTE: mandi only
    # ══════════════════════════════════════════════════════════════════════════
    if decision == "mandi":
        m      = get_mandi(commodity, state=state or "")
        answer = format_mandi(m)
        meta["mandi"] = m
        return answer, "mandi", meta

    # ══════════════════════════════════════════════════════════════════════════
    # ROUTE: weather + RAG  (weather query that also mentions a crop)
    # ══════════════════════════════════════════════════════════════════════════
    if decision == "weather+rag":
        w           = get_weather(city)
        weather_str = format_weather(w) + get_agri_weather_advisory(w, crop=effective_crop)
        meta["weather"] = w

        chunks, _ = search_with_context(
            query, top_k=5,
            state_filter=state,
            crop_filter=effective_crop if effective_crop != "Rice" else None,
        )
        meta["chunks_used"]  = len(chunks)
        meta["source_chunks"] = chunks

        if not chunks:
            return weather_str, "weather+rag", meta

        answer = generate_weather_rag_answer(
            query=query,
            weather_str=weather_str,
            chunks=chunks,
            crop=effective_crop,
            history=history,
        )
        return answer, "weather+rag", meta

    # ══════════════════════════════════════════════════════════════════════════
    # ROUTE: mandi + RAG  (price query that also asks about cultivation)
    # ══════════════════════════════════════════════════════════════════════════
    if decision == "mandi+rag":
        m         = get_mandi(commodity, state=state or "")
        mandi_str = format_mandi(m)
        meta["mandi"] = m

        chunks, _ = search_with_context(
            query, top_k=5,
            state_filter=state,
            crop_filter=effective_crop if effective_crop != "Rice" else None,
        )
        meta["chunks_used"]   = len(chunks)
        meta["source_chunks"] = chunks

        if not chunks:
            return mandi_str, "mandi+rag", meta

        answer = generate_mandi_rag_answer(
            query=query,
            mandi_str=mandi_str,
            chunks=chunks,
            crop=effective_crop,
            history=history,
        )
        return answer, "mandi+rag", meta

    # ══════════════════════════════════════════════════════════════════════════
    # ROUTE: pure RAG  (ICAR PDF Q&A)
    # ══════════════════════════════════════════════════════════════════════════
    chunks, _ = search_with_context(
        query, top_k=6,
        state_filter=state,
        crop_filter=crop_hint or None,
    )
    meta["chunks_used"]   = len(chunks)
    meta["source_chunks"] = chunks

    if not chunks:
        return (
            "📭 No relevant content found in the ICAR advisory for your query.\n\n"
            "Try rephrasing — mention a specific **crop**, **state**, or **practice** "
            "(e.g., irrigation, fertilizer, pest management).",
            "rag",
            meta,
        )

    answer = generate_rag_answer(query, chunks, history=history)
    return answer, "rag", meta


# ── CLI runner ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("\n🌾 Krishi Mitra — CLI Mode")
    print("Type 'exit' to quit\n")
    chat_history: list[dict] = []

    while True:
        q = input("You: ").strip()
        if not q:
            continue
        if q.lower() in ("exit", "quit", "bye"):
            break

        answer, route_taken, meta = run(q, history=chat_history)
        chat_history.append({"role": "user",      "content": q})
        chat_history.append({"role": "assistant",  "content": answer})

        print(f"\n[{route_taken.upper()}] chunks={meta.get('chunks_used',0)}")
        print(answer)
        print()
