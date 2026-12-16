# WayPoint data schema

All data lives in `data/` as CSV files (UTF-8). Every file is plain enough to open in Excel and every change goes through a pull request. Records link to each other by ID. `pipeline/validate.py` checks the links on every deploy, and a broken link stops the deploy.

## IDs

- An ID is a prefix plus 8 letters/digits, for example `elem-Q7xSbv8s`. Existing IDs never change; a renamed org keeps its ID.
- New IDs come from `python pipeline/ids.py <kind> [count]`. It checks every file so an ID is never reused.

| Kind | Prefix | File | Phase |
|---|---|---|---|
| org | `elem-` | orgs.csv | live (from Kumu) |
| connection | `conn-` | connections.csv | live (from Kumu) |
| source | `src-` | sources.csv | 0 |
| domain | `dom-` (readable, e.g. `dom-comms`) | domains.csv | 1 |
| facility | `fac-` | facilities.csv | 2 |
| program | `prog-` | programs.csv | 3 |
| mechanism | `mech-` | mechanisms.csv | 3 |
| opportunity | `opp-` | opportunities.csv | 3 |
| pathway | `path-` | pathways.csv | 4 |
| case | `case-` | case_studies.csv | 6 |

## Files today

**orgs.csv** holds one row per organization: name, owner/branch, type, parent, location, website, description, POC and review columns. Older link-check columns in this file are no longer used.

**connections.csv** holds one row per link between two orgs: `from_id`, `to_id`, `relationship_type` and `relationship_source`. The allowed types are listed in `pipeline/validate.py` (reports to, partners with, funds, runs, feeds into, operates, provides testing to, transitions to, and others).

**display_names.csv** gives the common name shown on the map (`id`, `display_name`). The official name stays in orgs.csv.

**link_status.csv** is written only by the weekly pull: website status, consecutive failures and final URL.

**sources.csv** (new in Phase 0) is the evidence behind each claim, with one row per claim:

| Column | Meaning |
|---|---|
| id | `src-` ID |
| record_type | org, connection (later: program, facility, ...) |
| record_id | ID of the record the claim is about |
| field | which field or relationship the source supports (`website`, `relationship_type`, `engagement.soldier_ideas`, ...) |
| url | the page that shows it (official source preferred) |
| source_type | official-site, policy, solicitation, press-release, public-report, kumu-seed-2023, other |
| source_title | page title |
| published | date the source was published, if shown |
| checked | date WayPoint last confirmed the page still says this |
| state | verified · unverified · inferred · stale · disputed · unknown |
| confidence | high · medium · low (blank allowed) |
| notes | anything a reviewer needs |

A claim can have several source rows. The best state wins. Every Kumu-era claim starts as `unverified`, except the 111 untyped Kumu links, which are `inferred`. Only a real page check, by the monthly review or by the owner, can move a claim to `verified`. Automation never does it on its own.

## Phase 1 files (live)

**domains.csv** is the controlled list of 20 domains (`id`, `domain`, `includes`, `version`). A change to the list bumps `version`.

**org_domains.csv** maps orgs to domains (`org_id`, `domain_id`, `source_id`), at most 5 per org. Domain tags are a judgement made from the org's pages, so their source state is `inferred`.

**engagement.csv** has one row per researched org. `soldier_ideas`, `unsolicited` and `endorsement_required` are Yes / No / Conditional / Unknown. `eligible` and `stages` are `;`-separated lists from fixed vocabularies. The row also holds `intake_label`, `intake_url`, `notes`, `source_id` and `researched` (date).

**capabilities.csv** has one row per researched org, with Yes / No / Conditional / Unknown for research, engineering, prototyping, testing, funding, experimentation, requirements, acquisition, integration and sustainment.

Every answer other than Unknown has its own `sources.csv` row (`field` = `engagement.<question>` or `capability.<function>`). The row records the page and the exact quote that backs it, and it is `verified` only when that page is on an official site.

## Phase 2 files (Resources)

**facilities.csv** holds one row per facility an org operates: `id` (`fac-`), `name` (as the page prints it), `org_id` (the operating org, which must exist), `facility_type` (lab · range · test site · makerspace · proving ground · other), `location`, `website` (the page that shows it), `description`, `source_id`, `researched` and `review_notes`. An org can have several facilities; a facility has exactly one operating org.

**facility_tests.csv** has one row per test capability: `facility_id`, `test_type` (environmental · electromagnetic and RF · ballistic and live fire · cyber · communications and network · mobility and vehicle · flight and UAS · power and energy · structures and materials · software and integration · human factors and user · CBRN · other), `who_can_use` (`;`-separated, same vocabulary as `engagement.eligible`), `access` (Yes / No / Conditional / Unknown: can an outside innovator use it), `request_label`, `request_url`, `constraints` and `source_id`. A facility lists a test type once.

