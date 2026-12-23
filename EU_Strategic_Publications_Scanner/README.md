# EU Strategic Publications Scanner

Standalone discovery, prioritisation and manually verified full-text Deep Scan system.

## End-to-end flow
1. Run `EU Strategic Publications — Prepare Manual Deep Scan Batch` from GitHub Actions.
2. Download the ZIP artifact and review every candidate against its original publication.
3. Complete `DEEP_SCAN_RESULTS_TEMPLATE.json` for every candidate.
4. Commit the completed JSON to `EU_Strategic_Publications_Scanner/INBOX/RESULTS/INCOMING/`.
5. The `EU Strategic Publications — Import Manual Deep Scan Results` workflow validates the submission, updates candidate statuses, appends the permanent ledger and archives the uploaded file.
6. Prepare the next batch after the current batch is complete.

See `INSTRUCTIONS.md` for the required evidence standard, result fields and exact upload procedure.

The system does not claim that a batch preparation run has read the source publications. Full-text analysis remains a manual evidence-review step; import and state management are automated.
