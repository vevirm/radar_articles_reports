# Workflow 01 — Discovery

## Goal
Find the two seed publications, verify them, and discover additional publications that are substantively similar.

## Step 1 — Verify seeds
Open each official URL. Confirm exact title, publisher, publication date, edition/version, identifiers, abstract/description and official full-text links. Record unavailable fields honestly.

## Step 2 — Build seed profiles
For each seed, extract:
- principal research/policy question;
- analytical function (foresight, scenarios, systemic influence, capability assessment, etc.);
- core themes;
- geographical and institutional scope;
- evidence type and time horizon;
- related keywords and equivalent terminology.

Do not infer seed findings from its title alone. Read the abstract, executive summary or document where accessible.

## Step 3 — Search official EU sources
Search Publications Office/CELLAR, Commission and Secretariat-General pages, JRC, EPRS and relevant EU agencies. Search both exact seed themes and broader related concepts:
- strategic foresight, scenarios, future global order, global positioning, systemic influence;
- EU leverage, strategic assets, partnerships, international role;
- R&I capability, science and technology capacity, research ecosystems, innovation and industrial competitiveness;
- economic security, strategic dependencies, technology sovereignty, critical technologies, supply chains and standards;
- external R&I cooperation and technology partnerships.

## Step 4 — Search related research beyond EU catalogues
Search CORDIS, OpenAIRE, Crossref and credible international institutional/research sources for works that address the same substantive questions or provide relevant global context. Keep this lane distinct from EU institutional publications.

## Step 5 — Similarity screening
A candidate is a plausible related item when its abstract, executive summary, contents or substantive sections show a meaningful connection to at least one similarity dimension in `CONFIG/SCOPE_AND_RULES.md`.

For every candidate, write:
- which seed it resembles;
- which similarity dimension applies;
- what substantive evidence supports that relationship;
- whether the EU is the actual subject, or an implication to be assessed.

Do not use publisher identity or keyword overlap as the sole reason.

## Step 6 — Capture metadata
For each candidate record:
`candidate_id, title, publisher, publication_date, publication_type, official_landing_url, full_text_url, identifier_type, identifier, language, abstract_or_summary, discovery_lane, related_seed_ids, similarity_dimension, similarity_evidence, eu_subject_status, source_checked_at, access_status, notes`.

A DOI is optional. For institutional works, use official catalogue IDs, CELLAR IDs, CELEX, ISBN, catalogue number or canonical URL as appropriate.

## Step 7 — Log coverage
Append every source group and query route to `INBOX/DISCOVERY_LOG.csv`, including date, coverage period, status, records seen and candidates added. A source that failed to load is `unavailable`, not `checked`.

## Output
Update `INBOX/DISCOVERED/CANDIDATES.json`. Retain plausible uncertain items for relevance assessment; do not make final KEEP/DROP decisions during discovery.