**facility_domains.csv** maps facilities to the same 20 domains as orgs (`facility_id`, `domain_id`, `source_id`), at most 5 per facility. Domain tags are `inferred`.

**facility_research.csv** records which orgs have been checked (`org_id`, `facilities_found`, `researched`), including orgs where no facility was found, so the backfill knows when it is done.

Every value other than Unknown has its own `sources.csv` row with `record_type` = `facility` and `field` = `facility.exists`, `facility_test.<test type>`, `facility_test.<test type>.access`, `.who_can_use`, `.constraints` or `.request_url`. The row records the page and the exact quote, and it is `verified` only when that page is on an official site. A facility or test is kept only if its quote is on the cited page word for word. A facility must be named on that page.

## Planned files (Phases 3–6)

| File | Holds | Phase |
|---|---|---|
| programs.csv, mechanisms.csv, opportunities.csv | standing programs; funding/contracting instruments; specific calls with status and dates | 3 |
| pathways.csv | development stages and the roles that handle each (requirements owner, technical authority, program office, ...) | 4 |

Each value in these files gets a `sources.csv` row. "Unknown" means no authoritative public answer was found, and it is never turned into "No".

## Phase 3 files (funding)

One Gemini pull per org returns all of that org's funding facts together. Open calls are NOT tracked one by one (owner decision 2026-12-15): each org gets at most one link to the page where it lists its open calls.

**programs.csv** (`prog-` IDs): `id`, `name`, `org_id`, `description` (30 words max), `website`, `source_id`, `researched`, `review_notes`. A named program, fund or office the org itself runs.

**mechanisms.csv** (`mech-` IDs): `id`, `org_id`, `program_id` (blank for an org-level route), `mechanism_type` (SBIR, STTR, OTA / prototype agreement, BAA, grant, cooperative agreement, CRADA, prize or challenge, contract, consortium membership, other), `who_can_apply` (`;` list from the eligible values), `stage` (`;` list from the stage values), `amount` (as printed), `apply_url`, `source_id`, `researched`. Who, stage, amount and apply link are blank unless they have their own quote on the page.

**opportunities.csv** (`opp-` IDs): `id`, `org_id`, `label`, `url`, `source_id`, `researched`. One row per org at most: the page where that org lists its open calls.

**funding_research.csv**: `org_id`, `programs_found`, `researched`. Which orgs have been checked, so the daily backfill knows what is left.

Every value has a `sources.csv` row (record_type `program`, `mechanism` or `opportunity`) with the page quote. A value with no proof is left blank (Unknown), never turned into No.

## Phase 4 files (transition)

One Gemini pull per org returns the routes that org offers for taking work past its current stage. Hand-offs between orgs stay in `connections.csv` (types transitions to, acquires, fields, sustains, feeds into).

**pathways.csv** (`path-` IDs): `id`, `name`, `org_id`, `from_stage`, `to_stage` (both from the stage list, or both blank), `description` (30 words max), `url`, `source_id`, `researched`, `review_notes`. Stages are blank unless they have their own quote on the page.

**transition_research.csv**: `org_id`, `pathways_found`, `researched`. Tracks which orgs were checked, so the daily backfill knows what is left.

Every value has a `sources.csv` row (record_type `pathway`) with the page quote. No proof means blank (Unknown), never No.

## Phase 6 files (Learn)

**cases.csv** One row per case study, told from one public page.
`id` (case-…) · `kind` (`journey` = a success story, `friction` = a documented place people got stuck) · `title` · `stage` (; separated, same stage list as pathways) · `org_ids` (; separated, only orgs the page names) · `what_happened` (plain summary of the page) · `lesson` · `theme` (friction only: Finding the right organization or person, Funding and contracting, Testing access, Approval to test or field, Eligibility and compliance, Transition to a program) · `quote` (verbatim from the page, 200 characters or fewer) · `source_title` · `source_url` · `published` · `source_type` (`official` = government or DoW advisory, `research`, `commentary`) · `author_role` (required for commentary: who is speaking) · `fix` and `fix_url` (optional: what has changed since, with its source) · `source_id` · `checked` · `status` (`proposed` or `approved`) · `review_notes`.
Only `approved` rows reach the site. The owner approves each one. `python pipeline/cases_check.py` (or the Case study check workflow) confirms every quote is on its page word for word. It reads web pages and PDFs.

**stuck_summary.csv** The public result of the anonymous "where did you get stuck" form: `category, count, responses_at_least, updated`. Written only by `pipeline/stuck_summary.py`, which reads counts (never raw answers) from the form's published Summary sheet. Rules enforced in code and by `validate.py`: nothing until at least 10 responses overall; a category appears only with at least 5; the overall number is published rounded down to a multiple of 10. The form is multiple choice only, so there is no free text to publish.
