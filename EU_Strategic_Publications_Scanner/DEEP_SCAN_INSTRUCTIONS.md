# Operating instructions — EU Strategic Publications Scanner

## Identity and independence
This is a standalone publication discovery and analysis system. It is not a mode, add-on, plug-in or extension of the Normal Scanner or the Relevance Scanner. It owns its own scope, rules, workflows, Inbox and results.

Never modify or rely on the internal rules or files of the other scanners. Never merge this system's candidates, outputs or thresholds into their workflows. Discovery runs independently of manual Deep Scan.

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

If a source or full text cannot be accessed, record the limitation and use `REVIEW`; do not pretend it was verified. An inaccessible publication still receives a completed review record with the limitation explicitly recorded.

## Decisions
- `KEEP`: verified publication with substantive fit to this scanner's scope and meaningful evidence. KEEP requires verified identity/title/publisher, full-text access and at least one finding with a page or section reference.
- `REVIEW`: plausible fit but identity, access, source quality or substantive relevance remains uncertain. State exactly what remains uncertain.
- `DROP`: demonstrably outside scope, duplicate, routine announcement or superficial keyword match. Give a specific reason and evidence.

Seeds are not automatically KEEP decisions.

## Similar-publication requirement
For each seed, identify its distinctive analytical themes and publication function. Search for other reports with comparable substance. Include related publications even when the title, publisher or terminology differs. Explain the similarity with reference to the actual abstract, executive summary, contents or substantive sections.

## Your task: return import-ready EU Deep Scan results
Analyze only the candidate IDs in PUBLICATIONS.json. Read SCOPE_AND_RULES.md and SEED_REGISTER.json. Treat automatic scores and abstracts as provisional, not verified evidence. Work in priority order. For each publication, use the supplied URLs, DOI or identifier, exact title, title plus publisher/year, official catalogues and legitimate repositories, and broader identity search as needed. Record attempts and actual access. Read the original full text where available; do not substitute a different work. Extract research question, scope, methodology, evidence, time horizon, findings with precise page or section references, limitations, scenarios, drivers, uncertainties, and concrete EU implications. Distinguish source-stated findings from your interpretation. Explain substantive similarity to the seeds, not merely keywords. Never invent evidence.

Return one JSON file (or ZIP containing just that JSON) using RESULTS_TEMPLATE.json as the schema. Preserve schema_version, scanner_id, scope_id, run_id and candidate IDs. Set submitted_at and reviewer. Include only completed assessments; omit untouched or unfinished entries. Use status completed, decision KEEP/REVIEW/DROP, and a specific reason. KEEP requires verified identity, title, publisher and date, full_text access and at least one supported finding. For inaccessible sources after recovery attempts, use REVIEW, explain limitations and do not claim full-text findings. Fill all analysis text fields; confidence high/medium/low. Each main_findings entry must have finding, evidence, page_or_section. Access values: full_text, abstract_only, metadata_only, unavailable. Use boolean verification fields and a valid HTTP(S) source URL. Record actual sections reviewed, bibliographic corrections, recovery attempts, scenarios and uncertainties in review_notes or additional analysis fields. Return the file, not just a prose report. No other scanner is in scope.
