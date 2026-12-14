# ReUI component library: fit for the load monitor

Read 2026-11-25. Sources: the GitHub API for `keenthemes/reui`, the repository's own files on `main`, reui.io, ui.shadcn.com,
prometheus.io and npm. Times are local ET. Counts come from where they are cited, and sources that disagree are listed in
"Sources that disagree" below. Nothing here was installed or run.

## Summary

ReUI is a free, MIT-licensed catalogue of shadcn/ui components that you copy into your own code. A paid Pro tier sells
full-page blocks. Its free Data Grid and Gantt are capable. The parts built for monitoring (Status Tracker, Stats,
Dashboard, Dev Ops) are Pro only. Using it for the load monitor would add a React, Tailwind and Node app this repository
does not have. Prometheus and Grafana would still have to supply history, and nothing would supply alerting.
**Recommendation: do not adopt it for the load monitor.** The conditions that would change this are at the end.

## 1. What it is, who maintains it, licence

- **What it is.** The README's own words: "a free, open-source component library for the shadcn/ui ecosystem", with
  components you "copy … directly into your React projects"
  ([README](https://github.com/keenthemes/reui/blob/main/README.md)). The repository describes itself as a "Design-forward
  shadcn kit for interfaces that stand out" (`gh api repos/keenthemes/reui`).
- **Who maintains it.** Keenthemes Inc. The licence file reads "Copyright (c) 2025 Keenthemes Inc". The README says each
  in-house component "is maintained by the Keenthemes team".
- **Licence.** [`LICENSE.md`](https://github.com/keenthemes/reui/blob/main/LICENSE.md) is headed "MIT License", and the
  GitHub API reports `spdx_id: MIT`.
- **What is paid.** The [pricing page](https://reui.io/pricing) says Free is "$0, forever" and includes the free components,
  the 27 primitives, registry access and an MCP server limited to 100 requests a day. Two paid plans are each "One-time
  payment. No renewal.":

  | Plan | Price shown on the page | What it adds |
  |---|---|---|
  | Pro | $174, shown next to a struck $249 | Pro blocks, unlimited MCP requests, email support |
  | Ultimate | $349, shown next to a struck $499 | Pro, plus 667 motion icons and 21 templates |

  The README makes the same split: blocks are Pro, the motion icons are Ultimate, and the MCP server and Agent Skill are
  free ([README, "ReUI Pro"](https://github.com/keenthemes/reui#reui-pro)). Pro blocks install with a licence, for example
  "Install with a ReUI Pro or Ultimate license" on [Stats](https://reui.io/blocks/application/stats).

## 2. How components get into a project

- **It is a registry you copy from, not an npm package.** The README says: "Copy-and-Own Model - No npm package, no
  lock-in. Own the source code in your repo". A component is installed with the shadcn CLI, for example
  `npx shadcn@latest add @reui/data-grid`. Composed examples carry a `c-` prefix, for example `@reui/c-data-grid-9`.
- **How the shadcn CLI handles it.** A namespace is mapped to a URL template under `registries` in `components.json`. The CLI
  fetches the item, resolves `registryDependencies` recursively and writes files to configured paths, for example
  "installs to `components/ui/card.tsx`" ([shadcn namespaces](https://ui.shadcn.com/docs/registry/namespace)). ReUI's own
  [`components.json`](https://github.com/keenthemes/reui/blob/main/components.json) maps
  `"@reui": "https://reui.io/r/{style}/{name}.json"`. shadcn's position is that "shadcn/ui hands you the actual component code"
  and "This is not a component library. It is how you build your component library"
  ([shadcn docs](https://ui.shadcn.com/docs)).
- **npm.** No `@reui/*` package exists: `npm view @reui/data-grid` returns 404. The npm package called `reui` (0.5.0, last
  modified 2022-06-26) points to `github.com/voidxnull/reui`, a different project.
- **Dependencies.** These are the versions pinned in the repository's
  [`package.json`](https://github.com/keenthemes/reui/blob/main/package.json) (`reui` 2.8.1, `private: true`). That file
  is the catalogue site itself, so a single component pulls in only its own part of this list.

  | Concern | What the source says |
  |---|---|
  | React | README "Requirements": React 18+. The site pins `react 19.2.7` and `next 16.3.8` |
  | Tailwind | README "Requirements" says Tailwind 3+, but its badge says 4+. The site pins `tailwindcss ^4.3.1` |
  | Primitives | Radix UI (`radix-ui ^1.4.3`) and Base UI (`@base-ui/react 1.5.0`). Every in-house component comes in both |
  | Motion | `motion ^12.38.0`. The [chart page](https://reui.io/components/chart) says it is used for entrance animation |
  | Charts | `recharts 3.8.1`. The chart page names Recharts v3 |
  | Tables | `@tanstack/react-table ^9.0.0` and `@tanstack/react-virtual ^3.14.3`. The Data Grid page says v8 APIs such as `useReactTable` no longer work |
  | Other | `@dnd-kit/*`, `date-fns ^4`, `@date-fns/tz`, `@headless-tree/*`, `react-hook-form` |

- **What this means for maintenance.** Copied code belongs to the project that copied it. No upstream package updates
  it. A fix or a breaking change upstream has to be found and merged by hand, or the component re-added and local edits
  redone. The project also owns the shadcn base components, the Tailwind theme and the libraries above.

## 3. Components relevant to a monitoring board

The "Free?" column comes from the [README](https://github.com/keenthemes/reui/blob/main/README.md) and each linked page.

| Need | ReUI part | Free? | What the source says |
|---|---|---|---|
| Table | [Data Grid](https://reui.io/docs/components/radix/data-grid) | Free | Built on TanStack Table v9 and Virtual. It sorts, filters, paginates, pins columns (`column.pin()`), resizes, pins rows, nests tree rows, selects cells and virtualises rows (`DataGridTableVirtual`). The README also lists column virtualisation |
| Simple table | [Table](https://reui.io/components/table) | Free | The shadcn table, with 17 examples |
| Lane or state timeline | [Gantt](https://reui.io/docs/components/radix/gantt) | Free | Has a tree pane and a timeline pane. An event has `start`, `end`, `color`, `progress` and `readOnly`, and its rows can be grouped. `GanttScale` is `"day" \| "week" \| "month" \| "quarter" \| "year"` ([gantt-types.tsx](https://github.com/keenthemes/reui/blob/main/registry-reui/bases/radix/reui/gantt/gantt-types.tsx)). The day scale has an `interval` "in minutes", which the axis units and gridlines follow, and there is a `nowIndicator` ([gantt.tsx](https://github.com/keenthemes/reui/blob/main/registry-reui/bases/radix/reui/gantt/gantt.tsx)). Drag, resize and slot selection can be switched off |
| Event list | [Timeline](https://reui.io/docs/components/radix/timeline) | Free | An ordered list of steps with markers and date text. Items are not placed on a time axis, so it cannot be a state timeline |
| Status | [Badge](https://reui.io/docs/components/radix/badge) | Free | Has `success`, `info`, `warning` and `destructive` variants, in solid, `-outline` and `-light` forms. A dot is added by hand |
| Progress | [Progress](https://reui.io/components/progress) | Free | The shadcn progress bar, with 8 examples |
| Charts | [Chart](https://reui.io/components/chart) | Free | 25 examples on Recharts v3: bar, area, a single line, pie or donut, radar and radial. The page has no state or timeline chart |
| Stat or KPI tiles | [Card](https://reui.io/components/card) (free), [Stats blocks](https://reui.io/blocks/application/stats) (Pro) | Partly | 17 Stats blocks, all Pro. The stats page names no free KPI card |
| Run history per row | [Status Tracker blocks](https://reui.io/blocks/chart/status-tracker) | Pro | Cron run history, release lanes, deploy history and a heatmap. They are "drawn from plain elements rather than a chart library" |
| Whole screens | [Dashboard](https://reui.io/blocks/application/dashboard), [Dev Ops](https://reui.io/blocks/solutions/dev-ops) | Pro | 8 and 6 blocks (README) |

In short, the free parts that could show a monitor are generic building blocks. The parts that look like a monitor are
paid.

## 4. Maturity

From `gh api repos/keenthemes/reui` and related calls, read 2026-11-25:

| Measure | Value |
|---|---|
| Stars | 4,310 |
| Forks | 182 |
| Contributors | 22, or 23 when anonymous contributors are counted (`/contributors`) |
| Created | 2025-02-27, 08:44 ET |
| Last push to `main` | 2026-10-16, 06:15 ET ("chore: security dependency updates") |
| Last 2026 release named in a commit | v2.8.1, 2026-10-16 |
| Open issues | 28, plus 3 open pull requests. The API's `open_issues_count` of 31 counts both. 46 issues are closed |
| Commits on `main` | 231 |
| GitHub Releases | None. Tags: `v1` (2026-02-11), `v2.0.0` (2026-02-11), `v2.0.1` (2026-03-30) |
| CHANGELOG | None in the repository root |

- **How often it releases.** Commits named "vX release" came every two to four weeks through 2025 (v1.0.15 to v1.0.27,
  2025-05-26 to 2025-10-13) and from August to October 2026 (v2.3.0 to v2.8.1). There were no commits in January 2026 or
  from April to June 2026. The version numbers in commit messages do not always rise in date order: "v2.1.8 release" is
  dated 2026-08-02 and "v2.0.0 release" 2026-08-05.
- **Breaking changes.** There have been two whole-codebase rewrites: "feat: release v2 - full codebase rewrite"
  (2026-02-11) and "chore: replace source with v2.1.0 rewrite" (2026-07-08). The Data Grid's move to TanStack Table v9
  breaks v8 code (see section 2). No changelog or migration notes were found in the repository.

### Sources that disagree

| Figure | Values and where they appear |
|---|---|
| Free components | 1,264 (README), 1,265 ([pricing](https://reui.io/pricing)), 1,105 (commit of 2026-09-01) |
| In-house primitives | 27 (README, pricing), 22 (commit of 2026-09-01) |
| Pro blocks | 648 (README), 687 (pricing), 533 (commit of 2026-09-01) |
| Pro chart blocks | 51 (README), 54 ([chart page](https://reui.io/components/chart)) |
| Status Tracker blocks | 3 (README), 4 (the block page) |
| Pro price | $174 next to a struck $249 (pricing), "from $249" (chart and Status Tracker pages) |
| Tailwind requirement | 3+ (README text), 4+ (README badge). The site itself pins `^4.3.1` |

## 5. Fit for the live load monitor

**What runs today.** [`exporter.py`](../../skills/load-monitoring/scripts/exporter.py) turns
`load_jobs.status_snapshot` into Prometheus metrics: step state codes for each lane and step, attempts, log age, CPU,
memory free, load per core, lock waiters, rows a minute, the lane budget, and the five whys as labels. Prometheus scrapes
it and keeps the history. [`dashboard.py`](../../skills/load-monitoring/scripts/dashboard.py) builds the Grafana
dashboard as code: eight stat tiles, a `state-timeline` of lanes, tables for Running now, Waiting for and Why, a
rows-a-minute time series, and annotations for restarts and failures. `monitoring.py up` pushes it on every run.
[`design.py`](../../skills/load-monitoring/scripts/design.py) is the only place that names a state, its code and colour,
and the thresholds. The whole monitor is 428 lines across the skill and the three scripts (`wc -l`). The repository has
no `package.json` and no `.tsx` file (`git ls-files`).

**What ReUI would give.**
- Full control over layout and design, and animation through `motion`. The skill's own notes say Grafana "does not
  animate" and that a pulse needs "a custom panel plugin"
  ([SKILL.md](../../skills/load-monitoring/SKILL.md), "The design").
- A capable free grid for Running now, Waiting for and Why, with pinning, sorting and virtualisation.
- A free Gantt that could draw the lanes. Each step would be a row and each run of one state an event coloured by
  state. The day scale's `interval` in minutes would give a grid fine enough for a load lasting hours. This has not been
  tried: nothing here was rendered.

**What it would cost.**
- **A new stack to own.** Node, pnpm, React 19, Tailwind 4, Radix, TanStack, Recharts and date-fns, plus a build, a CI
  job, an image or host, and dependency updates. All of it would be copied code the repository maintains, in a
  repository that is Python and Rust today.
- **Glue code that Grafana does today.** ReUI has no storage, querying, history, time picker or alerting. The app still
  needs Prometheus, through `/api/v1/query` and `/api/v1/query_range`, which return JSON
  ([Prometheus HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/)), or the exporter, which serves
  only the latest reading in Prometheus text format with no history. Someone has to write the code that turns
  `load_step_state` samples into one Gantt event for each run of a state, plus the annotations, the threshold colouring
  and the tooltips. Grafana's `state-timeline` with `mergeValues` does this with no code (`dashboard.py`, `lanes()`).
- **Paid parts.** The blocks closest to this monitor (Status Tracker, Stats, Dashboard, Dev Ops) need a Pro licence. That
  is a new purchase and a licence to manage, for code in a public repository.
- **Instability.** There have been two whole-codebase rewrites in 2026, there are no GitHub Releases and no changelog,
  and the Data Grid breaks on the TanStack Table major version.
- **One place for design tokens.** The skill requires that a colour or threshold come only from `design.py`. A React app
  would have to load those tokens, for example from a JSON file generated from `design.py` or from the exporter, and never
  from a copy in Tailwind.

**Against the skill's "Not built yet" list** ([SKILL.md](../../skills/load-monitoring/SKILL.md)):

| Gap | Would ReUI close it? |
|---|---|
| Projected end and deadline rail | No. The status does not return these figures yet. That is a data gap, not a display gap |
| Alert rules | No. These need a contact point. Grafana alerting or Alertmanager is the shorter path |
| Animation | Yes, through `motion`. Only this item depends on the display tool |
| Reading a hosted load | No. This is a limit of the exporter, which sees only processes on its own machine |

**Against the repository's rules** ([CLAUDE.md](../../CLAUDE.md)):
- *Lean and KISS; keep only what is used.* Every panel the monitor needs exists today in 144 lines of dashboard code.
  A React app would duplicate what Grafana already provides (storage, querying, time range, refresh, annotations,
  thresholds) to gain mainly look and animation.
- *The seven wastes* ([data-platform](../../skills/data-platform/SKILL.md#the-seven-wastes)). Rebuilding working panels
  is over-processing. A second stack to keep up to date is inventory. The extra hops (the app, then Prometheus, then the
  exporter) are transport.
- *Build generic.* Grafana panels are generated from the token lists in `design.py`. A hand-written React lane view would
  be a second, separate path for the same states.
- CLAUDE.md says "The platform ends at silver; gold and dashboards come later". A product dashboard with React has not
  been built yet.

## Recommendation

**Do not adopt ReUI for the load monitor.** Keep Grafana and Prometheus. Close the real gaps where they belong: alert
rules in Grafana, and the projected end in `load_jobs` and `exporter.py`. Neither needs a new display stack.

These conditions would change the recommendation:
1. **A React app is built for another reason**, such as the gold or product dashboards. ReUI's free Data Grid and Gantt
   would then be worth trying in that app. They could also hold a load view that reads Prometheus's `query_range`, with
   tokens generated from `design.py`.
2. **The operator decides that animation, or a design Grafana cannot draw, is required.** Compare the cost first with a
   single Grafana panel plugin, which keeps storage, alerting and dashboard-as-code. ReUI would mean a whole app.
3. **ReUI stabilises.** Signs would be tagged releases with a changelog and no whole-codebase rewrite for a year. That
   would lower the maintenance risk. It does not change the fact that ReUI has no storage or alerting.
