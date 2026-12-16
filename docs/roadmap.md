# WayPoint roadmap

**Goal:** go from a map of who exists to an innovation navigation system. Someone with a problem, an idea or a prototype should be able to find the shortest credible path to getting it into Soldiers' hands.

**Origin:** a product assessment brief the owner brought in on 2026-12-14 (prepared with ChatGPT). The owner approved all phases, 0–6, the same day.

## Ground rules

- The map stays the front door. New features arrive as tabs: **Explore · Navigate · Resources · Funding · Transition · Learn**.
- Data stays as CSV in `data/`, one file per record type, linked by ID (see `docs/schema.md`). There is no database, and hosting stays at $0.
- Each phase ships as one pull request, and nothing goes live until the owner merges it.
- Bulk research runs on Gemini in GitHub Actions, not on Claude usage. Claude builds the code, the forms and the pages.
- Evidence first: every claim has a source, a checked date and a state. "Unknown" is never turned into "No".

## Phases

| Phase | Builds | Done when |
|---|---|---|
| **0 Foundation** | sources.csv evidence file, ID generator, validator on every deploy, data audit and work queue (refreshed weekly), CUI warnings, independence disclaimer, schema/policy docs | The owner merges; audit shows the real baseline |
| **1 Discovery** | domain taxonomy, org-to-domain tags, engagement fields, capability matrix, domain/stage/Soldier-ideas filters, compare view, daily Gemini backfill until filled | priority orgs have domains and engagement answers with sources |
| **2 Resources** | facilities and test capabilities, access and request routes, a facilities layer on the map, Resources tab (**Where to test**, shipped 2026-12-15) | a user can find where to test a prototype |
| **3 Funding** | programs, mechanisms, individual opportunities with status and deadlines, one Gemini pull per org, an open-calls link per org (not individual calls), Funding tab (built 2026-12-15; data fills in through the daily backfill) | open calls are separate from standing programs |
| **4 Transition** | transition relationship types, pathways by stage, Transition tab (built 2026-12-15; data fills in through the daily backfill) | a user can see who takes it past prototype |
| **5 Navigator** | guided intake, transparent ranked matching, next steps, PDF export; piloted on one domain first | the pilot domain gives sensible paths |
| **6 Learn** | case studies, anonymous "where did you get stuck" form, aggregate trends | the first sourced case studies are live | (built; four cases await approval, form awaits owner)

## Defaults in use until the owner says otherwise (2026-12-14)

- Domains (owner, 2026-12-14): the brief's 10, plus Counter-UAS, Space and Medical (owner), plus PNT & navigation, Software & DevSecOps, Training & simulation, Mobility & platforms, Weapons & effects, CBRN & force protection, and Quantum & microelectronics. 20 in all (`data/domains.csv`).
- Navigator pilot domain: Communications.
- Logos: keep all (owner). Removal on request.
- Daily Gemini backfill in Phase 1: yes, "pump as much as you need" (owner). It supports a second key (`GEMINI_API_KEY_2`) if a second Gemini account is set up.
- Funding (owner, 2026-12-15): each org's own pages are the source. Open calls are a link to the org's open-calls page, not individual calls. Everything about one org comes in one pull. No SBIR.gov, DSIP or SAM.gov feeds, so no SAM key is needed.
- Footer: "Independent project. Not affiliated with or endorsed by the U.S. Army or DoW." No names attached.
- One PR per phase, built straight through. Claude alerts the owner whenever he has to act.

## Metrics (tracked from Phase 1)

Coverage of priority orgs with verified mission, domains and engagement route; evidence freshness; unknown rate on critical fields; correction turnaround; and, from Phase 5, Navigator search-to-action rate.
