import importlib.util
import json
import tempfile
import unittest
import zipfile
import shutil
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
            RESULTS_PATH=self.results_path,
            RESULTS_INBOX_DIR=self.inbox_dir,
            RESULTS_ARCHIVE_DIR=self.results_archive,
        )
        source = Path(__file__).resolve().parents[1] / "EU_Strategic_Publications_Scanner"
        shutil.copytree(source / "CONFIG", self.root / "CONFIG")
        shutil.copy(source / "DEEP_SCAN_INSTRUCTIONS.md", self.root)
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

    def test_partial_import_and_next_package(self):
        payload = self._payload()
        payload["results"].pop()
        submitted = self._submit(payload)
        before = self.manifest_path.read_bytes()
        SCANNER.import_deep_scan_results()
        self.assertFalse(submitted.exists())
        self.assertEqual(self.manifest_path.read_bytes(), before)
        ledger = SCANNER.load_ledger()
        self.assertEqual(SCANNER.completed_ids(ledger), {"EU-PUB-001"})
        doc = json.loads(self.candidates_path.read_text())
        self.assertEqual(doc["candidates"][0]["deep_scan_decision"], "KEEP")
        for c in doc["candidates"]:
            c["priority_score"] = 25
        self.candidates_path.write_text(json.dumps(doc))
        out = self.root / "package.zip"
        snapshot = self.candidates_path.read_bytes()
        SCANNER.prepare_deep_scan(50, out)
        self.assertEqual(self.candidates_path.read_bytes(), snapshot)
        with zipfile.ZipFile(out) as z:
            template = json.loads(z.read("RESULTS_TEMPLATE.json"))
            self.assertEqual([r["candidate_id"] for r in template["results"]], ["EU-PUB-002"])
            self.assertIn("INSTRUCTIONS.md", z.namelist())

    def test_zip_and_repeat_import(self):
        payload = self._payload()
        for _ in range(2):
            with zipfile.ZipFile(self.inbox_dir / "return.zip", "w") as z:
                z.writestr("results.json", json.dumps(payload))
            SCANNER.import_deep_scan_results()
        self.assertEqual(len(SCANNER.load_ledger()["results"]), 2)

    def test_reject_invalid_submissions(self):
        for kind in ("unfilled", "foreign", "unknown", "duplicate", "no_full_text"):
            with self.subTest(kind=kind):
                payload = self._payload()
                if kind == "unfilled": payload["results"][0]["status"] = "not_started"
                if kind == "foreign": payload["scanner_id"] = "normal"
                if kind == "unknown": payload["results"][0]["candidate_id"] = "UNKNOWN"
                if kind == "duplicate": payload["results"].append(payload["results"][0])
                if kind == "no_full_text": payload["results"][0]["source_verification"]["full_text_access"] = "metadata_only"
                path = self._submit(payload)
                with self.assertRaises(ValueError): SCANNER.import_deep_scan_results()
                self.assertFalse(self.results_path.exists())
                path.unlink()


if __name__ == "__main__":
    unittest.main()
