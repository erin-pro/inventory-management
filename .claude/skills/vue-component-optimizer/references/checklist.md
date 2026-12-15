# Vue 3 optimization checklist

A catalogue of patterns worth reporting, grouped by category. Each entry says how to
spot it, why it matters, when it does *not* matter, and what the fix looks like.
Read the section(s) relevant to what the scan surfaced; you don't need all of it.

Contents
1. Rendering & reactivity performance
2. Data-processing performance
3. Code reuse: logic
4. Code reuse: markup & styles
5. Component structure (incl. dead code)
6. Correctness issues that look like optimizations
7. Accessibility gaps in shared shells

---

## 1. Rendering & reactivity performance

### 1.1 Expensive method called from the template
**Spot:** `{{ fn(x) }}` or `:style="fn(x)"`, especially inside `v-for`.
**Why:** template functions re-run on *every* re-render of the component — any reactive
change anywhere in it (typing in an input, a hover state) recomputes them all. `computed`
is cached and only re-runs when its own dependencies change.
**The O(n²) variant:** a function called once per row that itself loops over the whole list
(e.g. `getBarHeight(row)` scanning all rows to find the max). Rendering n rows costs n².
**Fix:** hoist the shared part into a computed (`maxRevenue`), or precompute a derived array
(`bars = computed(() => data.map(d => ({ ...d, height: d.revenue / max * 200 })))`).
**Doesn't matter when:** the function is a trivial formatter (`toFixed`, a currency string)
and the list is small. Don't report formatters as performance issues; they may still be a
*reuse* issue.

### 1.2 Missing or unstable `:key` in `v-for`
**Spot:** `:key="index"`, `:key="Math.random()"`, or no key.
**Why:** with index keys, inserting/removing/reordering rows makes Vue patch the wrong DOM
nodes: component state (inputs, focus, transitions) sticks to the position, not the item.
It's both a performance issue (more patching) and a correctness one.
**Fix:** key by a stable unique field (`id`, `sku`, `month`). Check the data actually has one.
**Doesn't matter when:** the list is static and never reorders, but it's a cheap fix, so
still report it at low priority.

### 1.3 `v-if` and `v-for` on the same element
**Why:** in Vue 3 `v-if` is evaluated *before* `v-for`, so it can't see the loop variable
(often a bug); when it works, it's re-filtering on every render.
**Fix:** filter in a computed, or move `v-if` to a wrapping `<template>`.

### 1.4 Deep watchers and over-broad reactivity
**Spot:** `watch(obj, ..., { deep: true })`, `reactive()` around large arrays of data that
are only ever replaced, never mutated.
**Why:** deep watchers traverse the whole structure on every change; deep reactivity wraps
every nested object in a proxy.
**Fix:** watch a specific getter (`() => obj.field`); use `shallowRef` for large API payloads
that are replaced wholesale.

### 1.5 Large static subtrees, heavy lists
**Spot:** long tables (hundreds+ rows) rendered all at once; big blocks that never change.
**Fix:** pagination/virtual scrolling for long lists; `v-once`/`v-memo` for static or
rarely-changing subtrees. Only suggest these when the data is actually large; check the
real data size before recommending.

### 1.6 Loading state that unmounts the whole view
**Spot:** `<div v-if="loading">Loading...</div><div v-else>...entire page...</div>` where
`loading` is set to true on *every* refetch (e.g. in a watcher on filters).
**Why:** each filter change destroys and recreates every child component, chart and table:
the page flashes, scroll position and local state are lost, and enter animations replay.
This is often the most noticeable "sluggishness" in a small-data app.
**Fix:** distinguish first load from refresh: show the full placeholder only when there is
no data yet; on refresh keep the content and show a subtle indicator (`:class="{ stale: refreshing }"`).

### 1.7 Eager-loaded routes and heavy components
**Spot:** `import View from './views/View.vue'` in the router; modals imported in every view.
**Fix:** `component: () => import('./views/View.vue')` for routes; `defineAsyncComponent`
for rarely-opened heavy modals. Report bundle-size wins as medium priority unless the app
is large.

---

## 2. Data-processing performance

### 2.1 Linear lookup inside a loop
**Spot:** `.find()`/`.filter()`/`.includes()`/`.indexOf()` on array B inside a loop over
array A.
**Why:** O(|A|·|B|). With nested loops (orders → items → find in inventory) it compounds.
**Fix:** build a `Map`/`Set` once, outside the loop (ideally as its own computed so it's
cached): `const inventoryBySku = computed(() => new Map(items.value.map(i => [i.sku, i])))`.
**Verify first:** the scanner flags any lookup near a loop keyword. Read the code; if the
lookup is not actually nested inside an iteration, drop it.

### 2.2 Recomputing the same derived data in several places
**Spot:** two computeds that both filter the same list the same way, or the same
aggregation in a computed and a method.
**Fix:** one computed that the others build on.

### 2.3 Sequential awaits that could be parallel
**Spot:** `await a(); await b();` where b doesn't depend on a.
**Fix:** `await Promise.all([a(), b()])`. This is often the biggest user-visible win on
data-loading views.

### 2.4 Out-of-order responses on refetch
**Spot:** a watcher that calls `loadData()` on every filter change with no guard, so a
slow earlier response can land after a faster later one.
**Why:** the screen shows data for filters the user has already changed away from. It's
rare on localhost and common on real networks.
**Fix:** a request counter (`const id = ++latest; ...; if (id !== latest) return`) or an
`AbortController` that cancels the previous request. If one component in the codebase
already does this, point at it as the pattern to copy.

