# SD-WAN RFP Assistant

A retrieval-augmented generation (RAG) assistant that drafts answers to Cisco Catalyst SD-WAN RFP questions from 560+ pages of public Cisco documentation, with a source citation for every claim.

**Live demo:** [link]  ·  **Author:** Viktor Kocák, [LinkedIn](https://www.linkedin.com/in/viktor-kocak-74327467/)

## Why

Pre-sales engineers spend hours finding the right paragraph in design guides and datasheets to answer RFP questions. This assistant finds the relevant passages in seconds and drafts an answer a solutions engineer can review, instead of writing from scratch. Every sentence is cited, and questions the documents do not cover are refused rather than guessed.

## How it works

1. **Ingest** (`ingest.py`): PDFs are split into overlapping 1,200-character chunks, embedded locally with `BAAI/bge-small-en-v1.5` (fastembed, no API cost), and stored as a normalised NumPy matrix.
2. **Retrieve** (`rag.search`): the question is embedded and compared with every chunk by cosine similarity; the top 5 chunks are kept.
3. **Generate** (`rag.answer`): Gemini Flash-Lite (`gemini-3.5-flash-lite`) writes the answer using only those chunks, citing them as [1]–[5].
4. **Evaluate** (`evaluate.py`): 20 RFP questions, including 2 deliberately out of scope, are run and graded by hand.

A NumPy matrix is enough for a few thousand chunks and keeps the design transparent. At enterprise scale the same design moves to a managed vector database (for example Vertex AI Vector Search).

## Results

| Verdict | Questions |
| --- | --- |
| Correct | 14 |
| Partly correct | 4 |
| Wrong | 0 |
| Correctly refused (out of scope: pricing, MDM) | 2 / 2 |

Weakest areas: high availability and large-scale rollout questions, where retrieval did not surface the most relevant pages. Similarity scores alone do not separate in-scope from out-of-scope questions (0.60–0.68 vs 0.65–0.82); refusals rely on the grounding instructions in the prompt.

## Knowledge base

Public documents (not included in this repository; download them into `data/`):

- Cisco Catalyst SD-WAN Design Guide (`cisco-sdwan-design-guide.pdf`) [URL]
- Cisco Catalyst SD-WAN Getting Started Guide, IOS XE (`sdwan-xe-gs-book.pdf`) [URL]

## Run it locally

```
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt
copy .env.example .env          # then put your Gemini API key in .env
python ingest.py
streamlit run app.py
```

## Limitations and next steps

- Answers are only as current as the documents in `data/`.
- Scanned PDFs without a text layer are skipped.
- Next: hybrid keyword + vector search, re-ranking, and answering a whole RFP spreadsheet in one run.
