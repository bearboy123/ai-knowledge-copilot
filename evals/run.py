"""Run the golden evaluation set against the RAG pipeline.

Fake providers are the default and run offline. Usage (from 07-ai-knowledge-copilot):

    python evals/run.py
"""

import argparse
import asyncio
import json
import sys
from dataclasses import dataclass
from pathlib import Path

from copilot.embeddings.fake import FakeEmbedder
from copilot.ingest.pipeline import ingest_folder
from copilot.llm.fake import FakeLLM
from copilot.rag.pipeline import AnswerDependencies, answer
from copilot.retrieval.hybrid import retrieve
from copilot.store.local import LocalJsonStore

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = ROOT / "evals" / "golden.json"
CORPUS = ROOT / "corpus"
TOP_K = 4
HIT_GATE = 0.75
REFUSAL_GATE = 1.0


@dataclass(frozen=True, slots=True)
class Row:
    question: str
    expect_refusal: bool
    hit: bool
    cited: bool
    refused: bool


@dataclass(frozen=True, slots=True)
class Report:
    rows: list[Row]

    @property
    def hit_at_4(self) -> float:
        return _rate([row.hit for row in self.rows if not row.expect_refusal])

    @property
    def citation_accuracy(self) -> float:
        return _rate([row.cited for row in self.rows if not row.expect_refusal])

    @property
    def refusal_accuracy(self) -> float:
        return _rate([row.refused for row in self.rows if row.expect_refusal])


async def run_evals(golden_path: Path, corpus: Path) -> Report:
    items = json.loads(golden_path.read_text(encoding="utf-8"))
    embedder = FakeEmbedder()
    store = LocalJsonStore(ROOT / "data" / "eval-index.json")  # in memory; never saved
    await ingest_folder(corpus, embedder, store)
    deps = AnswerDependencies(embedder=embedder, store=store, llm=FakeLLM(), top_k=TOP_K)

    rows = []
    for item in items:
        question = item["question"]
        expected = set(item.get("expected_paths", []))
        hits = await retrieve(question, embedder, store, TOP_K)
        result = await answer(question, deps)
        cited_paths = {citation["path"] for citation in result.citations}
        rows.append(
            Row(
                question=question,
                expect_refusal=bool(item.get("expect_refusal", False)),
                hit=bool(expected & {hit.chunk.path for hit in hits}),
                cited=bool(expected & cited_paths),
                refused=not result.grounded,
            )
        )
    return Report(rows=rows)


def format_report(report: Report) -> str:
    lines = [
        "| Question | Type | hit@4 | cited | refused |",
        "|---|---|---|---|---|",
    ]
    for row in report.rows:
        if row.expect_refusal:
            lines.append(f"| {row.question} | off-topic | - | - | {_mark(row.refused)} |")
        else:
            lines.append(f"| {row.question} | answerable | {_mark(row.hit)} | {_mark(row.cited)} | - |")
    lines += [
        "",
        f"hit@4: {report.hit_at_4:.2f} (gate >= {HIT_GATE})",
        f"citation accuracy: {report.citation_accuracy:.2f}",
        f"refusal accuracy: {report.refusal_accuracy:.2f} (gate == {REFUSAL_GATE})",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the golden eval set.")
    parser.add_argument("--provider", choices=["fake", "azure"], default="fake")
    args = parser.parse_args()
    if args.provider == "azure":
        parser.error("azure providers are added in P6-T1; run with the default fake provider")

    report = asyncio.run(run_evals(GOLDEN, CORPUS))
    print(format_report(report))
    passed = report.hit_at_4 >= HIT_GATE and report.refusal_accuracy == REFUSAL_GATE
    return 0 if passed else 1


def _rate(values: list[bool]) -> float:
    return sum(values) / len(values) if values else 0.0


def _mark(value: bool) -> str:
    return "yes" if value else "no"


if __name__ == "__main__":
    sys.exit(main())
