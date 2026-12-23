# Workflow 02 — Relevance assessment

## Goal
Assess each discovered candidate against this standalone scanner's scope. Discovery is broader than selection.

## Decision categories
- `KEEP`: clearly and substantively within scope, supported by source metadata or document evidence.
- `REVIEW`: plausible relationship but insufficient evidence, uncertain identity, inaccessible full text or ambiguous EU-facing mechanism.
- `DROP`: outside scope, superficial match, routine announcement, duplicate or unreliable source.

## Assessment dimensions
Score each 0–2 and explain:
1. Strategic foresight / future orientation.
2. EU global positioning / systemic influence.
3. R&I, science, technology or industrial capability.
4. Economic security / dependencies / critical technologies.
5. International R&I or technology partnerships.
6. Evidence depth and source reliability.

A zero in a dimension does not automatically exclude the item. Assess overall substantive fit, not a mechanical keyword count.

## Required distinctions
- `eu_subject`: the publication directly analyses EU institutions, capabilities, choices or position.
- `global_subject_eu_implication`: the work is about a global development; explain a concrete EU-facing mechanism without pretending the source itself makes that claim.
- `publisher_only`: EU publisher but no demonstrated EU subject or relevant analytical content.

## Decision rules
- KEEP requires a meaningful substantive connection to at least one core dimension and adequate source identity.
- REVIEW if a connection is plausible but requires full-text verification or clarification.
- DROP if relevance is only incidental or the work is generic policy/news.
- Seeds are assessed by the same rules as all other candidates.

## Output
For each item record:
`candidate_id, decision, dimension_scores, overall_relevance_rationale, related_seed_ids, similarity_basis, eu_subject_status, source_identity_status, evidence_checked, missing_information, next_action`.

Copy only KEEP and REVIEW candidates into `INBOX/SELECTED_FOR_DEEP_SCAN/DEEP_SCAN_MANIFEST.json`, marking REVIEW items as provisional. Do not copy DROP items. Keep the full discovery pool and reasons in `CANDIDATES.json`.
