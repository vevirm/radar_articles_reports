# Workflow 03 — Deep scan

## Goal
Analyse selected publications in depth and produce an auditable evidence-based report.

## Required process per publication
1. Verify the official publisher page and exact document identity.
2. Retrieve and read the full text where available. Record pages/sections actually reviewed.
3. Summarise the research question, scope, method, evidence base, time horizon and limitations.
4. Extract material findings with page numbers or section headings.
5. Assess relevance to EU strategic foresight, global positioning, R&I capability, technology, economic security, dependencies or partnerships.
6. Separate:
   - what the publication explicitly says;
   - what its evidence supports;
   - analyst interpretation or potential EU implications.
7. Identify scenarios, drivers, uncertainties, strategic choices and unanswered questions where present.
8. Compare related publications only where their evidence and scope make comparison meaningful.

## Evidence rules
- Do not infer findings from titles, abstracts or press releases when full text is required.
- Do not claim to have read unavailable sections or attachments.
- Preserve conflicting findings and differences in methodology.
- Cite page numbers, section headings, tables or figures for material claims.
- Distinguish forecast, scenario, projection, recommendation and observed evidence.
- Use REVIEW if access or identity prevents reliable analysis.

## Result schema
For each publication include:
- candidate_id and decision;
- verified bibliographic identity and canonical URL;
- source integrity and access status;
- executive summary;
- research question, scope and methodology;
- findings with page/section references;
- relevance dimensions and rationale;
- EU-facing implications, clearly labelled as source-stated or analyst interpretation;
- futures/scenarios, drivers and uncertainties;
- limitations and evidence gaps;
- final KEEP / REVIEW / DROP decision and reason.

## Cross-publication synthesis
Produce a separate synthesis identifying common themes, differences, tensions, scenario assumptions, time horizons and evidence gaps. Do not force agreement between publications.

## Output
Save:
- `INBOX/RESULTS/DEEP_SCAN_RESULTS.json`
- `INBOX/RESULTS/CROSS_PUBLICATION_SYNTHESIS.md`
- `INBOX/RESULTS/RUN_SUMMARY.md`

Keep source PDFs in `INBOX/ATTACHMENTS/` or link to their official sources. Do not duplicate them in result packages.
