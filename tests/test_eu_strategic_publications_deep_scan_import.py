import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "eu_strategic_publications_scanner.py"
SPEC = importlib.util.spec_from_file_location("eu_scanner_deep_scan", SCRIPT)
SCANNER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SCANNER)


class DeepScanImportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "EU_Strategic_Publications_Scanner"
        self.candidates_path = self.root / "INBOX/DISCOVERED/CANDIDATES.json"
        self.manifest_path = self.root / "INBOX/SELECTED_FOR_DEEP_SCAN/DEEP_SCAN_MANIFEST.json"
        self.results_path = self.root / "INBOX/RESULTS/DEEP_SCAN_RESULTS.json"
        self.template_path = self.root / "INBOX/RESULTS/DEEP_SCAN_RESULTS_TEMPLATE.json"
        self.inbox_dir = self.root / "INBOX/RESULTS/INCOMING"
        self.results_archive = self.root / "ARCHIVE/DEEP_SCAN_RESULTS"
        self.archive_dir = self.root / "ARCHIVE/DEEP_SCAN_BATCHES"
        self.queue_path = self.root / "INBOX/SELECTED_FOR_DEEP_SCAN/NEXT_BATCH.md"
        self.inbox_dir.mkdir(parents=True)
        self.candidates = {
            "scanner_id": "eu-strategic-publications-scanner",
            "scope_id": "eu-strategic-foresight-global-influence-ri-capability",
            "candidates": [
                {"candidate_id": "EU-PUB-001", "title": "Full text candidate", "relevance_decision": "KEEP"},
                {"candidate_id": "EU-PUB-002", "title": "Unavailable candidate", "relevance_decision": "REVIEW"},
            ],
        }
        self.manifest = {
            "scanner_id": self.candidates["scanner_id"],
            "scope_id": self.candidates["scope_id"],
            "run_id": "EU-DEEP-20261223T120000Z",
            "jobs": [
                {"candidate_id": "EU-PUB-001", "official_landing_url": "https://example.org/one"},
                {"candidate_id": "EU-PUB-002", "official_landing_url": "https://example.org/two"},
            ],
        }
        self.candidates_path.parent.mkdir(parents=True)
        self.manifest_path.parent.mkdir(parents=True)
        self.candidates_path.write_text(json.dumps(self.candidates), encoding="utf-8")
        self.manifest_path.write_text(json.dumps(self.manifest), encoding="utf-8")
        self.patches = mock.patch.multiple(
            SCANNER,
            ROOT=self.root,
            CANDIDATES_PATH=self.candidates_path,
            MANIFEST_PATH=self.manifest_path,
            RESULTS_PATH=self.results_path,
            RESULTS_TEMPLATE_PATH=self.template_path,
            RESULTS_INBOX_DIR=self.inbox_dir,
            RESULTS_ARCHIVE_DIR=self.results_archive,
            ARCHIVE_DIR=self.archive_dir,
            QUEUE_MD=self.queue_path,
        )
        self.patches.start()
        self.addCleanup(self.patches.stop)

    def tearDown(self):
        self.temp.cleanup()

    def _result(self, candidate_id, access, decision, full_text=False):
        source = {
            "identity_verified": full_text,
            "title_verified": full_text,
            "publisher_verified": full_text,
            "publication_date_verified": full_text,
            "identifier_verified": False,
            "official_source_url": f"https://example.org/{candidate_id.lower()}",
            "full_text_access": access,
            "edition_or_version": "2026 edition" if full_text else "Not confirmed",
        }
        findings = ([{
            "finding": "The report identifies a material capability gap.",
            "evidence": "The authors compare current capacity with the stated 2030 requirement.",
            "page_or_section": "Printed p. 12, section 3.1",
        }] if full_text else [])
        return {
            "candidate_id": candidate_id,
            "status": "completed",
            "decision": decision,
            "decision_reason": "Substantive fit is supported by the reviewed source." if decision == "KEEP" else "The full text could not be accessed, so relevance remains unverified.",
            "source_verification": source,
            "analysis": {
                "executive_summary": "A concise summary of what was actually reviewed.",
                "scope_fit": "The work addresses an in-scope strategic capability question.",
                "similarity_to_seeds": "It shares the seeds' focus on long-term strategic capability.",
                "strategic_relevance": "The subject may affect EU resilience and positioning.",
                "methodology": "The source's method was checked from the accessible material.",
                "main_findings": findings,
                "limitations": "The assessment is limited to the accessible source material.",
                "implications_for_eu": "The implications should inform further policy assessment.",
                "confidence": "high" if full_text else "low",
            },
            "review_notes": "Manual review completed.",
        }

    def _payload(self):
        return {
            "schema_version": 1,
            "scanner_id": self.manifest["scanner_id"],
            "scope_id": self.manifest["scope_id"],
            "run_id": self.manifest["run_id"],
            "submitted_at": "2026-12-23T12:30:00Z",
            "reviewer": "reviewer",
            "results": [
                self._result("EU-PUB-001", "full_text", "KEEP", full_text=True),
                self._result("EU-PUB-002", "unavailable", "REVIEW", full_text=False),
            ],
        }

    def _submit(self, payload):
        path = self.inbox_dir / "DEEP_SCAN_RESULTS_EU-DEEP-20261223T120000Z.json"
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return path

    def test_empty_incoming_folder_is_a_successful_noop(self):
        # Import workflow may run again after the successful import removes its JSON,
        # or be manually dispatched before a submission is uploaded.
        SCANNER.import_deep_scan_results()
        self.assertFalse(self.results_path.exists())
        self.assertEqual(list(self.inbox_dir.glob("*.json")), [])

    def test_import_updates_candidates_ledger_manifest_and_archives_original(self):
        submitted = self._submit(self._payload())
        SCANNER.import_deep_scan_results()

        candidates = json.loads(self.candidates_path.read_text(encoding="utf-8"))
        by_id = {item["candidate_id"]: item for item in candidates["candidates"]}
        self.assertEqual(by_id["EU-PUB-001"]["deep_scan_status"], "completed")
        self.assertEqual(by_id["EU-PUB-001"]["deep_scan_decision"], "KEEP")
        self.assertEqual(by_id["EU-PUB-002"]["deep_scan_decision"], "REVIEW")
        self.assertEqual(by_id["EU-PUB-002"]["deep_scan_access_status"], "unavailable")

        ledger = json.loads(self.results_path.read_text(encoding="utf-8"))
        self.assertEqual(len(ledger["results"]), 2)
        self.assertEqual(len(ledger["batches"]), 1)
        manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        self.assertTrue(all(job["deep_scan_status"] == "completed" for job in manifest["jobs"]))
        self.assertFalse(submitted.exists())
        archived = list(self.results_archive.glob("DEEP_SCAN_RESULTS_*.json"))
        self.assertEqual(len(archived), 1)
        self.assertEqual(SCANNER.completed_ids(), {"EU-PUB-001", "EU-PUB-002"})

    def test_unfilled_template_is_rejected_without_mutating_repository(self):
        template = SCANNER.make_results_template(self.manifest)
        self._submit(template)
        with self.assertRaises(SystemExit) as caught:
            SCANNER.import_deep_scan_results()
        self.assertIn("status must be 'completed'", str(caught.exception))
        candidates = json.loads(self.candidates_path.read_text(encoding="utf-8"))
        self.assertNotIn("deep_scan_status", candidates["candidates"][0])
        self.assertFalse(self.results_path.exists())

    def test_missing_or_extra_candidate_ids_are_rejected(self):
        payload = self._payload()
        payload["results"].pop()
        self._submit(payload)
        with self.assertRaises(SystemExit) as caught:
            SCANNER.import_deep_scan_results()
        self.assertIn("exactly one result for every active batch item", str(caught.exception))

    def test_keep_without_full_text_and_page_supported_finding_is_rejected(self):
        payload = self._payload()
        payload["results"][0]["source_verification"]["full_text_access"] = "metadata_only"
        payload["results"][0]["analysis"]["main_findings"] = []
        self._submit(payload)
        with self.assertRaises(SystemExit) as caught:
            SCANNER.import_deep_scan_results()
        self.assertIn("KEEP requires verified identity/title/publisher", str(caught.exception))

    def test_wrong_run_id_is_rejected(self):
        payload = self._payload()
        payload["run_id"] = "EU-DEEP-WRONG"
        self._submit(payload)
        with self.assertRaises(SystemExit) as caught:
            SCANNER.import_deep_scan_results()
        self.assertIn("run_id mismatch", str(caught.exception))

    def test_prepare_creates_matching_results_template(self):
        self.manifest_path.unlink()
        candidates = json.loads(self.candidates_path.read_text(encoding="utf-8"))
        for item in candidates["candidates"]:
            item["priority_score"] = 25
            item["priority_reasons"] = ["substantive scope match"]
        self.candidates_path.write_text(json.dumps(candidates), encoding="utf-8")

        SCANNER.prepare_deep_scan(2)

        manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        template = json.loads(self.template_path.read_text(encoding="utf-8"))
        self.assertEqual(template["run_id"], manifest["run_id"])
        self.assertEqual(
            [item["candidate_id"] for item in template["results"]],
            [job["candidate_id"] for job in manifest["jobs"]],
        )
        self.assertTrue(all(item["status"] == "not_started" for item in template["results"]))


if __name__ == "__main__":
    unittest.main()
