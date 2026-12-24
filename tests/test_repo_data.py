from pathlib import Path

from matrix.loader import load_dataset

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"

EXPECTED_METHOD_IDS = [
    "align-goal-before-building",
    "provide-project-context",
    "verify-inside-loop",
    "human-owns-direction",
    "parallelize-after-boundaries",
    "measure-outcomes-not-usage",
    "small-verifiable-increments",
    "encode-lessons-in-guardrails",
    "context-economy",
    "cross-model-review",
    "sample-multiple-and-select",
]

NEW_METHOD_IDS = EXPECTED_METHOD_IDS[6:]


def test_repo_data_validates():
    dataset = load_dataset(str(DATA_DIR))
    assert len(dataset.methods) == 11


def test_repo_method_ids_in_expected_order():
    dataset = load_dataset(str(DATA_DIR))
    assert [method.id for method in dataset.methods] == EXPECTED_METHOD_IDS


def test_repo_method_fields_nonempty_and_pairwise_distinct():
    dataset = load_dataset(str(DATA_DIR))
    problems = [method.problem for method in dataset.methods]
    methods = [method.method for method in dataset.methods]
    assert all(problems)
    assert all(methods)
    assert len(set(problems)) == len(problems)
    assert len(set(methods)) == len(methods)


def test_new_methods_have_at_least_two_distinct_sources():
    dataset = load_dataset(str(DATA_DIR))
    sources_by_method = {}
    for claim in dataset.claims:
        sources_by_method.setdefault(claim.method_id, set()).add(claim.source_id)
    for method_id in NEW_METHOD_IDS:
        assert len(sources_by_method.get(method_id, set())) >= 2, method_id
