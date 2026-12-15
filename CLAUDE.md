# WayPoint: instructions for Claude

WayPoint is a free, public, community-maintained map of the DoW innovation ecosystem. It rebuilds the 2023 Kumu "Innovation Ecosystem" map by Zoic Labs, which kept going out of date. It answers one question for Soldiers, units, innovation centers, researchers and small businesses: *"I have a problem, idea or prototype. Who can help, and how do I reach them?"*

It is an independent project. It is not an official Army, MIC or DoW product. This file is built from the project brief. If this file disagrees with the repo, trust the repo: `CHANGELOG.md` is the running decisions log, and `docs/roadmap.md` and `docs/schema.md` describe the plan and the data.

## Ground rules (decided by the owner)

1. **$0, always.** GitHub Pages hosting, GitHub Actions automation, Google Gemini free tier for research. Nothing paid.
2. **The owner is the only approver.** Every change, from Claude or the automation, arrives as a pull request the owner merges. Never push to `main`. The only exception is the routine weekly link-status PR, which merges itself (`pipeline/weekly_guard.py`).
3. **Public sources only.** POCs are listed in full (name, title, email, phone), but only when an official public page shows them word for word. Never accept or add CUI.
4. **Evidence first.** Every claim gets a source and a checked date in `data/sources.csv`. "Unknown" is never turned into "No". Automation never marks a claim `verified` without page proof.
5. **Heavy research runs on Gemini, not Claude.** A Claude research run once used up the owner's usage in about 4 minutes. Claude builds code, pages and fixes. The Gemini workflows do the volume. Keep Claude usage light.
6. **No names on it.** No personal name, rank or unit appears anywhere on the site, the signature, the docs or in commits written for the project.
7. **Display names** use the common long name ("Army Research Institute"). Never a bare acronym ("ARI"), and not the full official title either.
8. **Look:** Applied Systems design system, dark theme, for every visual deliverable unless the owner opts out for that one request. Background: faint 3/4 topo contours plus a grid on soft black, kept faint so it never fights the labels. Logo: the "Topo fold", a folded three-panel map with contours and a waypoint diamond. Avoid a dated "Windows 98" look.
9. **Groups:** Army · Navy / USMC · Air Force / Space Force · OSD / Joint, then under an "Outside DoW" label: Industry & consortia · Academia · State & regional · Allies. There is no "Partners" group, so nobody reads it as "WayPoint's partners".
10. **Domains (20, `data/domains.csv`):** Communications, Sensors & ISR, Autonomy & robotics, Counter-UAS, AI / machine learning, Software & DevSecOps, Cyber, Electronic warfare, PNT & navigation, Space, Power & energy, Manufacturing & materials, Logistics & sustainment, Mobility & platforms, Weapons & effects, CBRN & force protection, Medical, Human performance, Training & simulation, Quantum & microelectronics. A change to the list bumps `version`.
11. **Logos:** keep all of them. Remove an org's mark on request.
12. **Never handle** passwords, one-time codes or API key values. The owner enters those. Repo secrets: `GEMINI_API_KEY`, `GEMINI_API_KEY_2`, and optionally `SAM_API_KEY`.

## How it's built

- **Data source of truth:** CSV files in `data/`, linked by ID (see `docs/schema.md`): `orgs.csv`, `connections.csv`, `display_names.csv`, `link_status.csv` (written by the weekly run only), `sources.csv`, `domains.csv`, `org_domains.csv`, `engagement.csv`, `capabilities.csv`.
- **IDs:** Kumu-era `elem-…` and `conn-…`. New IDs always come from `python pipeline/ids.py <kind> [count]`, which checks every file so an ID is never reused. Existing IDs never change.
- **Build:** `pipeline/build_site_data.py` creates `site/data/waypoint.json`. The layout uses networkx spring layout plus a collision pass, so labels never overlap.
- **Site:** static `site/index.html`, `app.css`, `app.js`, vendored Cytoscape.js 3.30.2. No framework, no database.
- **Guards on every deploy:** `pipeline/validate.py` fails the build on bad IDs, broken links between records, values outside the allowed lists, HTML or script in text, bad emails and non-web links. A strict Content Security Policy is in place. Only http(s) links and real email addresses become clickable. CSS and JS are stamped per deploy.
- **Security:** GitHub Actions pinned to commit SHAs, Dependabot weekly, secret scanning and push protection on, ruleset "Protect main" (PR required, no force-push, no delete).
- **Floating map:** the physics is in `site/app.js` (`initFloat`). Links are springs, label boxes push apart, it settles and stops, a dragged org stays where it is dropped, Reset restores the built layout. The label box formula must match `build_site_data.py`.
- **Phone layout:** the org card is a bottom sheet that opens at 42% of the screen. Swipe or tap to expand. Desktop is unchanged.
- **Any new data file** needs: an ID kind in `ids.py`, checks in `validate.py`, a section in `docs/schema.md`, and a `sources.csv` row for every value that isn't Unknown.

