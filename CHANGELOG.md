# Waypoint seed data: changelog

## 2026-12-16: Checks on pull requests
- New PR check workflow: validate, build (label overlaps must be 0) and a JavaScript syntax check run on every PR that touches data, site or pipeline. It shows a green check or red X on the PR. Decision (owner): it does not block merging, and the owner still merges every PR by hand. Not required in the ruleset because bot PRs opened with the built-in token do not trigger checks and would wait forever.
- Settings review: wiki and Projects tabs to be turned off by hand; license, security policy, PR template, CodeQL, pip pinning and branch cleanup deferred by the owner.

## 2026-12-16: Anonymous form linked
- The "Where did you get stuck? (WayPoint)" Google Form is live (eight multiple-choice answers, no email, no sign-in, no free text) and linked from Learn. Its responses sheet has a Summary tab with counts only, published as CSV. The responses tab stays private.
- Still to do by the owner: set repo variable `STUCK_SUMMARY_URL` to the published Summary CSV link. Until then the monthly Stuck summary workflow skips quietly and Learn shows "not enough answers yet".

## 2026-12-16: Learn goes live: 16 entries approved
- Decision (owner): no per-entry review; approve every entry that passes the quote check.
- Case study check on `main`: 15 of 16 quotes found on their pages. The 16th (Modular Drone Case) was confirmed by hand because the Internet Archive has no copy and army.mil refuses cloud servers.
- All 12 friction entries and 4 journeys set to `approved`; their `sources.csv` rows are now `verified` with the check date.

## 2026-12-16: Case quote fixes after the first check
- First Case study check: 11 of 16 quotes found. Two failed only on a trailing period (the page continues the sentence), so the quotes now stop before it. The STRATFI case text is trimmed to what the page states ($3 million to $15 million per project); the TACFI range, the March 2025 date detail and the count of selected companies could not be confirmed and were removed. The Modular Drone Case quote was confirmed on the live page by hand (the Internet Archive has no copy). Two others (a Proceedings article, a GAO PDF) got HTTP 503 from the archive fallback and are to be rechecked.

## 2026-12-16: Fix monthly update crash
- The Monthly update crashed (`TypeError: 'NoneType' object is not subscriptable`, `monthly_ai.py`) when an org had a POC answer but no usable source page. The archive-copy check added in the archive-copy POC fix assumed a page was always found. It now treats a missing page as "not an archive copy". Cause was my change, not the Gemini quota; the quota message in the same log is separate and harmless (it switches models).

## 2026-12-15: Learn: documented friction
- Case study check: army.mil and afrl.af.mil refuse GitHub servers (HTTP 403), so the check falls back to the Internet Archive copy of the same page and says so.
- Decision (owner): use real, sourced examples of where people got stuck to open the Learn tab, rather than seeding the form with made-up answers. The form results stay visibly separate underneath.
- Decision (owner): commentary appears on the site, labeled, only when a named person or unit is speaking. Unsigned opinion, trade-association advocacy and self-published pieces are left out.
- 12 friction entries drafted from a research pass (government, GAO, Defense Innovation Board, service lessons learned, plus labeled commentary) and held as `proposed`. Each carries its quote, source type, who is speaking, and where a fix exists, what changed.
- `cases.csv` gains `kind`, `theme`, `source_type`, `author_role`, `fix`, `fix_url`. The quote checker now reads PDFs too.
- The anonymous form grows to eight choices: the original six plus "Getting approval to test, fly, connect or field it" and "Contracting and paperwork", because approval was the most common documented friction.
- Learn says what is not covered yet: Space Force units and enlisted Marine Corps voices.

## 2026-12-15: Phase 6 Learn (case studies + "where did you get stuck")
- Decision (owner): case studies come from public sources. Each is checked against its page and approved by the owner before it goes live.
- New **Learn** item in the Resources menu. It shows approved case studies (what happened, the line from the page that backs it, a takeaway, the orgs on the map, a link to the source) and the "where did you get stuck" summary.
- Four case studies are drafted as `proposed` in `data/cases.csv` and stay off the site until the owner sets each to `approved`. Quotes are verified by `pipeline/cases_check.py` (Case study check workflow, on demand and monthly).
- Anonymous form (owner creates it, multiple choice only, no free text). Results are published only with at least 10 responses overall, a topic only with at least 5, and the overall number rounded down to a multiple of 10 so hidden topics cannot be worked out. Advice given to the owner; he left the threshold to my judgment ("unsure, give best advice"). Applied in code in `pipeline/stuck_summary.py` and rechecked by `validate.py`.
- The form's tally reaches the site through a published Summary sheet (counts only). Once the owner sets repo variable `STUCK_SUMMARY_URL` and `CONFIG.stuckForm` in `site/app.js`, the monthly Stuck summary workflow opens a PR with the numbers.

