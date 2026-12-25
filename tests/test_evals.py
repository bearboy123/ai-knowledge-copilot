import importlib.util
import json
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "evals" / "golden.json"


def load_run_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("evals_run", ROOT / "evals" / "run.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_golden_set_has_16_answerable_and_4_off_topic_items() -> None:
    items = json.loads(GOLDEN.read_text(encoding="utf-8"))

    answerable = [item for item in items if not item.get("expect_refusal")]
    off_topic = [item for item in items if item.get("expect_refusal") is True]
    assert len(items) == 20
    assert len(answerable) == 16
    assert len(off_topic) == 4
    corpus_paths = {path.name for path in (ROOT / "corpus").glob("*.md")}
    for item in answerable:
        assert item["expected_paths"], item["question"]
        assert set(item["expected_paths"]) <= corpus_paths, item["question"]


async def test_fake_mode_meets_quality_gates() -> None:
    run = load_run_module()

    report = await run.run_evals(GOLDEN, ROOT / "corpus")

    assert report.hit_at_4 >= 0.75
    assert report.refusal_accuracy == 1.0