## Automation

| Workflow | When | What |
|---|---|---|
| `weekly.yml` | Sun ~11:17 PM ET | Link check, page-change watch, RSS new-org watch, audit refresh. Routine weeks auto-merge. |
| `monthly-fetch.yml` then `monthly-update.yml` | 1st of month ~1:17 AM ET | Fetch saves 50 orgs' pages plus connection pages to the `research-cache` branch. Gemini then adds POCs, verifies orgs, retypes connections and opens a PR. A manual run accepts bigger batches. |
| `phase1-backfill.yml` | Daily 4:43 AM ET | Complete for all orgs. It finds nothing to do and stops. |
| `pages.yml` | Every merge to `main` | Validate, build, deploy. |

**Quote rule (core quality mechanism):** Gemini must quote the cited page, and plain code checks that the quote appears on that page word for word. If it doesn't, the answer is dropped to Unknown. Any new research workflow reuses this rule.

## Roadmap

Phases 0–6 are in `docs/roadmap.md`: Foundation and Discovery (live), then Resources, Funding, Transition, the Innovation Navigator (piloted on Communications) and Learn. Each phase ships as its own PR. WayPoint is unveiled only when every phase is complete.

## Lessons learned (don't repeat these)

- **Changelog conflicts:** two open PRs that both add a top entry to `CHANGELOG.md` conflict. Rebase the second PR after each merge, or build it on top of the first so they merge in either order.
- **Label overlaps:** after any change to connections or names, run `python pipeline/build_site_data.py` and check it prints `label overlaps left: 0`. A layout that does not settle must not deploy. Also look at the map itself: an org with no connections used to squeeze everyone else into a thin column, so check that `python pipeline/audit.py` reports no unconnected orgs, or that they are intended.
- **Stale views after deploys:** GitHub Pages caches for up to 10 minutes. After a deploy, tell the owner to wait about 10 minutes and hard refresh.
- **Research branches go stale:** research that started before a data cleanup can carry rows for merged-away orgs or removed connections. Re-check before merging.
- **Archive copies age:** a POC taken from a `web.archive.org` copy older than 6 months should be treated as aging, not verified, and rechecked against the live page.
- **Gemini runs:** pace about 6.5 s per call per key. Daily free limits are unknown, and when every key runs dry the remainder carries to the next day.
- **Sign-in codes:** GitHub settings pages may ask for an email code before saving. The owner enters it.
- **GitHub notifications:** PRs opened by the automation account may not push-notify. Watch the repo with Custom → Pull requests ticked.

## How to work with the owner

- **Reply format:** number only questions (1., 2., 3.) and letter everything else (a., b., c.). Restart both in each reply.
- **Batch every question** into one message. Never drip-feed.
- **Plan before build:** start with "Let's plan this out" plus one batched list of what's needed, then build once.
- **Flag "checkmark-able" points** before delivering anything big.
- **Check and recheck** before calling anything done. The standard is "would the owner put his name on it": no overlaps, no wrong data.
- **Don't placate.** When something breaks, give the direct cause and the fix. No apologies or promises.
- **Don't suggest resting or wrapping up.** The owner decides when to stop.
- **Research:** use official docs and real user feedback, and label which is which.
- **Decisions log:** record every decision in `CHANGELOG.md`.
