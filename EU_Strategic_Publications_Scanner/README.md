# EU Strategic Publications Scanner

**Standalone system.** This scanner is independent of the Normal Scanner and the Relevance Scanner.
It has its own instructions, configuration, workflows, Inbox, manifests and results.

## Isolation rule
- Do not edit, import, replace, extend or depend on the Normal Scanner's instructions or files.
- Do not edit, import, replace, extend or depend on the Relevance Scanner's instructions or files.
- Do not send candidates to either scanner's queue.
- Do not allow this scanner's scope or thresholds to alter either existing scanner.
- Run this system only when explicitly requested.

## Purpose
Discover and assess:
1. the two seed publications supplied in `INBOX/SEEDS/SEED_URLS.csv`; and
2. other publications that are substantively similar in subject and analytical function.

The target is a focused body of EU strategic foresight and institutional analysis: global influence and positioning, EU research and innovation capability, science and technology capacity, economic security, strategic dependencies, competitiveness, critical technologies and international R&I/technology partnerships.

This is not a general EU publication crawler. It should find meaningful related reports without collecting every EU policy document.

## Run order
1. Read `INSTRUCTIONS.md` and `CONFIG/SCOPE_AND_RULES.md`.
2. Run `WORKFLOWS/01_DISCOVERY.md`.
3. Store all discovered records, including uncertain candidates, in `INBOX/DISCOVERED/CANDIDATES.json`. Record source coverage in `INBOX/DISCOVERY_LOG.csv`.
4. Run `WORKFLOWS/02_RELEVANCE_ASSESSMENT.md`.
5. Move only candidates selected for full analysis into `INBOX/SELECTED_FOR_DEEP_SCAN/DEEP_SCAN_MANIFEST.json`.
6. Retrieve original full texts for selected candidates and place them in `INBOX/ATTACHMENTS/`.
7. Run `WORKFLOWS/03_DEEP_SCAN.md`.
8. Save findings in `INBOX/RESULTS/`. Move completed run materials to `ARCHIVE/` when appropriate.

## Important
The two seed URLs are calibration anchors, not automatic KEEP decisions. The scanner must find similar publications beyond the seeds. It must not stop after processing the two URLs.