## 2026-12-15: Phase 5 Innovation Navigator (pilot: Communications)
- Decision (owner): print-to-PDF plus downloadable options. The strict Content Security Policy rules out a PDF library, so PDF is the browser's print dialog with a print stylesheet; downloads are Markdown and CSV.
- New **Navigator** button. Four questions (what you have, technology area, who you are, what you need) give the top 10 orgs, a "why it matched" list for each, and next steps. It starts on Communications and says it is a pilot.
- Scoring is plain and visible in the reasons: domain tag, stated eligibility (a mismatch lowers the rank and is shown as a heads-up), stage, soldier and unsolicited ideas, funding programs and routes, open-calls page, facilities, transition routes from your stage, intake page, recently verified. Unknown never counts for or against an org. No new libraries, all in the browser.
- Built on top of the archive-copy POC fix so the two PRs merge in either order.

## 2026-12-15: Archive-copy POC fix
- Decision (owner): a POC taken from an Internet Archive copy older than 6 months is "aging", never verified, and queued for a recheck on the live page. Orgs renamed or merged are flagged.
- New `pipeline/poc_archive.py`. The build shows such an org as Aging at most (6 orgs now: Marine Corps Software Factory, RCCTO, Army Research Institute, Army Futures Command, Marine Innovation Unit, 76th Software Engineering Group). The monthly update no longer marks an org verified on an old archive POC. The weekly audit writes `reports/poc-recheck-queue.csv`, and the Monthly fetch puts those orgs first in its batch, so Gemini rechecks them against the live page first.
- Army Futures Command flagged in `review_notes`: the Army announced in 2025 that Futures Command and TRADOC would merge; check the current name, parent and page.

## 2026-12-15: Backfill reports no longer overwritten by empty reruns
- Fix: a backfill rerun that researched no orgs (for example a rebuild after a merge conflict) used to replace the report with "0 this run". It now keeps the previous report. Applies to the Phase 1 to 4 backfills.

## 2026-12-15: Full legend
- Decision (owner): the legend now explains the map, on phone and desktop: group colors, dot size, connection lines, the gold facility ring (only while the rings are on the map), what Verified / Aging / Stale / Unverified mean, and the counts.
- Decision (owner): unconnected orgs stay drawn at hub size. The legend says they have none yet.
- Desktop still shows it for 25 seconds on load. Phones start with just the tab. Opened by hand, it stays until closed. Opening a filter menu tucks it away.

## 2026-12-15: Phone bottom bar
- Decision (owner): on phones the zoom / Float / Reset bar sat oddly, a row above the bottom. It now shares the bottom line with the Legend tab, and the open legend sits just above it.
- Fix: on phones the search bar and filter rows stopped 20 px short on the right; they now line up with the zoom bar.

## 2026-12-15: Zoom-in intro on first load
- Decision (owner): when the map first loads it starts zoomed out with the whole map small, then eases in to a closer view (about 3 seconds).
- Skipped for reduced-motion settings and for links straight to an org. Any click, scroll, touch or key press on the map stops it where it is. Phone ends a little less close.

## 2026-12-15: Outside DoW filters on their own row
- Decision (owner): the "Outside DoW" filters (Industry & consortia, Academia, State & regional, Allies) sit right under the branch filters instead of running across the map on the same row. Desktop only; phones keep the single swipeable row.
- Decision (owner): Where to test, Funding, Transition and Facilities layer move into one **Resources** menu. Its label shows which one is on.
- Decision (owner): the legend bar (bottom left) shows for 25 seconds, then slides left into a small **Legend** tab that brings it back. It won't hide while the pointer or keyboard is on it, and the arrow hides it right away.

