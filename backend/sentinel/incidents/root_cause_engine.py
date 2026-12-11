"""Deterministic root-service rule shared by correlation, analysis and the benchmarks.

The root is the service whose own signals changed meaningfully first; among services with
the same onset, the one whose metric rose most against its normal, then the strongest robust
score, then the name for a stable tie-break. No LLM is involved.
"""

from __future__ import annotations

ENGINE_VERSION = "root-cause-engine.v1"
ROOT_RULE = "earliest_meaningful_deviation"
ROOT_MEMBER_LIMIT = 40


def choose_root(onset: dict, deviations: dict[str, list[dict]]) -> str | None:
    """Root service from each service's onset and its deviations; ``None`` without an onset."""

    if not onset:
        return None
    first = min(onset.values())
    earliest = sorted(service for service, start in onset.items() if start == first)

    def strength(service):
        rows = deviations.get(service) or [{}]
        return (
            max((row.get("change") or 0) for row in rows),
            max(abs(row.get("score") or 0) for row in rows),
        )

    return max(earliest, key=strength)


def incident_root(incident) -> tuple[str | None, list[str]]:
    """Root service of a stored incident and the decision IDs that set its onset.

    Only deviations measured against enough normal history count; a member without them
    gives no onset. Returns ``(None, [])`` when no member has a meaningful deviation.
    """

    from .analysis import _service_baselines, metric_deviations

    memberships = list(
        incident.memberships.select_related("decision__feature")
        .order_by("decision__feature__window_start", "decision_id")[:ROOT_MEMBER_LIMIT]
    )
    baselines = _service_baselines(incident, [membership.decision.feature for membership in memberships])
    onset: dict = {}
    deviations: dict[str, list[dict]] = {}
    evidence: dict[str, list[str]] = {}
    for membership in memberships:
        decision = membership.decision
        feature = decision.feature
        rows = [
            row for row in metric_deviations(feature, baselines[(feature.service, feature.schema_version)])
            if row["normal"] is not None
        ]
        if not rows:
            continue
        start = feature.window_start
        if decision.service not in onset or start < onset[decision.service]:
            onset[decision.service] = start
            evidence[decision.service] = []
        deviations.setdefault(decision.service, []).extend(rows)
        if start == onset[decision.service]:
            evidence[decision.service].append(str(decision.pk))
    root = choose_root(onset, deviations)
    return root, evidence.get(root, []) if root else []
