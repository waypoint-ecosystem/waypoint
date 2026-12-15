# WayPoint roadmap

**Goal:** go from a map of who exists to an innovation navigation system. Someone with a problem, an idea or a prototype should be able to find the shortest credible path to getting it into Soldiers' hands.

**Origin:** a product assessment brief Ray brought in on 2026-12-14 (prepared with ChatGPT). Ray approved all phases, 0–6, the same day.

## Ground rules

- The map stays the front door. New features arrive as tabs: **Explore · Navigate · Resources · Funding · Transition · Learn**.
- Data stays as CSV in `data/`, one file per record type, linked by ID (see `docs/schema.md`). There is no database, and hosting stays at $0.
- Each phase ships as one pull request, and nothing goes live until Ray merges it.
- Bulk research runs on Gemini in GitHub Actions, not on Claude usage. Claude builds the code, the forms and the pages.
- Evidence first: every claim has a source, a checked date and a state. "Unknown" is never turned into "No".

## Phases

| Phase | Builds | Done when |
|---|---|---|
| **0 Foundation** | sources.csv evidence file, ID generator, validator on every deploy, data audit and work queue (refreshed weekly), CUI warnings, independence disclaimer, schema/policy docs | Ray merges; audit shows the real baseline |
| **1 Discovery** | domain taxonomy, org-to-domain tags, engagement fields, capability matrix, domain/stage/Soldier-ideas filters, compare view, daily Gemini backfill until filled | priority orgs have domains and engagement answers with sources |
| **2 Resources** | facilities and test capabilities, access and request routes, a facilities layer on the map, Resources tab | a user can find where to test a prototype |
| **3 Funding** | programs, mechanisms, individual opportunities with status and deadlines, weekly checks of SBIR.gov / DSIP (SAM.gov if a key is registered), Funding tab | open calls are separate from standing programs |
| **4 Transition** | transition relationship types, pathways by stage, Transition tab | a user can see who takes it past prototype |
| **5 Navigator** | guided intake, transparent ranked matching, next steps, PDF export; piloted on one domain first | the pilot domain gives sensible paths |
| **6 Learn** | case studies, anonymous "where did you get stuck" form, aggregate trends | the first sourced case studies are live |

## Defaults in use until Ray says otherwise (2026-12-14)

- Domains: the brief's 10 (Communications, Sensors & ISR, Autonomy & robotics, AI/ML, Cyber, Electronic warfare, Power & energy, Manufacturing & materials, Logistics & sustainment, Human performance).
- Navigator pilot domain: Communications.
- Logos stay up, with a removal-on-request policy.
- A daily Gemini backfill runs during Phase 1.
- Funding sources: SBIR.gov and DSIP; SAM.gov only if Ray registers a free key on the project account.
- Footer: "Independent project. Not affiliated with or endorsed by the U.S. Army or DoW."
- One PR per phase, built straight through.

## Metrics (tracked from Phase 1)

Coverage of priority orgs with verified mission, domains and engagement route; evidence freshness; unknown rate on critical fields; correction turnaround; and, from Phase 5, Navigator search-to-action rate.
