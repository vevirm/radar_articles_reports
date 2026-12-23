import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "eu_strategic_publications_scanner.py"
SPEC = importlib.util.spec_from_file_location("eu_scanner", SCRIPT)
SCANNER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SCANNER)


class PriorityScoringTests(unittest.TestCase):
    def test_substantive_scope_match_scores_above_generic_news(self):
        strong = SCANNER.score_candidate(
            "Strategic foresight for European research and technology capability",
            "This assessment uses scenario analysis and empirical evidence to examine EU global positioning, critical technology dependencies and international research partnerships.",
            "European Commission",
            "report",
        )[0]
        weak = SCANNER.score_candidate(
            "Daily institutional news bulletin",
            "A press release announcing an upcoming public event.",
            "European Commission",
            "news",
        )[0]
        self.assertGreater(strong, weak)

    def test_publisher_alone_does_not_make_keep(self):
        score, dimensions, reasons, decision_blob = SCANNER.score_candidate(
            "Routine administrative announcement",
            "A short administrative notice.",
            "European Commission",
            "news",
        )
        decision = decision_blob.split("||", 1)[0]
        self.assertEqual(dimensions, [])
        self.assertEqual(decision, "DROP")

    def test_priority_function_has_no_publication_date_input(self):
        self.assertEqual(
            list(__import__("inspect").signature(SCANNER.score_candidate).parameters),
            ["title", "abstract", "publisher", "pub_type"],
        )


if __name__ == "__main__":
    unittest.main()
