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
- It opens a pull request with a report. Nothing goes live until it's merged.
- Merging to `main` rebuilds and publishes the site automatically.
