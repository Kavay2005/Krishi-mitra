"""
search.py  —  FAISS semantic search using YOUR pre-built index files.

Files used (already in data/):
    data/icar_faiss.index          1266 vectors, dim=384
    data/icar_knowledge_base.json  State → Section → Crop → [records]
    data/icar_vector_map.json      vector_id → {state, section, crop, intent, page}

Embedding model MUST match what was used to build the index:
    paraphrase-multilingual-MiniLM-L12-v2  (dim=384)
"""

import os, json, pickle
import numpy as np
import faiss
from sentence_transformers import SentenceTransformer

BASE_DIR   = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
INDEX_PATH = os.path.join(BASE_DIR, "data", "icar_faiss.index")
KB_PATH    = os.path.join(BASE_DIR, "data", "icar_knowledge_base.json")
VM_PATH    = os.path.join(BASE_DIR, "data", "icar_vector_map.json")

# Must match the model used in ICAR_Superior_Pipeline
EMBED_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

# ── Lazy singletons ───────────────────────────────────────────────────────────
_model      = None
_index      = None
_kb         = None   # nested dict: state → section → crop → [records]
_vm         = None   # flat dict:   str(vector_id) → {state,section,crop,intent,page}


def _load():
    global _model, _index, _kb, _vm

    if _model is None:
        _model = SentenceTransformer(EMBED_MODEL)

    if _index is None:
        if not os.path.exists(INDEX_PATH):
            raise FileNotFoundError(
                f"FAISS index not found: {INDEX_PATH}\n"
                "Place icar_faiss.index in the data/ folder."
            )
        _index = faiss.read_index(INDEX_PATH)

    if _kb is None:
        with open(KB_PATH, "r", encoding="utf-8") as f:
            _kb = json.load(f)

    if _vm is None:
        with open(VM_PATH, "r", encoding="utf-8") as f:
            _vm = json.load(f)


# ── Core search ───────────────────────────────────────────────────────────────

def search(
    query: str,
    top_k: int = 6,
    state_filter: str | None = None,
    crop_filter:  str | None = None,
    intent_filter: str | None = None,
) -> list[dict]:
    """
    Semantic search over the ICAR FAISS index.

    Returns list of chunk dicts, each with:
        vector_id, content, page, state, section, crop, intent, language, score
    """
    _load()

    # Embed query
    q_vec = _model.encode([query], convert_to_numpy=True).astype("float32")

    # Fetch 4× candidates to survive post-filtering
    fetch_k = min(top_k * 4, _index.ntotal)
    distances, indices = _index.search(q_vec, fetch_k)

    results = []
    for dist, idx in zip(distances[0], indices[0]):
        if idx < 0 or idx >= _index.ntotal:
            continue

        vid  = str(idx)
        meta = _vm.get(vid, {})

        # ── Metadata filters ─────────────────────────────────────────────────
        if state_filter:
            if state_filter.lower() not in meta.get("state", "").lower():
                continue
        if crop_filter:
            if crop_filter.lower() not in meta.get("crop", "").lower():
                continue
        if intent_filter:
            if intent_filter.lower() != meta.get("intent", "").lower():
                continue

        # ── Retrieve content from nested KB ──────────────────────────────────
        state   = meta.get("state",   "Unknown")
        section = meta.get("section", "Unknown")
        crop    = meta.get("crop",    "General")

        content = ""
        try:
            records = _kb[state][section][crop]
            # Find the exact record with matching vector_id
            for rec in records:
                if str(rec.get("vector_id", "")) == vid:
                    content = rec.get("content", "")
                    break
            # Fallback: first record in this bucket
            if not content and records:
                content = records[0].get("content", "")
        except KeyError:
            content = f"[Page {meta.get('page','?')}] Content not found for vector {vid}."

        results.append({
            "vector_id": idx,
            "content":   content,
            "page":      meta.get("page",    1),
            "state":     state,
            "section":   section,
            "crop":      crop,
            "intent":    meta.get("intent",  "general"),
            "score":     float(dist),
        })

        if len(results) >= top_k:
            break

    return results


def search_with_context(
    query: str,
    top_k: int = 6,
    **filters,
) -> tuple[list[dict], str]:
    """
    Returns (chunks, formatted_context) ready to inject into an LLM prompt.
    """
    chunks = search(query, top_k=top_k, **filters)
    context = "\n\n".join(
        f"[Page {c['page']} | {c['state']} | {c['section']} | {c['crop']} | {c['intent']}]\n{c['content']}"
        for c in chunks
    )
    return chunks, context


# ── Browse helpers ─────────────────────────────────────────────────────────────

def list_states() -> list[str]:
    _load()
    return sorted(_kb.keys())


def browse(state: str, section: str = None, crop: str = None) -> dict | list | str:
    """Direct navigation without a vector query (for sidebar browser)."""
    _load()
    node = _kb.get(state)
    if not node:
        return f"State '{state}' not found."
    if section:
        node = node.get(section)
        if not node:
            return f"Section '{section}' not found under {state}."
    if crop:
        node = node.get(crop)
        if not node:
            return f"Crop '{crop}' not found under {state} → {section}."
    return node
