"""Score the built-in root-cause engine on every RCAEval case, offline and read-only.

Each case becomes the product's incident context (``rcaeval_llm.case_context``). The engine
ranks the changed services; the rank of the true root gives AC@k. The same contexts are also
ranked by single parts of the rule (ablations), and a random ranking is reported as its
expected value. Nothing is tuned on these cases and nothing leaves the machine.
"""

from __future__ import annotations

import random
import zipfile
from collections import defaultdict

from sentinel.incidents.root_cause_engine import _strength, rank_services

from .rcaeval import _list_cases
from .rcaeval_llm import case_context, case_label, case_minutes, subset_max_bytes

SCORER_VERSION = "rcaeval-engine-score.v1"
K_VALUES = (1, 3, 5)
BOOTSTRAP_SAMPLES = 2000
BOOTSTRAP_SEED = 20261211


def _per_service(context: dict) -> dict[str, list[dict]]:
    deviations: dict[str, list[dict]] = defaultdict(list)
    for row in context["decisions"]:
        deviations[row["service"]].extend(row["deviations"])
    return deviations


def rankings(context: dict | None) -> dict[str, list[str]]:
    """The engine's ranking and one ranking per single part of the rule."""

    if context is None:
        return {name: [] for name in ORDERINGS}
    onset = context["onset_minutes"]
    deviations = _per_service(context)
    return {name: order(onset, deviations) for name, order in ORDERINGS.items()}


ORDERINGS = {
    "engine": rank_services,
    "earliest_only": lambda onset, deviations: sorted(onset, key=lambda service: (onset[service], service)),
    "largest_change_only": lambda onset, deviations: sorted(
        onset, key=lambda service: (-_strength(deviations.get(service))[0], service)),
    "robust_score_only": lambda onset, deviations: sorted(
        onset, key=lambda service: (-_strength(deviations.get(service))[1], service)),
}


def rank_of(root: str, ranking: list[str]) -> int | None:
    """1-based rank of the true root, or None when it is not ranked at all (a miss at every k)."""

    return ranking.index(root) + 1 if root in ranking else None


def score_case(archive: zipfile.ZipFile, name: str, subset: str) -> dict:
    root, fault = case_label(name)
    minutes = case_minutes(archive, name, subset_max_bytes(subset))
    ranked = rankings(case_context(minutes))
    return {
        "case": name.rsplit("/", 1)[0], "root": root, "fault": fault,
        # Every service with metrics is a candidate for the random baseline.
        "services": len(minutes),
        "ranks": {method: rank_of(root, ranking) for method, ranking in ranked.items()},
    }


def score_archive(archive: zipfile.ZipFile, subset: str) -> list[dict]:
    """Every case of the subset, in a fixed order; no sampling."""

    return [score_case(archive, name, subset) for name, _root, _repeat in _list_cases(archive, subset)]


def accuracy_at(ranks: list[int | None], k: int) -> float:
    return sum(1 for rank in ranks if rank is not None and rank <= k) / len(ranks) if ranks else 0.0


def avg_at_5(ranks: list[int | None]) -> float:
    return sum(accuracy_at(ranks, k) for k in range(1, 6)) / 5


def random_accuracy_at(cases: list[dict], k: int) -> float:
    """Expected AC@k of a uniformly random ranking of the case's services."""

    return sum(min(k, case["services"]) / case["services"] for case in cases if case["services"]) / len(cases) if cases else 0.0


def bootstrap_interval(ranks: list[int | None], statistic, samples: int = BOOTSTRAP_SAMPLES,
                       seed: int = BOOTSTRAP_SEED) -> tuple[float, float]:
    """95% percentile interval over cases, with a fixed seed so the report is repeatable."""

    if not ranks:
        return (0.0, 0.0)
    generator = random.Random(seed)
    values = sorted(
        statistic([ranks[generator.randrange(len(ranks))] for _ in ranks]) for _ in range(samples)
    )
    return (values[int(0.025 * (samples - 1))], values[int(0.975 * (samples - 1))])


def summarize(cases: list[dict]) -> dict:
    """AC@k with intervals per method, Avg@5, the random baseline and AC@1 by fault type."""

    methods = {}
    for method in ORDERINGS:
        ranks = [case["ranks"][method] for case in cases]
        methods[method] = {
            **{f"ac@{k}": accuracy_at(ranks, k) for k in K_VALUES},
            **{f"ac@{k}_ci": bootstrap_interval(ranks, lambda sample, k=k: accuracy_at(sample, k)) for k in (1, 3)},
            "avg@5": avg_at_5(ranks),
        }
    methods["random_expected"] = {f"ac@{k}": random_accuracy_at(cases, k) for k in K_VALUES}
    by_fault: dict[str, list[int | None]] = defaultdict(list)
    for case in cases:
        by_fault[case["fault"]].append(case["ranks"]["engine"])
    return {
        "scorer_version": SCORER_VERSION, "cases": len(cases),
        "unranked": sum(1 for case in cases if case["ranks"]["engine"] is None),
        "methods": methods,
        "engine_ac@1_by_fault": {fault: {"cases": len(ranks), "ac@1": accuracy_at(ranks, 1)} for fault, ranks in sorted(by_fault.items())},
    }
