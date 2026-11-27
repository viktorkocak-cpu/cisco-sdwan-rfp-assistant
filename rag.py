"""
Core RAG logic for the SD-WAN RFP Assistant.

Pipeline:
  1. load_pdfs()     - read every PDF in data/ page by page
  2. chunk_pages()   - cut the text into overlapping chunks
  3. embed()         - turn each chunk into a vector (local embedding model, no API)
  4. build_index()   - save vectors + chunk metadata into index/
  5. search()        - find the chunks most similar to a question
  6. answer()        - ask Gemini to write an RFP answer from those chunks only
"""

import json
import os
import time
from pathlib import Path

import numpy as np
from dotenv import load_dotenv
from fastembed import TextEmbedding
from google import genai
from google.genai import types
from pypdf import PdfReader

load_dotenv()

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
INDEX_DIR = BASE_DIR / "index"
VECTORS_FILE = INDEX_DIR / "vectors.npy"
CHUNKS_FILE = INDEX_DIR / "chunks.json"

# Model names can be changed in .env without touching the code.
CHAT_MODEL = os.getenv("CHAT_MODEL", "gemini-3.8-flash")
EMBED_MODEL = os.getenv("EMBED_MODEL", "BAAI/bge-small-en-v1.5")

CHUNK_SIZE = 1200      # characters per chunk
CHUNK_OVERLAP = 200    # characters shared by neighbouring chunks
MIN_CHUNK = 100        # skip tiny leftovers
EMBED_BATCH = 100      # chunks embedded per progress step


# ---------- 1. Gemini client ----------

def get_client(api_key: str | None = None) -> genai.Client:
    key = api_key or os.getenv("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY is missing. Put it into the .env file.")
    return genai.Client(api_key=key)


# ---------- 2. Load and chunk documents ----------

def load_pdfs(data_dir: Path = DATA_DIR) -> list[dict]:
    """Return one record per PDF page: source file, page number, text."""
    pages = []
    pdfs = sorted(data_dir.glob("*.pdf"))
    if not pdfs:
        raise RuntimeError(f"No PDF files found in {data_dir}")
    for pdf in pdfs:
        reader = PdfReader(pdf)
        for number, page in enumerate(reader.pages, start=1):
            text = " ".join((page.extract_text() or "").split())
            if text:
                pages.append({"source": pdf.name, "page": number, "text": text})
    return pages


def chunk_pages(pages: list[dict]) -> list[dict]:
    """Cut each page into overlapping chunks so no idea is split in half."""
    chunks = []
    step = CHUNK_SIZE - CHUNK_OVERLAP
    for page in pages:
        text = page["text"]
        for start in range(0, len(text), step):
            piece = text[start:start + CHUNK_SIZE]
            if len(piece) >= MIN_CHUNK:
                chunks.append({"source": page["source"], "page": page["page"], "text": piece})
    return chunks


# ---------- 3. Embeddings ----------
# Embeddings run locally on your CPU (fastembed + a small open model), so there is
# no API quota and no cost. The model (~70 MB) downloads automatically the first time.
# Only the final answer is written by Gemini.

_embedder = None


def get_embedder() -> TextEmbedding:
    global _embedder
    if _embedder is None:
        _embedder = TextEmbedding(EMBED_MODEL)
    return _embedder


def embed(texts: list[str], kind: str) -> np.ndarray:
    """Turn texts into unit-length vectors. kind = "passage" for documents, "query" for questions."""
    model = get_embedder()
    if kind == "query":
        vectors = list(model.query_embed(texts))
    else:
        vectors = []
        for i in range(0, len(texts), EMBED_BATCH):
            vectors.extend(model.passage_embed(texts[i:i + EMBED_BATCH]))
            print(f"  embedded {min(i + EMBED_BATCH, len(texts))}/{len(texts)} chunks")
    array = np.array(vectors, dtype=np.float32)
    array /= np.linalg.norm(array, axis=1, keepdims=True)  # so dot product = cosine similarity
    return array


# ---------- 4. Build and load the index ----------

def build_index() -> int:
    pages = load_pdfs()
    chunks = chunk_pages(pages)
    print(f"Loaded {len(pages)} pages, created {len(chunks)} chunks.")
    vectors = embed([c["text"] for c in chunks], "passage")
    INDEX_DIR.mkdir(exist_ok=True)
    np.save(VECTORS_FILE, vectors)
    CHUNKS_FILE.write_text(json.dumps(chunks, ensure_ascii=False, indent=1), encoding="utf-8")
    return len(chunks)


def load_index() -> tuple[np.ndarray, list[dict]]:
    if not VECTORS_FILE.exists() or not CHUNKS_FILE.exists():
        raise RuntimeError("Index not found. Run: python ingest.py")
    vectors = np.load(VECTORS_FILE)
    chunks = json.loads(CHUNKS_FILE.read_text(encoding="utf-8"))
    return vectors, chunks


# ---------- 5. Retrieval ----------

def search(question: str, vectors: np.ndarray, chunks: list[dict], k: int = 5) -> list[dict]:
    """Return the k chunks most similar to the question, with their similarity score."""
    query = embed([question], "query")[0]
    scores = vectors @ query
    best = np.argsort(-scores)[:k]
    return [{**chunks[i], "score": float(scores[i])} for i in best]


# ---------- 6. Generation ----------

PROMPT = """You are a senior pre-sales solutions engineer answering an RFP question about SD-WAN.

Rules:
- Use ONLY the numbered sources below. Do not use outside knowledge.
- Cite every factual sentence with its source number, e.g. [1] or [2][3].
- If the sources do not answer the question, reply exactly:
  "Not covered in the provided documentation." and say what is missing.
- Write in a clear, confident RFP style: a direct answer first, then supporting detail.
- Keep it under 200 words.

Sources:
{sources}

RFP question: {question}

Answer:"""


def answer(client, question: str, hits: list[dict]) -> str:
    sources = "\n\n".join(
        f"[{n}] ({h['source']}, page {h['page']})\n{h['text']}" for n, h in enumerate(hits, start=1)
    )
    for attempt in range(4):
        try:
            response = client.models.generate_content(
                model=CHAT_MODEL,
                contents=PROMPT.format(sources=sources, question=question),
            )
            return response.text
        except Exception as error:
            message = str(error)
            # Worth waiting for: per-minute rate limit (429) or a temporarily overloaded model (503).
            temporary = ("429" in message or "503" in message) and "per day" not in message.lower()
            if not temporary or attempt == 3:
                raise RuntimeError(f"Gemini API refused the request: {message[:400]}") from error
            wait = 20 * (attempt + 1)
            print(f"  Gemini busy or rate-limited, waiting {wait} s...")
            time.sleep(wait)


def ask(client, question: str, vectors, chunks, k: int = 5) -> tuple[str, list[dict]]:
    hits = search(question, vectors, chunks, k)
    return answer(client, question, hits), hits
