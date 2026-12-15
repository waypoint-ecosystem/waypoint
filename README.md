# Waypoint

A community-maintained map of the Department of War innovation ecosystem: who the innovation organizations are, what they support, how to engage them, and how they connect.

**Live map:** https://waypoint-ecosystem.github.io/waypoint/  
**Status:** v1. Community-maintained; not an official Department of War website.

## What's here
- `data/orgs.csv`: one row per organization (350 at seed), with description, website, parent org, POC fields and a verification date.
- `data/connections.csv`: links between organizations (431 at seed).
- `data/logos/`: organization logos, mapped in `data/logos/logo_manifest.csv`.
- `data/kumu_seed_full.json`: the full seed snapshot.
- `pipeline/`: scripts that build and refresh the data.
- `CHANGELOG.md`: every data change and decision.

## Source
Seeded from the Kumu "Innovation Ecosystem" map by Zoic Labs (last edited July 2023). Every entry is unverified until it passes the first review.

## Suggest an edit
Use the [suggestion form](https://github.com/waypoint-ecosystem/waypoint/issues/new?template=suggest-edit.yml) or the "Suggest an edit" link on any organization.

## How it stays current
- `pipeline/weekly_check.py` runs every Sunday night: checks every website, watches for renamed or moved pages, and scans news feeds for new innovation organizations.
- It opens a pull request with a report. A routine week (only link status changed: no newly dead links, no renamed pages, no possible new orgs) merges itself; anything else waits for review.
- `pipeline/monthly_fetch.py` runs on the 1st of each month: it downloads the official pages and search results for that month's research batch (50 orgs, 40 connections) in one pass and saves them to the `research-cache` branch. Blocked sites fall back to the Internet Archive's copy, then a web search (Google if `GOOGLE_CSE_KEY`/`GOOGLE_CSE_ID` secrets are set, else DuckDuckGo/Bing).
- Right after the fetch, the "Monthly update" workflow has Google Gemini read the saved batch (`pipeline/monthly_ai.py`, needs the `GEMINI_API_KEY` secret). Plain-code checks keep only POC names, emails and phones that appear word for word on the official page they cite, and only existing org names as parents. It opens one pull request with all POCs, corrections and connection types. No Claude usage. The owner merges it to publish.
- Merging to `main` rebuilds and publishes the site automatically.
