from __future__ import annotations

import unittest

from temporal_analysis.mutation import (
    FrozenCoverage,
    MutationContractError,
    MutationOpportunity,
    MutationTargetSelectionError,
    OperatorCatalog,
    OperatorFamily,
    ScopeFileSets,
    select_mutation_target,
    validate_mutation_opportunities,
)


SHA = "a" * 40


def catalog() -> OperatorCatalog:
    return OperatorCatalog(
        tool="pit",
        tool_version="1.0.0",
        evidence_path="raw/operators.json",
        families=(
            OperatorFamily("CONDITIONALS", ("NEGATE_CONDITIONALS",)),
            OperatorFamily("MATH", ("MATH", "INCREMENTS")),
            OperatorFamily("VOID", ("VOID_METHOD_CALLS",)),
        ),
    )


def opportunity(
    source_path: str,
    line_number: int,
    family: str,
    operator: str,
    key: str,
    *,
    covered: bool = True,
) -> MutationOpportunity:
    return MutationOpportunity(
        source_path=source_path,
        line_number=line_number,
        operator_family=family,
        operator_native=operator,
        native_mutant_key=key,
        covered_by_baseline=covered,
        evidence_path=f"raw/{key}.json",
    )


def scopes() -> ScopeFileSets:
    return ScopeFileSets(
        {
            "full": (
                "src/Ancient.java",
                "src/FullOnly.java",
                "src/RecentA.java",
                "src/RecentB.java",
                "src/Six.java",
                "src/Twelve.java",
            ),
            "3": ("src/RecentA.java", "src/RecentB.java"),
            "6": ("src/RecentA.java", "src/RecentB.java", "src/Six.java"),
            "9": ("src/RecentA.java", "src/RecentB.java", "src/Six.java"),
            "12": (
                "src/RecentA.java",
                "src/RecentB.java",
                "src/Six.java",
                "src/Twelve.java",
            ),
        }
    )


def coverage() -> FrozenCoverage:
    return FrozenCoverage(
        {
            "src/Ancient.java": (1,),
            "src/FullOnly.java": (2,),
            "src/RecentA.java": (3,),
            "src/RecentB.java": (4,),
            "src/Six.java": (5,),
            "src/Twelve.java": (6,),
        }
    )


class MutationTargetTests(unittest.TestCase):
    def test_selection_covers_overlapping_families_with_lexical_ties_and_full_group(self) -> None:
        opportunities = (
            opportunity("src/RecentB.java", 4, "MATH", "MATH", "recent-b"),
            opportunity("src/RecentA.java", 3, "MATH", "INCREMENTS", "recent-a"),
            opportunity("src/FullOnly.java", 2, "CONDITIONALS", "NEGATE_CONDITIONALS", "full"),
            opportunity("src/Six.java", 5, "VOID", "VOID_METHOD_CALLS", "six"),
            opportunity("src/RecentA.java", 3, "CONDITIONALS", "NEGATE_CONDITIONALS", "overlap"),
        )

        target = select_mutation_target(
            catalog(), opportunities, coverage(), scopes(), language="java", anchor_sha=SHA
        )

        self.assertEqual(
            target.source_paths,
            ("src/FullOnly.java", "src/RecentA.java", "src/Six.java"),
        )
        self.assertEqual(target.effective_paths("3", scopes()), ("src/RecentA.java",))
        self.assertEqual(target.effective_paths("full", scopes()), target.source_paths)

    def test_catalog_retains_family_without_a_covered_opportunity(self) -> None:
        document = catalog().document((
            opportunity("src/RecentA.java", 3, "MATH", "MATH", "math"),
            opportunity(
                "src/RecentB.java",
                4,
                "CONDITIONALS",
                "NEGATE_CONDITIONALS",
                "conditional",
                covered=False,
            ),
        ))

        families = {family["native_name"]: family for family in document["families"]}
        self.assertNotIn("status", families["MATH"])
        self.assertEqual(families["CONDITIONALS"]["status"], "not-applicable")
        self.assertEqual(families["VOID"]["status"], "not-applicable")

    def test_selection_rejects_missing_recent_or_old_covered_file(self) -> None:
        missing_recent = (opportunity("src/FullOnly.java", 2, "MATH", "MATH", "full"),)
        missing_old = (opportunity("src/RecentA.java", 3, "MATH", "MATH", "recent"),)

        with self.assertRaisesRegex(MutationTargetSelectionError, "3-month"):
            select_mutation_target(catalog(), missing_recent, coverage(), scopes())
        with self.assertRaisesRegex(MutationTargetSelectionError, "outside"):
            select_mutation_target(catalog(), missing_old, coverage(), scopes())

    def test_duplicate_identity_is_rejected_without_using_status_or_window(self) -> None:
        duplicate = (
            opportunity("src/RecentA.java", 3, "MATH", "MATH", "same"),
            opportunity("src/RecentA.java", 3, "MATH", "MATH", "same"),
        )

        with self.assertRaisesRegex(MutationContractError, "duplicate mutation identity"):
            validate_mutation_opportunities(catalog(), duplicate, language="java", anchor_sha=SHA)

    def test_frozen_coverage_must_match_native_opportunity_flag(self) -> None:
        inconsistent = (opportunity("src/RecentA.java", 3, "MATH", "MATH", "wrong", covered=False),)

        with self.assertRaisesRegex(MutationContractError, "disagrees with frozen coverage"):
            select_mutation_target(catalog(), inconsistent, coverage(), scopes())


if __name__ == "__main__":
    unittest.main()