### 2.5 Refetching data that didn't change
**Spot:** a filter watcher that refetches *every* dataset, including ones the filter
doesn't affect (lookup tables, a backlog with no filter params).
**Fix:** fetch filter-independent data once on mount.

---

## 3. Code reuse: logic

### 3.1 Helper functions redefined per component
**Spot:** the scan's "Duplicated function names" list (`formatDate` in 8 files, etc.).
**Verify:** open the copies and compare bodies. Identical or near-identical → extract.
Different behaviour under the same name → report *that*, since inconsistent date formats
across pages is a real bug users notice.
**Fix:** a shared module (`utils/format.js`) for pure functions; a composable
(`useFormatters()`) if they need reactive state such as the current locale/currency.
Check whether a shared util already exists (e.g. `utils/currency.js`) and is simply not
being used, which is the cheapest win of all.

### 3.2 Repeated stateful logic → composable
**Spot:** the same `ref` + `watch` + `onMounted` dance in several components (loading/error
state around an API call, dropdown open/close + blur handling, modal open/close + Escape).
**Fix:** a `useX()` composable returning refs and functions. Show its signature and one
call site.

### 3.3 Bypassing the shared API layer
**Spot:** `import axios` in a component when the project has an `api.js`.
**Why:** hard-coded base URLs, no shared error handling, and filters are applied
inconsistently.
**Fix:** add the call to the API module and use it.

---

## 4. Code reuse: markup & styles

### 4.1 Copy-pasted component shells (modals, cards, tables)
**Spot:** the scan's "CSS selectors repeated in 3+ files": `.modal-overlay`,
`.modal-header`, `.close-button` in every modal; repeated `.card`/`.table` styles.
**Why:** every visual tweak has to be made N times and drifts; each copy also ships its
own CSS.
**Fix:** a base component with slots, e.g. `BaseModal` with `title` prop and
`header`/`default`/`footer` slots, owning the overlay, transition, close button,
Escape/overlay-click handling and shared styles. Sketch its API and show one modal
migrated. Estimate lines removed (shared CSS lines × number of copies).
**Watch out:** check that the copies really are the same (sizes, z-index, animations);
note any variants as props.

### 4.2 Repeated UI fragments inside one component
**Spot:** the same badge/status pill/stat card markup repeated with different data.
**Fix:** a small presentational component or a `v-for` over a config array.

### 4.3 Global vs scoped styles
Shared design tokens (colors, spacing) belong in one global stylesheet or CSS variables;
component-specific rules belong in `scoped` styles. Duplicated rules across scoped blocks
are candidates to move global; an unscoped component style block leaks everywhere.

---

## 5. Component structure

### 5.1 Oversized components
**Spot:** > ~400 lines, or a template with several unrelated sections (KPI cards, chart,
two tables).
**Why:** harder to read and review, and every reactive change re-renders the whole
template. Child components re-render only when their props change, so splitting also
narrows the render scope.
**Fix:** propose concrete children with names, the line range each one takes, the props it
receives and the events it emits. Move data loading and derived data into a composable
(`useDashboardData`). Cite line ranges so the plan is actionable.

### 5.2 Inconsistent component API styles
**Spot:** the scan's "API styles" line (some `<script setup>`, some Options API).
**Respect the project:** read CLAUDE.md first. If the project prescribes a style, recommend
converging *on that style*, and never recommend migrating away from it. If it's silent, note
the inconsistency at low priority; don't propose a mass rewrite.

### 5.3 Dead code
**Spot:** the scan's `unused-css` finding (scoped classes never referenced); computeds,
refs or functions returned from `setup()` but never used in the template; imported
components never rendered; routes/views nothing links to.
**Why:** dead code is the cheapest size win available (pure deletion, no behaviour risk)
and it should happen *before* any split, so the split moves less code.
**Verify:** grep the whole file for each name, including `:class` bindings built from
strings, before calling it dead. Give a line count.

### 5.4 Props drilling / prop mutation
**Spot:** a prop passed through several levels unchanged; a child writing to a prop.
**Fix:** provide/inject or a composable for shared state; emit events instead of mutating.

---

## 6. Correctness issues that look like optimizations

Report these in their own short section even if the user asked only about performance,
because they're found the same way and are usually worth more:
- Stray `console.log` debug output in production code.
- Duplicated helpers whose copies have drifted (same name, different output).
- Index keys on lists that can reorder or be filtered.
- Event listeners/timers added in `onMounted` without cleanup in `onUnmounted`.
- Error state that is set on failure but never reset on the next successful load.
- Template fields the data doesn't have (`item.expected_date` when the JSON has no such
  key → "undefined" or "N/A" on screen). Cross-check field names against the API model or
  data files.
- Hard-coded magic numbers that should be derived: chart scales (`/ 25000`), SVG
  circumferences that don't match the circle's radius (`2πr`), goals and thresholds that
  disagree between pages. Check them against real data ranges.
- Labels that don't match behaviour (a "Top by Revenue" table sorted by date).
- Values shown with the wrong unit or currency (a currency symbol prefixed to an
  unconverted amount when the project has a conversion helper).

---

## 7. Accessibility gaps in shared shells

When proposing a base component (modal, dropdown, dialog), list what *none* of the
copies do today, because the base is the one place to fix it for all of them at once:
Escape to close, `role="dialog"` + `aria-modal` + `aria-labelledby`, focus moved in on open
and restored on close, an `aria-label` on icon-only close buttons, body scroll lock,
blocking close while a submit is in flight. Put these in the base's API sketch rather than
in a separate list.
