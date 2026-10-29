"""One fixed policy for new automatic collections; no per-project thresholds."""

POLICY_ID = "automatic-decisions-v1"
CONSENSUS_POLICY = "conclusive-consensus-v1"


def policy_document() -> dict[str, object]:
    """Keep the policy itself in each attempt's reproducible evidence."""
    return {
        "schema_version": 1,
        "id": POLICY_ID,
        "collection": ["individual-screening-link", "frozen-baseline", "native-qualification"],
        "acceptance": ["collection-authorization", "complete-native-evidence", "official-consensus"],
        "consensus": CONSENSUS_POLICY,
        "limitations": [
            "No minimum mutation score or maximum conflict/inconclusive rate.",
            "Conclusive consensus does not require strict status stability.",
            "Archiving failures do not change scientific acceptance.",
        ],
    }
