from pathlib import Path
import importlib.util
import json
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCAN_PATH = ROOT / 'scripts' / 'scan_radar.py'
spec = importlib.util.spec_from_file_location('radar_scan_current_contract', SCAN_PATH)
scan = importlib.util.module_from_spec(spec)
assert spec and spec.loader
sys.modules[spec.name] = scan
spec.loader.exec_module(scan)

class CurrentRepositoryContractTests(unittest.TestCase):
    def test_live_or_seed_corpus_is_valid(self):
        data = json.loads((ROOT / 'radar.json').read_text(encoding='utf-8'))
        self.assertIsInstance(data, dict)
        total = len(data.get('strand_a', [])) + len(data.get('strand_b', []))
        self.assertGreaterEqual(total, 200)

    def test_ab_is_cumulative_not_capped(self):
        cfg = json.loads((ROOT / 'radar_config.json').read_text(encoding='utf-8'))
        self.assertEqual(int(cfg.get('max_corpus_per_strand', 0) or 0), 0)

    def test_c_retention_is_sixty_days_and_a_anchor_is_optional(self):
        self.assertEqual(scan.WEAK_SIGNAL_RETENTION_DAYS, 60)
        cfg = json.loads((ROOT / 'radar_config.json').read_text(encoding='utf-8'))
        self.assertTrue(bool(cfg.get('c_unanchored_rescue_enabled')))
        source = SCAN_PATH.read_text(encoding='utf-8')
        self.assertIn("anchor_status = 'anchored' if anchor else 'unanchored'", source)

    def test_rejected_institutional_pages_are_not_persisted_as_seen(self):
        source = SCAN_PATH.read_text(encoding='utf-8')
        pdf_gate = source.index('ev = gate_scope(title, "", body, tier, source_kind="institutional")')
        pdf_mark = source.index('_mark_institution_seen(fingerprint)', pdf_gate)
        self.assertGreater(pdf_mark, pdf_gate)
        self.assertIn('institution_seen_cache_reset_for_admission_profile', source)

    def test_continuation_is_bounded_and_rescue_has_reserved_time(self):
        cfg = json.loads((ROOT / 'radar_config.json').read_text(encoding='utf-8'))
        self.assertLessEqual(int(cfg.get('full_budget_continuation_max_waves',999)), 6)
        self.assertGreaterEqual(int(cfg.get('low_yield_reserved_seconds',0)), 240)
        source = (ROOT / 'scripts' / 'scan_radar.py').read_text(encoding='utf-8')
        self.assertIn('OpenAlex low-yield continuation wave {wave_idx}", collect_openalex, EXTENDED_DATE_FLOOR', source)
        self.assertIn('Institutional low-yield continuation wave {wave_idx}", collect_institutions, EXTENDED_DATE_FLOOR', source)

    def test_main_budget_is_twenty_minutes(self):
        cfg = json.loads((ROOT / 'radar_config.json').read_text(encoding='utf-8'))
        self.assertEqual(int(cfg.get('scan_budget_seconds', 0)), 2400)
        self.assertTrue(bool(cfg.get('full_budget_continuation_enabled')))
        self.assertLessEqual(int(cfg.get('scan_finalize_reserve_seconds', 999)), 45)

    def test_main_spends_early_finish_time_on_more_research(self):
        source = SCAN_PATH.read_text(encoding='utf-8')
        self.assertIn('Full-budget continuation', source)
        self.assertIn('full_budget_continuation', source)
        self.assertIn('oa_unavailable = bool(oa_failed or oa_rate_limited)', source)
        self.assertIn('cr_unavailable = bool(cr_failed or cr_rate_limited)', source)

    def test_main_workflow_is_scheduled_once_daily(self):
        # The production cadence is deliberately once per day; manual dispatches
        # remain available for operator-requested extra scans.
        import re
        text = (ROOT / '.github' / 'workflows' / 'radar-scan.yml').read_text(encoding='utf-8')
        head = text.split('permissions:', 1)[0]
        crons = re.findall(r"cron\s*:\s*['\"]?([^'\"\n]+)", head)
        self.assertEqual([c.strip() for c in crons], ['17 0 * * *'])
        self.assertNotIn('  push:', head)
        self.assertIn('  workflow_dispatch:', head)

    def test_main_and_historical_are_once_daily_two_hours_apart_and_share_queue(self):
        import re
        main = (ROOT / '.github' / 'workflows' / 'radar-scan.yml').read_text(encoding='utf-8')
        hist = (ROOT / '.github' / 'workflows' / 'historical-scan.yml').read_text(encoding='utf-8')
        main_crons = [c.strip() for c in re.findall(r"cron\s*:\s*['\"]?([^'\"\n]+)", main.split('permissions:', 1)[0])]
        hist_crons = [c.strip() for c in re.findall(r"cron\s*:\s*['\"]?([^'\"\n]+)", hist.split('permissions:', 1)[0])]
        self.assertEqual(main_crons, ['17 0 * * *'])
        self.assertEqual(hist_crons, ['17 2 * * *'])
        self.assertIn('group: ri-radar-research-scanners', main)
        self.assertIn('group: ri-radar-research-scanners', hist)
        self.assertIn('cancel-in-progress: false', main)
        self.assertIn('cancel-in-progress: false', hist)

    def test_runtime_serialization_guard_is_present(self):
        guard = (ROOT / 'scripts' / 'scanner_run_guard.py').read_text(encoding='utf-8')
        hist = (ROOT / 'historical' / 'scan_historical.py').read_text(encoding='utf-8')
        main = SCAN_PATH.read_text(encoding='utf-8')
        self.assertIn('defer_if_peer_scanner_active', guard)
        self.assertIn('defer_if_peer_scanner_active("main"', main)
        self.assertIn('defer_if_peer_scanner_active("historical"', hist)

    def test_checkout_credentials_are_not_persisted(self):
        text = (ROOT / '.github' / 'workflows' / 'radar-scan.yml').read_text(encoding='utf-8')
        self.assertIn('persist-credentials: false', text)

if __name__ == '__main__':
    unittest.main()