## 2026-12-15: Phase 4 Transition
- Decision (owner): build order is 4, then 5, then 6, as separate PRs. The Navigator pilot (Communications) waits until the Funding and Transition data has landed.
- New data files `pathways.csv` and `transition_research.csv`, validator checks, schema section, `path-` IDs, and `sources.csv` rows for every value. Same quote rule: no quote on the page means blank.
- New `pipeline/phase4_backfill.py` and `phase4-backfill.yml` (daily 6:43 AM ET, Gemini, both keys, PR `backfill-phase4`, one pull per org, stops when every org is checked). Orgs that already have a hand-off link go first. Offline fake-Gemini test: an invented stage, a stage with no quote and a name not on the page were all dropped.
- New **Transition** button: pick your stage to see routes that start there, or see the 9 hand-offs already on the map. Opening one panel closes the others.
- Fix: the first connection page check (PR #38) reported all 11 rows as "no proof" because Gemini key 1 hit its daily limit and nothing was answered. The script now reports such rows as "not checked", and that report is marked void. It must be rerun after the daily limit resets.
- Fix: `phase3-backfill.yml` pointed its PR body and add-paths at the Phase 2 report (`backfill2-latest.md`); now `backfill3-latest.md`. The run already in progress started with the old file, so its PR may carry the Phase 2 report as its body.

## 2026-12-15: Page check on the 11 flagged connections, monthly status task
- Decision (owner): run the one-off Gemini page check on the 11 flagged connections (#18, #20, #23, #32, #33, #40, #44, #45, #50, #51, #60). The owner's decisions stay applied; the check only reports.
- New `pipeline/connection_check.py` and `connection-check.yml` (manual start, Gemini, no Claude usage). It reads both orgs' pages and keeps a finding only if its quote is on the page word for word and the page names both orgs. It never edits data; it opens one report PR. Result per row: confirmed, different, or no proof ("no proof" is not "No").
- Scheduled task created: **WayPoint monthly PR check**, 2nd of each month at 10:23 AM Eastern, light read-only status of open PRs and the Monthly fetch, Monthly update, Weekly and Deploy site runs. Only the monthly task, per the owner (no Monday one).

## 2026-12-15: Phase 3 Funding
- Decision (owner): open calls are a clickable link to the page where each org lists its open calls, not individual calls.
- Decision (owner): everything pulled for one org comes in one pull. One Gemini call per org returns its programs, funding mechanisms and its open-calls page together.
- Consequence: no weekly SBIR.gov / DSIP / SAM.gov feed is built, so no `SAM_API_KEY` is needed. Open-calls links are covered by the same page checks as other links.
- New data files: `programs.csv`, `mechanisms.csv`, `opportunities.csv` (one open-calls link per org), `funding_research.csv`. Validator checks, schema section and `sources.csv` rows for every value. Same quote rule as before: a value without its quote on the cited page is left blank.
- New `pipeline/phase3_backfill.py` and `phase3-backfill.yml` (daily, Gemini, both keys, one open PR `backfill-phase3`, stops when every org is checked; starts right after this merges). Offline fake-Gemini test: an invented program, a bad mechanism type, a bad who value and a bad stage quote were all dropped.
- New **Funding** button: orgs with funding info, each with an **Open calls page** link, programs and routes (route, who can apply, stage, amount, how to apply). Filters: search, route, who, stage, has an open-calls page. Funding also shows on the org card. The tab is empty until the first backfill PR is merged.

## 2026-12-15: Phase 2 data cleanup
- Decision (owner): fix the questionable Phase 2 facility rows now.
- Removed Scranton and Iowa Army Ammunition Plants: the cited page was the generic army.mil home page with no facility or test information. Their domain tags and source rows went with them. 91 facilities remain.
- Retyped from "other" using each row's own description: UMass Lowell FDC, HQ FDC, Defense FDC, NextFab and America Makes facility to makerspace; SKYDOME, Autonomous Systems Development Facility and PEARL Microgrid to test site; Lincoln Laboratory Supercomputing Center to lab.
- Flagged in `review_notes` for a page recheck: CIRPAS and Advanced Manufacturing Center (identical descriptions under one org), the two NCAMS rows (same name under two orgs), and the Doolittle Institute row (kept as its own collaboration space).

## 2026-12-15: Phase 2 part 2, Where to test and the facilities layer
- Decision (owner): finish Phase 2 now. Data and research were merged earlier (facilities, test capabilities, domains).
- New **Where to test** panel (button next to List view): 93 facilities with test type, who can use it, access (Yes, Conditional, No, or "Access not stated"), constraints, request link, location, and a Verified or Unverified badge with the date and a link to the official page. Filters: search, test type, domain, facility type, access. Orgs whose facilities match are ringed on the map and the map zooms to them.
- New **Facilities layer** button: rings every org that has a facility and dims the rest. The org card now lists that org's facilities and test capabilities.
- "Access not stated" means Unknown. It is never shown as No. Nothing is shown as verified unless the source row is verified.
- Build adds `facilities` to `waypoint.json` (only http(s) links pass). No new libraries and no workflow changes, so the strict Content Security Policy is unchanged. Floating map and phone layout unchanged; phone shows the panel as a bottom sheet.

## 2026-12-15: Name cleanup, unconnected orgs at hub size, last four connection decisions
- Decision (owner): remove every personal name from the repo text. Docs, workflow comments, pipeline messages and reports now say "the owner". Data files are untouched. Past commits and merged PR text still carry the name, because the "Protect main" ruleset forbids rewriting history.
- Decision (owner): orgs with no connections stay unconnected but are drawn at hub size (same on the build side and in the browser, so label boxes still match). Now JRAC joins DIANA and OrthoWorx in that row below the map.
- Applied the four held connection decisions: #18 removed NASC-CMG and added ATI runs NASC; #20 now SOSSEC runs SCCI; #44 now DASD(TRAC) sponsors Geophysical Detection of Nuclear Proliferation; #51 removed JRAC-USD(R&E). Each new or changed claim is an `unverified` owner-decision row in `sources.csv`. 424 connections.
- Rows #23, #32, #33, #40, #45, #50, #60 stay "partners with".

## 2026-12-15: Floating map (like the original Kumu map)
- Decision (owner): the map should behave like the Kumu original: a round "moving globe" where you can click, hold and drag an org out of the way. Settle and stop (no constant drifting), and a dropped org stays where it is released.
- Drag any org and the orgs it is linked to follow, as if the links were springs. Label boxes push each other apart, so labels still don't overlap. About 6 seconds after you let go everything is still and the animation stops.
- New buttons next to the zoom controls: **Float on/off** (off locks the orgs, as before) and **Reset** (puts every org back in its original place). Float starts off for anyone whose device is set to reduce motion.
- The built layout is now round (same scale in x and y) instead of stretched wide. The orgs with no connections sit in a row just under the map.
- Checked in a headless browser: 0 overlapping labels at load and after a drag has settled; drop position kept; Reset returns every org to within 0.001 px; no console errors. Not yet tested on a real phone with touch.

## 2026-12-15: Map layout fix for orgs with no connections
- Problem: after the connection review, DIANA and OrthoWorx had no connections left. The spring layout throws unconnected nodes to the far edges, and the map was scaled to fit them, so the other 345 orgs were squeezed into a narrow vertical column.
- Fix: orgs with no connections are left out of the spring layout and placed in a row below the map. With none unconnected the layout is the same as before. The label-overlap check still passes (0 overlaps).
- Open (owner): DIANA and OrthoWorx still need a connection, or are left unconnected on purpose.

## 2026-12-15: Connection review applied (54 of 65), Rogue Blue spelling
- Decision (owner): applied from the connection review sheet. 54 of the 65 questionable connections are settled in this PR. The other 11 are held for a Gemini page check: #18, #20, #23, #32, #33, #40, #44, #45, #50, #51, #60. Record of every change: `reports/connection-decisions-2026-12-15.csv`.
- **Reversed and typed** (29): 13 accepted from the monthly update's suggestion, 9 manager-runs-consortium links (ATI, DefenseWERX, SOSSEC run their consortia and hubs), and 7 where the sponsor sponsors the lab or center (ARL:UT, ARLIS, IDA, Aerospace, CNA, AIRC and the NGA consortium).
- **Retyped in place** (1): Innovation and Modernization Patuxent River is a component of NavalX.
- **Removed** (5): DIANA to SecDef (a NATO body), Wright Brothers Institute to NSWC Crane, OrthoWorx to NSWC Crane, C5 to DCSA, JRAC to USD(R&E). **Added** (1): ATI runs AMTC, replacing the Consortium Management Group link. There are now 425 connections.
- **Kept as "partners with"** (19). The note on each now says the owner chose to keep it.
- Evidence: every changed or added connection has a new `sources.csv` row marked `unverified`. These are the owner's decisions, not page proof, so nothing is `verified`.
- Spelling: "Rouge Blue" is now "Rogue Blue" (same ID, `elem-6hOW3eZy`).
- Layout fix: the collision pass that keeps labels from overlapping stopped after 3,000 rounds, which was not enough once the connections changed (123 overlaps). It now allows up to 12,000 rounds and still stops as soon as nothing overlaps (0 overlaps, about 18 seconds).

## 2026-12-15: Phase 2 (Resources), data and research
- Decision (owner): Phase 2 ships as two PRs. This is the first, data and research with no site changes. The facilities map layer and the Resources tab follow in a second PR.
- New data files: `facilities.csv`, `facility_tests.csv`, `facility_domains.csv` and `facility_research.csv` (which orgs have been checked). Facility types: lab, range, test site, makerspace, proving ground, other ("proving ground" added by the owner). See `docs/schema.md`.
- New "Phase 2 backfill" workflow (`phase2-backfill.yml`, daily 5:43 AM ET, and right after this is merged). Gemini reads each org's own pages for facilities the org operates and what can be tested there. Same quote rule as Phase 1: a facility is kept only if its quote is on the cited page word for word and the page names the facility; a test, its access, who can use it and its constraints each need their own quote, otherwise they stay Unknown. Orgs with testing capabilities go first. Results pile up in one PR (`backfill-phase2`). It stops when every org has been checked.
- `validate.py` now checks the Phase 2 files: known orgs, facilities and domains, allowed values, existing sources, web-only links, and no code in text.
- No facilities are in the data yet. The 2023 Kumu seed has none, so every facility comes from the backfill.

## 2026-12-14: Cleanup, faster connection review, link preview, visitor counts, Partners split
- **Partners split (owner: "I don't want it misunderstood as WayPoint partners").** The 18 non-DoW orgs are now in four filters under an "Outside DoW" label: Industry & consortia (7), Academia (5), State & regional (5) and Allies (1, NATO DIANA). Where these orgs had no org type, one was filled in from general knowledge and flagged for confirmation. The monthly research treats the four as one pool.
- **Duplicates merged** (`pipeline/merge_orgs.py`): Indiana Innovation Institute, Office of Small Business Programs and Systems Engineering Research Center each had an empty second copy. Connections were moved to the kept record. There are now 347 orgs.
- **Websites.** 7 orgs that had "none" as their website are now blank and flagged for research. DEVCOM C5ISR Center now points to c5isrcenter.devcom.army.mil instead of the Armaments Center's site. 24 orgs that share a website with another org are flagged in `review_notes` for the monthly research.
- **Connection review sped up.** The Monthly fetch can now be run by hand with bigger batches ("Run workflow" in Actions: orgs per group, connections). The run right after this change is merged retypes every remaining placeholder connection (71) in one pass, then the monthly update opens its PR as usual.
- **Navy news feed fixed.** It now uses navy.mil's current feed address (Site=1067), taken from the Navy's RSS page.
- **Link preview.** Pasting the WayPoint link into Teams, Outlook, Signal or a text now shows the logo, title and "Who's who in DoW innovation, and how to reach them."
- **Visitor counts (GoatCounter).** Free, no cookies, no personal data. It counts page loads and which org cards get opened, skips browsers with "Do Not Track" on, and sends to the `waypoint-eco` GoatCounter account.
- Decision (owner): WayPoint gets unveiled once every phase is complete.

## 2026-12-14: Filter menus fit the screen
- The Domain, Stage, Soldier-ideas and Type menus now stop above the bottom of the screen and scroll inside, instead of running off the page on shorter screens (the owner had to zoom out to 90% to reach the bottom). Each menu is sized to the space actually available when it opens, so it works when the filter row wraps onto two lines in narrower windows.

## 2026-12-14: Project email signature
- Signature for waypoint.ecosystem@gmail.com: logo, "WayPoint / Innovation ecosystem map", site link and "Suggest an edit" link. Kept minimal by the owner's call: no personal name, no "DoW", no CUI or independence lines. The HTML is in `brand/email-signature.html`, and the logo is served from the site at `assets/email/waypoint-signature-logo.png`, so Gmail can load it by link.

## 2026-12-14: Security hardening
- Browser lockdown (Content Security Policy): the site only runs its own scripts and loads its own fonts, images and data. Nothing from other sites can run in the page.
- Only real web links (http/https) and real email addresses become clickable. Anything else in the data shows as plain text.
- All GitHub Actions are pinned to exact commit IDs, so a hijacked update to an outside Action can't run in WayPoint's workflows. Dependabot (`.github/dependabot.yml`) opens a weekly PR when a pinned Action has a new release.
- `validate.py` stops a deploy if any published text holds HTML tags, script links (`javascript:`), event handlers, a malformed POC email, or a non-web intake link. Tested with a planted `<img onerror>`: the deploy was blocked.

## 2026-12-14: Updates show up right away on phones
- The owner's iPhone kept showing the old layout after the phone fix went live. Every deploy now stamps the page's style and script links with that deploy's version, and the map data is always fetched fresh, so browsers can't keep showing an old copy.

## 2026-12-14: Phone layout, org card as a bottom sheet
- The owner: on phones the org card covered almost the whole screen. Now, on screens 860 px wide or less, it opens as a short sheet (42% of the screen) with the map still visible above it, and the selected org is parked in the visible strip of map. Swipe up, tap the handle, or scroll the card to open it fully. Swipe down to shrink it, then swipe down again to close. Desktop is unchanged.

## 2026-12-14: Phase 1 backfill at full speed
- Decision (owner): "have those geminis both run to fill as much as they can now."
- Both Gemini keys now work at the same time, each paced on its own, while org pages download 8 at a time. There's no daily batch cap: each run keeps going until every org is done, both keys hit Google's daily limit, or a 320-minute time budget runs out. Whatever is left continues on the next daily run.

## 2026-12-14: Phase 1, discovery (domains, how to engage, what each org offers)
- Domains (owner): 20 in `data/domains.csv`. These are the brief's 10, plus Counter-UAS, Space and Medical, plus PNT & navigation, Software & DevSecOps, Training & simulation, Mobility & platforms, Weapons & effects, CBRN & force protection, and Quantum & microelectronics.
- New data files: `org_domains.csv`, `engagement.csv` (accepts Soldier ideas, unsolicited proposals, endorsement needed, who can engage, stages, where to start) and `capabilities.csv` (10 functions). Every answer is Yes / No / Conditional / Unknown. Unknown is never turned into No.
- "Phase 1 backfill" workflow runs daily (09:43 UTC) and starts as soon as this is merged. Gemini reads each org's own pages (saved Monthly fetch pages, plus "work with us / industry / submit" pages on the org's site, plus one web search). Plain code keeps an answer only if Gemini quotes the cited page and the quote is on that page word for word. 80 orgs a day in audit-queue order, adjustable with repo variable `BACKFILL_BATCH`. A second key (`GEMINI_API_KEY_2`) is used when the first hits its daily limit. Results pile up in one PR (`backfill-phase1`) that carries forward until merged. It stops when every org is done.
- Map: new Domain, Stage and Soldier-ideas filters (with "researched so far" counts). The map refits to the filtered orgs.
- Org card: Technology domains (clicking one filters the map), How to engage (each answer links to its source, and hovering shows the quote), a "Start here" intake link, and a What they offer grid. Orgs not researched yet say so.
- Compare: "+ Compare" on any card, up to 4 orgs, in a side-by-side table.
- `validate.py` now checks the Phase 1 files: known orgs and domains, allowed values, and existing sources.
- Drawer and list view end above the taller footer.
- Both suggestion forms (Google Form and GitHub) now lead with a bold "PUBLIC INFORMATION ONLY. NEVER SUBMIT CUI." warning and end with a required "public information only" confirmation box.

## 2026-12-14: Phase 0, foundation for the roadmap
- Decision (owner): build all roadmap phases, 0–6 (`docs/roadmap.md`), from the product assessment brief. Defaults in use until changed: the brief's 10 domains, Communications as the Navigator pilot, logos stay up (removal on request), daily Gemini backfill in Phase 1, SBIR.gov/DSIP for funding, one PR per phase.
- `data/sources.csv`: evidence for every claim (record, field, URL, source type, checked date, state, confidence). Seeded with 3,092 rows tagging every Kumu-era claim as `unverified`, and the 111 untyped links as `inferred`. Nothing is marked verified by automation.
- `pipeline/ids.py`: new IDs for every record type (`elem-`, `conn-`, `src-`, `prog-`, `fac-`, ...), checked against all data files so none repeat.
- `pipeline/validate.py` runs before every deploy and stops it on duplicate IDs, links to missing records, or bad states/types.
- `pipeline/audit.py` writes `reports/audit-latest.md` and the work list `reports/audit-queue.csv` (highest priority first). It refreshes with every weekly pull.
- Audit findings: 0 of 350 orgs verified; 111 placeholder connections; no POCs yet; 46 orgs missing a core field; 7 orgs had the word "none" as their website (now treated as no website on the map); 3 possible duplicate pairs; 26 orgs share a website with another org (e.g. DEVCOM C5ISR Center lists the Armaments Center's site).
- Footer now says: independent project, not affiliated with or endorsed by the U.S. Army or DoW; public sources only, never submit CUI. The GitHub suggestion form carries the same CUI warning.
- Added `docs/schema.md`, `docs/data-policy.md`, `docs/roadmap.md`.

## 2026-12-14: v1 seed pulled from Kumu
- Source: Kumu "Innovation Ecosystem" map by kumu.io/ZoicLabs (embed 7f88755d98bce85a79766bfb5f5a92c3). Last edits in source: 2023-07-27.
- Pulled 359 elements, 438 connections, 337 logos, plus map settings.
- Removed 7 unnamed elements (and their 7 connections).
- Merged "Hanger 18" into "Hangar 18" (typo duplicate).
- Merged "Office of Small Business Programs (OSPB)" into "(OSBP)" (acronym typo duplicate).
- Result: 350 orgs, 431 connections, 336 logo files. One logo was a third-party image-search link and was skipped.
- Added Waypoint columns: data_issues, verified, verified_date, poc_name, poc_title, poc_email, poc_phone, logo_file.
- Every row is unverified until the first link-check and review pass.

## 2026-12-14: Decisions
- Name: **WayPoint**.
- Hosting: public GitHub repo `waypoint-ecosystem/waypoint` on GitHub Pages, $0 budget.
- POC fields: full name, title, email and phone for every org.
- Branch filter: OSD offices (R&E, A&S, I&S, CDAO, etc.) roll up into "OSD / Joint" at the top level; detail stays on each org card.
- Relationship types: reports to, funds, runs, partners with, feeds into.
- POC research order: no branch priority.
- Weekly pull: Sunday night. Approver: the owner only.
- Suggestions: Google Form on the project Gmail plus a GitHub issue form.
- Background: option F, three-quarter topographic contours with a faint map grid on soft black (upper left left open for the title and search). Modern full-screen map layout with floating panels.

## 2026-12-14: Logo
- Logo: concept D, "Topo fold": three-panel splayed folded map with contour lines and a waypoint diamond on the right panel's hilltop. Original artwork generated for WayPoint.
- Files in `brand/`: full logo and simplified small logo (header, icons), each in currentColor, dark (#e9eee9) and light (#29352f) versions, plus PNG renders and favicon.svg.

## 2026-12-14: v1 build
- Phase 1: added `branch_group` (Army, Navy / USMC, Air Force / Space Force, OSD / Joint, Partners). Connections typed automatically: 320 "reports to" from Kumu's parent field, 111 "partners with" by default (flagged for review in `relationship_source`).
- Phase 2: static site in `site/` (Cytoscape.js map with a precomputed layout, search, branch and type filters, list view, org card, freshness badges, shareable links like `#/org/<id>`, phone layout).
- Phase 3: GitHub Actions. `pages.yml` deploys on every merge; `weekly.yml` runs Sunday ~11:17 PM Eastern and opens a review pull request.
- Phase 4: GitHub issue form for suggestions. Google Form to follow.
- Fixed "3rd Infantry Divison" typo from the Kumu source.
- Map layout: labels wrap at 170 px and a collision pass separates every node and label (0 overlaps at build time).
- Fixed 9 orgs where Kumu had mission statements in the acronym field; that text moved into the description.
- Background contours and grid turned down to about half strength so names and connection lines read cleanly over them. Footer now sits on a solid panel.
- Suggestion form live on the project Gmail (Google Forms, no sign-in needed); every "Suggest an edit" link now points to it. GitHub issue form stays as a backup.
- Added `poc_source`, `verified_by`, `review_notes` columns for the monthly research pass.
- Display names: 119 orgs that showed as acronyms now use their common name (e.g. "Army Research Institute", not "ARI" or the full official title). Stored in `data/display_names.csv`; the full official name still shows on each org card. Search matches the common name, the official name and the acronym.
- Weekly pull now writes its results to `data/link_status.csv` instead of `data/orgs.csv`, so the weekly and monthly PRs never edit the same file and can't conflict. The old link columns in orgs.csv are no longer used.

## 2026-12-14: Automation: one-pass monthly fetch, weekly auto-merge
- Added `pipeline/monthly_fetch.py` and the "Monthly fetch" workflow (1st of each month, 06:17 UTC; also runs once when this is merged). Pulls the whole monthly batch in one pass on GitHub's servers: each org's home page, leadership/about/contact pages and a leader/contact web search, saved to the `research-cache` branch (never published).
- Fallbacks for sites that block bots (98 blocked and 48 timed out on the first weekly run): Internet Archive copy, then web search. Google search is used if `GOOGLE_CSE_KEY` and `GOOGLE_CSE_ID` repo secrets exist; otherwise DuckDuckGo, then Bing.
- Monthly update now works from the saved batch and opens one PR, with live web lookups only to fill gaps.
- Weekly pull auto-merges routine weeks (`pipeline/weekly_guard.py`): only when the PR touches nothing but link status, fingerprints and reports, with no newly dead links, no renamed/moved pages and no possible new orgs. Otherwise the PR stays open with a comment saying why. Decision: the owner, 2026-12-14 ("if GitHub has an auto feature why would we not do it").

## 2026-12-14: Monthly update runs on Gemini in GitHub Actions
- New "Monthly update" workflow runs right after each Monthly fetch: Google Gemini (free tier, newest Flash model the key can use; set repo variable `GEMINI_MODEL` to pin one) reads the saved pages and returns POCs, corrections, connection types and display names. No Claude usage.
- Checks in plain code before anything is written: every POC name, email and phone must appear word for word on the saved page it cites (if the named person fails, the whole POC is dropped); verified only when an official page confirms the core details; parent must be an existing org; a new website must have loaded; name changes are always listed for the owner. Reversed-direction links are marked questionable, not flipped.
- Opens one PR (`monthly-update-YYYY-MM`). Never merges itself.
- Note: Gemini's free tier may use what's sent to improve Google products. Only public web pages and this public dataset are sent.
- Fixed `data/display_names.csv`: 4 names with commas were not quoted, so the map showed "Army Acquisition" and "Energy" instead of the full names.

## 2026-12-15: Monthly update
- Orgs researched: 50
- Orgs verified: 22
- POCs added: 13
- Data corrections: 27
- Connections typed: 18
- Questionable connections: 22
- Display names added: 45
- POC values dropped (not on page): 1
- Orgs not verified: 28
- Done by Gemini (`gemini-3.5-flash-lite`) in GitHub Actions from the saved batch; details in `reports/monthly-2026-12.md`.

## 2026-12-15: Monthly update
- Orgs researched: 50
- Orgs verified: 27
- POCs added: 13
- Data corrections: 25
- Connections typed: 28
- Questionable connections: 43
- Display names added: 12
- POC values dropped (not on page): 0
- Orgs not verified: 23
- Done by Gemini (`gemini-3.5-flash-lite`) in GitHub Actions from the saved batch; details in `reports/monthly-2026-12.md`.

## 2026-12-15: Monthly update
- Orgs researched: 50
- Orgs verified: 25
- POCs added: 14
- Data corrections: 11
- Connections typed: 0
- Questionable connections: 0
- Display names added: 0
- POC values dropped (not on page): 0
- Orgs not verified: 25
- Done by Gemini (`gemini-3.1-flash-lite`) in GitHub Actions from the saved batch; details in `reports/monthly-2026-12.md`.

## 2026-12-16: Monthly update
- Orgs researched: 50
- Orgs verified: 15
- POCs added: 14
- Data corrections: 28
- Connections typed: 0
- Questionable connections: 0
- Display names added: 17
- POC values dropped (not on page): 1
- Orgs not verified: 35
- Done by Gemini (`gemini-3.1-flash-lite`) in GitHub Actions from the saved batch; details in `reports/monthly-2026-12.md`.

## 2026-12-16: Monthly update
- Orgs researched: 50
- Orgs verified: 15
- POCs added: 14
- Data corrections: 8
- Connections typed: 0
- Questionable connections: 0
- Display names added: 0
- POC values dropped (not on page): 0
- Orgs not verified: 35
- Done by Gemini (`gemini-3.1-flash-lite`) in GitHub Actions from the saved batch; details in `reports/monthly-2026-12.md`.

## 2027-01-01: Monthly update
- Orgs researched: 50
- Orgs verified: 9
- POCs added: 12
- Data corrections: 20
- Connections typed: 0
- Questionable connections: 0
- Display names added: 7
- POC values dropped (not on page): 0
- Orgs not verified: 41
- Done by Gemini (`gemini-3.5-flash-lite`) in GitHub Actions from the saved batch; details in `reports/monthly-2027-01.md`.
