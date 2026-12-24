# EU Strategic Publications Scanner
Standalone discovery, prioritisation and manual full-text Deep Scan.

1. In Actions run **EU Strategic Publications — Prepare Manual Deep Scan Batch** (default 50).
2. Download its artifact and give the enclosed ZIP to a browsing-capable LLM. Ask it to follow INSTRUCTIONS.md and return import-ready results.
3. Upload the returned JSON or ZIP to `INBOX/RESULTS/INCOMING/` and commit. Import runs automatically.
4. Request another package whenever needed. Imported results are excluded from selection. Partial results are supported.

Permanent results: `INBOX/RESULTS/DEEP_SCAN_RESULTS.json`. No shared scanner state or active batch. See INSTRUCTIONS.md.
