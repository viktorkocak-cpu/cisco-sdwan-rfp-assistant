"""Web interface for the SD-WAN RFP Assistant.

    streamlit run app.py
"""

import os
from pathlib import Path

import streamlit as st

from rag import ask, get_client, load_index

st.set_page_config(page_title="SD-WAN RFP Assistant", layout="centered")


def api_key() -> str | None:
    # Locally the key comes from .env; on Streamlit Cloud from the app's Secrets.
    try:
        return st.secrets["GEMINI_API_KEY"]
    except Exception:
        return os.getenv("GEMINI_API_KEY")


@st.cache_resource
def setup():
    return get_client(api_key()), *load_index()


st.title("SD-WAN RFP Assistant")
st.caption(
    "Answers SD-WAN RFP questions from public vendor documentation, with a citation for every claim. "
    "Built with retrieval-augmented generation (Gemini + vector search)."
)

try:
    client, vectors, chunks = setup()
except Exception as error:
    st.error(f"Setup failed: {error}")
    st.stop()

examples = [
    line.strip() for line in Path("questions.txt").read_text(encoding="utf-8").splitlines()
    if line.strip() and not line.startswith("#")
][:8]

with st.sidebar:
    st.subheader("Knowledge base")
    st.write(f"{len({c['source'] for c in chunks})} documents, {len(chunks)} chunks")
    for name in sorted({c["source"] for c in chunks}):
        st.write(f"- {name}")
    k = st.slider("Sources per answer", 3, 10, 5)

choice = st.selectbox("Pick an example question or write your own", ["(write your own)"] + examples)
question = st.text_area("RFP question", value="" if choice == "(write your own)" else choice, height=100)

if st.button("Answer", type="primary", disabled=not question.strip()):
    with st.spinner("Searching the documentation..."):
        text, hits = ask(client, question.strip(), vectors, chunks, k)
    st.markdown(text)
    st.subheader("Sources")
    for n, hit in enumerate(hits, start=1):
        with st.expander(f"[{n}] {hit['source']}, page {hit['page']} (similarity {hit['score']:.2f})"):
            st.write(hit["text"])
