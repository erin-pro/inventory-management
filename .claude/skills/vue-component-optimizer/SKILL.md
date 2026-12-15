---
name: vue-component-optimizer
description: Analyzes Vue 3 component structure and writes a prioritized markdown report of performance optimizations and code-reuse opportunities (duplicated helpers, copy-pasted modals or styles, oversized components, render-time hotspots, unstable v-for keys), then offers to apply the fixes the user picks. Use this whenever the user wants to audit, review, refactor, clean up, speed up, slim down or de-duplicate Vue components, .vue files, views or composables, even if they don't say "optimize", for example "Dashboard.vue is huge, how should I split it?", "our modals all look the same", "why is this page sluggish?" or "where are we repeating ourselves in the frontend?".
---

# Vue component optimizer

Produce a report that a developer will actually act on: a short list of verified, specific
improvements ranked by real impact, each with evidence and a concrete fix. A long list of
generic Vue tips is the failure mode to avoid. People skim it, miss the two findings that
matter, and stop trusting the tool.

## Workflow

### 1. Scope and conventions

- Work out the target: one file, a folder, or the whole client (default: the directory
  containing the Vue source, e.g. `client/src`). If the user named a file or concern,
  focus there, but still read the shared utils and composables that file should be using.
- Read the project's conventions before judging anything: `CLAUDE.md` files at the repo
  root and in the client folder, and `package.json` for the Vue version and build tool.
  A recommendation that contradicts the project's stated conventions (e.g. "migrate to
  `<script setup>`" when the project prescribes Options API with `setup()`) is wrong for
  this codebase, however popular it is elsewhere.
- Get a feel for data sizes (API mocks, JSON fixtures, pagination). Whether an O(n²) loop
  matters depends on n, so say which you're assuming.

### 2. Scan

Run the bundled scanner for a fast inventory and a list of leads:

```bash
python3 <skill-dir>/scripts/scan_vue.py <target-path>
```

It reports file sizes and API styles per component, candidate findings (index keys,
template method calls, lookups inside loops, deep watchers, direct axios use, console
logs, unscoped styles, scoped CSS classes the component never uses), function names
defined in several files, and CSS selectors repeated across 3+ files.

The scanner is regex-based. Treat every line as a lead, not a finding.

### 3. Verify and deepen

Read the code behind each lead before it goes in the report:
- **Duplicates:** open the copies and compare bodies. Same name with different behaviour
  is a bug to report, not just a reuse opportunity.
- **Loop lookups:** confirm the lookup really sits inside an iteration; drop it if not.
- **Template calls:** check whether the function does real work per call (loops over a
  list → O(n²) render) or is a cheap formatter, which is not a performance issue.
- **Existing helpers:** look for helpers that already exist but go unused (`utils/`,
  `composables/`, the API module). Pointing at them is the cheapest fix there is.

Then look for what a regex can't see:
- **The data-loading path of each view you're analyzing.** Trace what happens on mount
  and on a filter change. Does a `v-if="loading"` unmount the whole page on every refetch?
  Can an older response overwrite a newer one? Is the error state ever cleared? Is data
  that doesn't depend on the filters refetched anyway? In small-data apps these are
  usually the real "it feels slow" causes, more than any loop.
- **What the user actually sees.** Check hard-coded numbers against real data (chart
  scales, SVG circumferences vs `2πr`), template fields against the data's real keys, and
  labels against behaviour. These are cheap bugs to find while you're reading anyway.
- Oversized templates with separable sections, repeated stateful logic that wants a
  composable, and sequential awaits that could run in parallel.

`references/checklist.md` catalogues these patterns with why they matter, when they
*don't*, and what the fix looks like. Read the sections relevant to what you found;
section 6 (correctness) is worth a skim on every run.

**Count, don't estimate.** Every number in the report ("8 copies", "five modals use
`<script setup>`", "~170 duplicated lines") should come from the scanner output or a
`grep`/`wc` you ran, not from memory of what you read. A wrong count in an otherwise
good report is what makes a team stop trusting it.

### 4. Prioritize

Score each verified finding on **impact** (user-visible speed, bug risk, or lines of
duplication removed) and **effort** (S = under 30 minutes, M = about half a day,
L = more than that). Order the report by impact, high first. Cap the main list at about
12 findings; put minor items in a short "Also noticed" list instead of padding the main
one. If something has negligible impact at this app's data size, say so rather than
inflating it.

### 5. Write the report

Write markdown to the path the user gave; otherwise use `docs/vue-optimization-report.md`
in the project (create `docs/` if needed). Use this structure:

```markdown
# Vue component optimization report
<scope analyzed> · <date> · <N files, M lines>

## Summary
2–4 sentences: the biggest opportunities and roughly what they're worth.

## Findings
| # | Finding | Category | Impact | Effort | Location |
|---|---------|----------|--------|--------|----------|

### 1. <Short imperative title, e.g. "Extract shared formatDate into utils/format.js">
**Category:** Performance | Reuse | Structure | Correctness
**Impact:** High/Medium/Low, with one line on why
**Effort:** S/M/L
**Where:** `path/File.vue:123`, `path/Other.vue:45` (every affected location)

What's wrong and why it matters, in 2–4 sentences, grounded in this code.

**Suggested fix:**
<a focused before/after snippet, or for structural changes: the new component/composable
API, which lines move where, and one migrated call site>

## Also noticed
- Low-impact items, one line each with location.

## Suggested order of work
Group the findings into batches that can each be done and reviewed on their own.
Put pure deletions (dead code) and cheap bug fixes first: they're low-risk, and doing
them before a split means the split moves less code.
```

Make every finding concrete. Cite `file:line` for every claim, use the project's own
names in snippets, and give numbers where you can (e.g. "removes ~170 duplicated CSS
lines across 7 modals"). If you're unsure about something, say so in the finding
rather than presenting a guess as fact.

### 6. Offer to apply, but don't apply yet

The report is the deliverable for this turn. Don't modify source files before the user has
chosen. End your reply with the report path, the top 3 findings in a sentence each, and an
offer to implement whichever finding numbers the user picks.

When the user picks findings:
- Follow the project's rules for frontend changes. If CLAUDE.md requires a particular
  agent or workflow for `.vue` edits, use it.
- Apply one finding (or batch) at a time, keeping behaviour identical unless the finding
  is a bug fix.
- Verify after each batch: run the build (e.g. `npx vite build`), run the tests if the
  project has frontend tests, and if a dev server and browser tools are available, load
  the affected pages and check the console.
- Update the report's findings table with what was done.
