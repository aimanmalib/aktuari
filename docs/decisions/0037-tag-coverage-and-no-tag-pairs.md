# 0037 — Tag coverage by status, and no findings against the no-tag group

Status: accepted · 2026-12-08

## Context

The findings rule (ADR 0016, ADR 0029) compares groups on the share inactive, or the share active, of every listed
asset. Tag groups are formed from the tags `info` returns. At the snapshot of 2026-12-07 those tags do not cover the
listing statuses alike: 6,938 of the 7,754 active assets carry one of the method's listed tags (89.5%), against 9,866
of the 29,917 untracked (33.0%) and 32 of the 1,751 inactive (1.8%). Within one year added the gap stays: 2021 active
89.7% against untracked 30.6%, 2022 active 83.0% against untracked 9.4%.

So "No listed tag" is mostly a group of untracked and inactive assets, and a pair such as "a tag group against No
listed tag" passes the rule because of tracking, not because of the tag. Two of the five year findings and one of the
two inactive-share findings were such pairs, and they stood next to the life-table results that do not depend on tags.

## Decision

- `aktuari.year_findings.tag_coverage` counts, for each listing status, how many assets carry a listed tag, overall
  and by year added. The model keeps it as `year_findings.tag_coverage`; `tools/recompute_years.py` counts it again
  from the raw `map` and `info` bodies.
- `findings.exclude_groups` in `config/aktuari.json` (now `["tag:no-tag"]`) names groups that are never one side of
  a finding, for both the inactive-share findings and the year findings. The recount applies the same list and checks
  that no published finding uses an excluded group.
- `/dapatan/` opens with the life-table chain findings (ADR 0031) and the fate finding, then the chain pairs within one
  year, then a section "Tags mostly mark tracked assets" with the coverage table and the tag pairs that still pass the
  rule, under that caveat, then the inactive-label section.
- The home page shows the first life-table chain finding and the fate finding (`site.home_findings` = 1 life card).
  Without a life table it keeps the year findings.
- FEEDBACK.md states the coverage figures under "Where it got in the way".

## Consequences

- Fewer findings: at the snapshot of 2026-12-07, three year findings (one chain, two tag) and one inactive-share
  finding remain. The tag pairs are still shown, with the coverage table next to them.
- A model built before this change has no `tag_coverage`; the page then shows the caveat without the table.

## Rollback

Set `findings.exclude_groups` to `[]` to bring the no-tag pairs back, or revert the commit that adds this ADR and
redeploy (`bash deploy/deploy.sh --rollback` for the previous image), then rebuild the site from the stored data.
