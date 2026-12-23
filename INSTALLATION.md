# EU Strategic Publications Scanner — workflow patch

Extract this package at the **root of `vevirm/radar_articles_reports`** so the folders merge with the existing repository. Keep the existing scanner folder and all other scanners; this patch only adds a separate workflow and its own script, plus updates this scanner's instructions/queue notes.

Files added or updated:
- `.github/workflows/eu-strategic-publications-scanner.yml` — daily + push discovery; manual batch preparation.
- `scripts/eu_strategic_publications_scanner.py` — CELLAR, OpenAlex and Crossref metadata discovery, deduplication and importance ranking.
- `EU_Strategic_Publications_Scanner/INSTRUCTIONS.md` — cadence and manual-batch instructions appended to the existing operating rules.
- `EU_Strategic_Publications_Scanner/WORKFLOWS/04_AUTOMATION_AND_BATCHING.md` — workflow reference.
- `EU_Strategic_Publications_Scanner/INBOX/RESULTS/DEEP_SCAN_RESULTS_TEMPLATE.json` — result schema template.
- `EU_Strategic_Publications_Scanner/INBOX/RESULTS/DEEP_SCAN_RESULTS.json` — empty progress ledger used to track completed candidates.
- `EU_Strategic_Publications_Scanner/INBOX/SELECTED_FOR_DEEP_SCAN/README.md` — batch instructions.

## How it runs
- Daily at 05:15 UTC.
- On pushes affecting this scanner's folder, its script, or this workflow.
- Manually from Actions, with `discover` or `prepare_deep_scan`.

For a manual batch, choose `prepare_deep_scan` and a batch size up to 30. After the manual Deep Scan, record one result per candidate ID in `INBOX/RESULTS/DEEP_SCAN_RESULTS.json`; the next batch is enabled once the current batch is fully accounted for.

## GitHub repository setting
The workflow commits discovery results and batch manifests. In GitHub, check **Settings → Actions → General → Workflow permissions → Read and write permissions**. Without write permission, the scan can run but cannot commit its outputs.

## Ranking limitation
The score is an explainable metadata triage heuristic, not an AI reading of the publication. It deliberately excludes publication date from priority scoring. It combines title/abstract matches to the scanner's strategic dimensions, analytical-method/evidence signals, publication type and source quality. Official CELLAR title records can be prioritised for review, but their issuing body and full text still require verification. The full-text Deep Scan remains manual.
