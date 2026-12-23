# Operating instructions — EU Strategic Publications Scanner

## Identity and independence
This is a standalone publication discovery and analysis system. It is not a mode, add-on, plug-in or extension of the Normal Scanner or the Relevance Scanner. It owns its own scope, rules, workflows, manifests, Inbox and results.

Never modify or rely on the internal rules or files of the other scanners. Never merge this system's candidates, outputs or thresholds into their workflows. This scanner runs only when explicitly invoked.

## Mission
Find and analyse the two seed publications and other publications genuinely similar to them. Similarity is substantive, not merely lexical or based on publisher identity.

The primary subject area is:
- EU strategic foresight, long-term scenarios, global positioning and systemic influence;
- EU research and innovation capability, scientific and technological capacity, research ecosystems and industrial competitiveness;
- strategic dependencies, economic security, technology sovereignty, critical-technology supply chains and standards;
- EU international research, technology, industrial and innovation partnerships;
- global technological and geopolitical developments where a concrete EU-facing capability, R&I, dependency, standards or partnership implication can be assessed.

## Publication types
Eligible publication types include institutional reports, foresight reports, strategic outlooks, research studies, technology assessments, roadmaps, policy-research reports, working papers and scholarly publications.

A DOI is not required. For institutional publications, verify identity through an official publication record, catalogue identifier, CELLAR record, CELEX number, ISBN, catalogue number or canonical institutional landing page.

## Discovery principle
Discovery is intentionally broader than final selection. Do not reject a candidate merely because it has no DOI, is an institutional report, has a broad title, or addresses several connected themes. Do not accept a candidate merely because it is published by an EU institution, mentions Europe or a technology in passing, uses fashionable terminology without analysis, or is a press release, speech, event notice or routine news item.

## Evidence and integrity
Prefer the original publisher and official document. Verify title, publisher, publication date, edition/version and identifiers. Keep source facts separate from analyst interpretation. Record page numbers or section headings for material findings. Never invent missing metadata, identifiers, quotations, page references or findings.

If a source or full text cannot be accessed, record the limitation and use `REVIEW`; do not pretend it was verified. An inaccessible publication still receives a completed review record so the batch can be closed honestly.

## Decisions
- `KEEP`: verified publication with substantive fit to this scanner's scope and meaningful evidence. KEEP requires verified identity/title/publisher, full-text access and at least one finding with a page or section reference.
- `REVIEW`: plausible fit but identity, access, source quality or substantive relevance remains uncertain. State exactly what remains uncertain.
- `DROP`: demonstrably outside scope, duplicate, routine announcement or superficial keyword match. Give a specific reason and evidence.

Seeds are not automatically KEEP decisions.

## Similar-publication requirement
For each seed, identify its distinctive analytical themes and publication function. Search for other reports with comparable substance. Include related publications even when the title, publisher or terminology differs. Explain the similarity with reference to the actual abstract, executive summary, contents or substantive sections.

## Manual Deep Scan: operating sequence
1. Open **Actions** in GitHub and run **EU Strategic Publications — Prepare Manual Deep Scan Batch**. Choose a batch size from 1 to 30.
2. Download the run artifact named `eu-strategic-publications-deep-scan-N` and extract it. It contains `DEEP_SCAN_MANIFEST.json`, `CANDIDATES_FOR_REVIEW.json`, `NEXT_BATCH.md`, `DEEP_SCAN_RESULTS_TEMPLATE.json` and this instruction file.
3. For every candidate, open the official publication record and obtain the original full text where available. Do not treat metadata or an abstract as a full-text scan.
4. Complete exactly one object in `DEEP_SCAN_RESULTS_TEMPLATE.json` for every candidate ID. Do not change candidate IDs, `scanner_id`, `scope_id` or `run_id`.
5. Set `status` to `completed` only after you have finished that candidate's review. Set `decision` to `KEEP`, `REVIEW` or `DROP`. For inaccessible sources, set `full_text_access` to `unavailable` or `metadata_only`, explain the limitation, and normally choose `REVIEW`.
6. Record source verification separately from analysis. For full-text findings, include the finding, supporting evidence and the exact printed page number or section heading. Do not invent page references. If full text was not available, leave `main_findings` empty and explain what was actually checked.
7. Complete the analysis text fields, confidence, and a specific decision reason. `KEEP` is rejected by the importer unless identity/title/publisher are verified, full text was accessed and at least one page/section-supported finding is supplied.
8. Save the completed JSON as a new file named, for example, `DEEP_SCAN_RESULTS_EU-DEEP-20261223T124757Z.json`.
9. In the repository, create `EU_Strategic_Publications_Scanner/INBOX/RESULTS/INCOMING/` if it does not exist, upload the completed JSON there, and commit it to the same branch as the active batch. The commit automatically starts the **EU Strategic Publications — Import Manual Deep Scan Results** workflow.
10. Check that import workflow run. On success, the system updates candidate records, appends the permanent results ledger, archives the submitted JSON, and marks the active manifest jobs complete. If validation fails, read the workflow log, correct the submitted JSON and recommit it.
11. Once all batch results are imported, run the preparation workflow again. It will archive the completed manifest and exclude completed candidate IDs from later batches.

## Results schema
The template is the authoritative example. The root object contains:
- `schema_version`: must be `1`;
- `scanner_id`, `scope_id`, `run_id`: must match the active manifest exactly;
- `submitted_at` and `reviewer`;
- `results`: exactly one completed result for every candidate in the active manifest.

Each result contains `candidate_id`, `status`, `decision`, `decision_reason`, `source_verification`, `analysis` and `review_notes`. `source_verification.full_text_access` must be `full_text`, `abstract_only`, `metadata_only` or `unavailable`. `analysis.confidence` must be `high`, `medium` or `low`. Each full-text finding must have `finding`, `evidence` and `page_or_section`.

The importer is deliberately strict and refuses missing candidates, extra IDs, duplicate IDs, wrong batch IDs, incomplete statuses, malformed evidence fields, and KEEP decisions without full-text support. It will not silently overwrite prior results.

## Output locations
- `INBOX/DISCOVERED/CANDIDATES.json`: discovered candidate pool plus imported Deep Scan status and decision fields.
- `INBOX/SELECTED_FOR_DEEP_SCAN/DEEP_SCAN_MANIFEST.json`: active batch manifest.
- `INBOX/RESULTS/DEEP_SCAN_RESULTS_TEMPLATE.json`: generated template for the active batch.
- `INBOX/RESULTS/DEEP_SCAN_RESULTS.json`: cumulative, authoritative results ledger.
- `INBOX/RESULTS/INCOMING/`: user-submitted results awaiting validation/import.
- `ARCHIVE/DEEP_SCAN_RESULTS/`: original submitted result JSON files after successful import.
- `ARCHIVE/DEEP_SCAN_BATCHES/`: completed batch manifests, archived when the next batch is prepared.

## Output discipline
Keep metadata and manifests compact. Do not bundle every source PDF. Retrieve full texts only for selected candidates. Preserve canonical source URLs and bibliographic identifiers. Maintain a discovery log that shows what was searched and what was unavailable.

**Important:** preparing a batch does not perform the manual full-text analysis. The review must be completed and submitted using the results template before candidates are marked Deep Scan complete.
