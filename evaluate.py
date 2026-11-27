"""Run every question in questions.txt through the assistant and save the answers to results.md.

    python evaluate.py

Read results.md and mark each answer: correct / partly correct / wrong / correctly refused.
That table is your evidence of quality for the README and for interviews.
"""

import time
from pathlib import Path

from rag import ask, get_client, load_index

if __name__ == "__main__":
    client = get_client()
    vectors, chunks = load_index()
    questions = [
        line.strip() for line in Path("questions.txt").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    ]
    lines = ["# Evaluation results\n"]
    for n, question in enumerate(questions, start=1):
        print(f"[{n}/{len(questions)}] {question}")
        text, hits = ask(client, question, vectors, chunks)
        sources = ", ".join(f"{h['source']} p.{h['page']} ({h['score']:.2f})" for h in hits)
        lines += [f"## {n}. {question}\n", text.strip() + "\n", f"*Sources: {sources}*\n",
                  "**Verdict:** _correct / partly / wrong / correctly refused_\n"]
        time.sleep(4)  # stay inside the free tier rate limit
    Path("results.md").write_text("\n".join(lines), encoding="utf-8")
    print("Saved to results.md")
