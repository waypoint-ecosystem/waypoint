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

A claim can have several source rows. The best state wins. Every Kumu-era claim starts as `unverified`, except the 111 untyped Kumu links, which are `inferred`. Only a real page check, by the monthly review or by Ray, can move a claim to `verified`. Automation never does it on its own.

## Phase 1 files (live)

**domains.csv** is the controlled list of 20 domains (`id`, `domain`, `includes`, `version`). A change to the list bumps `version`.

**org_domains.csv** maps orgs to domains (`org_id`, `domain_id`, `source_id`), at most 5 per org. Domain tags are a judgement made from the org's pages, so their source state is `inferred`.

**engagement.csv** has one row per researched org. `soldier_ideas`, `unsolicited` and `endorsement_required` are Yes / No / Conditional / Unknown. `eligible` and `stages` are `;`-separated lists from fixed vocabularies. The row also holds `intake_label`, `intake_url`, `notes`, `source_id` and `researched` (date).

**capabilities.csv** has one row per researched org, with Yes / No / Conditional / Unknown for research, engineering, prototyping, testing, funding, experimentation, requirements, acquisition, integration and sustainment.

Every answer other than Unknown has its own `sources.csv` row (`field` = `engagement.<question>` or `capability.<function>`). The row records the page and the exact quote that backs it, and it is `verified` only when that page is on an official site.

## Planned files (Phases 2–6)

| File | Holds | Phase |
|---|---|---|
| facilities.csv, facility_tests.csv | labs, ranges, test sites, makerspaces; test types, access, request route, constraints | 2 |
| programs.csv, mechanisms.csv, opportunities.csv | standing programs; funding/contracting instruments; specific calls with status and dates | 3 |
| pathways.csv | development stages and the roles that handle each (requirements owner, technical authority, program office, ...) | 4 |
| case_studies.csv | publicly documented innovation journeys, every step sourced | 6 |

Each value in these files gets a `sources.csv` row. "Unknown" means no authoritative public answer was found, and it is never turned into "No".
