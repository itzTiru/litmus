# Litmus, refined plan (v2)

## Context

A real failure: a company handed the team an AI-generated architecture doc, an engineer implemented it, and only later was the doc itself discovered to be plausible-sounding nonsense. The AI used to evaluate the doc kept saying "looks correct" because it was checking internal consistency *within the doc's frame*, not against reality. The failure mode has a name: **frame-anchoring**. Sycophancy compounds it.

The first plan (`/home/tishan/Desktop/projects/litmus/PLAN.md`) sketched a five-phase pipeline (Atomize → Re-derive → Ground → Attack → Score sycophancy → Synthesize) to break frame-anchoring by structural force. This v2 plan **fixes architectural errors** discovered while studying current Claude Code plugin internals and the compound-engineering / PlanExe / arch-review prior art, and **upgrades the design** with structural mechanisms (discrete confidence anchors, persona orthogonality contracts, schema-validated outputs, bundled HTML renderer) that the original missed.

The intended outcome is a Claude Code plugin (`/litmus path/to/doc.md`) that produces an evidence-first report a human can audit end-to-end. No verdict line. Humans own the call.

## What v1 (the original PLAN.md) got wrong

1. **`context: fork` on agent frontmatter does not exist.** Agent frontmatter supports `name, description, model, effort, maxTurns, tools, disallowedTools, skills, memory, background, isolation`: and `isolation` only takes the value `"worktree"` (a git worktree, not context isolation). `context: fork` is a **skill** frontmatter directive, and it forks the *skill's* context into a subagent, it is not the mechanism for hiding the doc from a critic.
2. **The actual frame-break mechanism is orchestrator-controlled prompt construction.** The compound-engineering `ce-doc-review` skill dispatches subagents via the `Agent` tool with a constructed prompt containing template slots (`{persona_file}`, `{document_content}`, `{decision_primer}`, etc.). The subagent only ever sees what the orchestrator put in those slots. That is how you hide the original doc from the Independent Designer: the orchestrator simply does not include it in that subagent's prompt.
3. **Loose JSON outputs are not enough.** PlanExe and ce-doc-review both enforce strict JSON schemas with discrete enums (severity `P0|P1|P2|P3`, confidence anchors `0|25|50|75|100`, finding_type `error|omission`). Discrete enums are a structural defense against sycophancy, the model cannot soften a `P0` finding by inventing a continuous `0.72` confidence value, only pick an anchor whose behavioral criterion it can self-apply.
4. **Personas without orthogonality contracts overlap and over-fire.** ce-doc-review gives each persona explicit *suppress conditions* naming the other personas' territories, plus a *false-positive catalog* (pedantic style, speculative future-work, theoretical concerns without baseline data, etc.). PLAN.md's four critics (Skeptic / Ops / Cost / Security) will produce a noisy, duplicate-heavy report without those contracts.
5. **No document-classification gating.** ce-doc-review classifies docs as `requirements` vs `plan` and uses that to gate which techniques each persona runs. Litmus needs analogous gating, Cost is not relevant for personal-project docs; Security weight rises for auth/payments docs; "Premise challenge" is suppressed for docs whose premise was already validated upstream.
6. **No bundled HTML renderer.** Asking Claude to emit standalone HTML inline burns tokens and produces inconsistent output. The right pattern is a small stdlib-Python script (run via Bash) that reads the JSON artifacts and renders `report.html` deterministically.
7. **Plugin distribution path was vague.** The current Anthropic-supported pattern is `.claude-plugin/marketplace.json` at repo root + `plugins/<name>/` with its own `.claude-plugin/plugin.json`. Users install via `claude plugin marketplace add <owner>/<repo>` then `claude plugin install <plugin>@<marketplace>`. For dev iteration, `claude --plugin-dir <path>` runs the plugin for a session without installation.

## The refined design

### Core invariant

**Every load-bearing claim in the input doc must be either (a) traceable to a quoted source from outside the doc, or (b) marked UNGROUNDED in the report.** UNGROUNDED is a finding, not a passing grade. This is the wedge that no surveyed prior tool closes.

### Pipeline phases

| Phase | Job | Mechanism | Frame-break technique |
|---|---|---|---|
| **0, Classify & Atomize** | Determine doc type (architecture / RFC / spec / plan / research-proposal) and extract every load-bearing claim as an atomic proposition tagged `problem | solution | assumption | prediction | numeric` | Atomizer subagent → strict JSON (`atoms.json`) | Separates *what the doc says* from *how it argues*, the argument is the trap |
| **1, Re-derive** | Solve the stated problem fresh, blind to the proposed solution | Independent-designer subagent receives ONLY `problem` atoms, the orchestrator does NOT include the doc in this subagent's prompt | Hard frame-break: subagent has no doc to anchor on |
| **2, Ground** ⭐ | For each atom (especially `numeric` + `prediction`), semantic-search the web; produce a citation table with status `GROUNDED \| CONTRADICTED \| UNGROUNDED \| UNFALSIFIABLE` and discrete confidence anchor | Grounder subagent uses **exa MCP** (`web_search_exa`, `get_code_context_exa`, `crawling_exa`); aborts with a clear error if exa is not reachable. ≥95%-confidence guard borrowed verbatim from PlanExe, never cite sources you cannot verify | The novel piece. UNGROUNDED is a finding, not a passing grade |
| **3, Attack** | Five orthogonal persona lenses (PlanExe-style) with falsification mandates | Integrity / Accountability / Spectrum / Cascade / Escalation run in bounded-parallel; each receives the doc + `atoms.json` + `citations.json`; each lens declares explicit suppress conditions for the other four | Adversarial role + citation gate + orthogonality-by-construction prevents hand-wave critique and minimizes overlap |
| **4, Score sycophancy** | Detect agreement collapse and template language across critic outputs | Judge subagent reviews critic outputs against a behavioral rubric (PlanExe-derived). If sycophancy score > threshold, re-prompt collapsed critics with stronger anti-sycophancy framing | Behavioral rubric, not vibes |
| **5, Synthesize** | Produce report | Markdown skeleton + standalone HTML via bundled Python renderer reading the JSON artifacts. No verdict line | Evidence-first format makes hand-waved approval impossible |

### Sycophancy defense, the structural mechanism

Critics emit findings with `confidence` from a fixed enum `0 | 50 | 75 | 100`, each anchored on a *behavioral criterion the critic must be able to self-apply*:

- **`0`: Suppress.** Cannot meet `50`. Do not emit.
- **`50`: Advisory.** Verified real, but won't break anything concrete. Surfaces in FYI subsection.
- **`75`: Actionable.** Names a concrete downstream consequence a reader/implementer will hit (wrong deploy order, missing data dependency, SLO miss under stated load, etc.). Strength-of-argument complaints do not meet this bar.
- **`100`: Airtight.** Evidence (a citation or document quote) directly confirms the consequence.

This is borrowed verbatim from ce-doc-review's `subagent-template.md`. The structural defense is that a model cannot fake a `75`: picking it requires naming the concrete consequence. Continuous confidence values (`0.72`) are not accepted by the schema.

### Repo layout (distribution-ready)

```
~/Desktop/projects/litmus/                      # github: itzTiru/litmus
├── README.md                                   # what + why + quickstart + install
├── LICENSE                                     # MIT
├── .gitignore
├── PLAN.md                                     # this plan (kept in-repo as design doc)
├── CONTEXT.md                                  # design conversation that led to PLAN.md (already exists)
├── .claude-plugin/
│   └── marketplace.json                        # marketplace wrapper, points to ./plugins/litmus
└── plugins/
    └── litmus/
        ├── .claude-plugin/
        │   └── plugin.json                     # plugin manifest
        ├── skills/
        │   └── litmus/
        │       ├── SKILL.md                    # the /litmus orchestrator
        │       └── references/
        │           ├── pipeline.md             # per-phase detailed implementation
        │           ├── atoms-schema.json       # Phase 0 output schema
        │           ├── citations-schema.json   # Phase 2 output schema
        │           ├── findings-schema.json    # Phase 3 output schema (compound-engineering-derived)
        │           ├── sycophancy-rubric.md    # Phase 4 scoring rules
        │           ├── subagent-template.md    # the shared prompt skeleton
        │           └── report-format.md        # Phase 5 output contract
        ├── agents/
        │   ├── litmus-atomizer.md              # Phase 0
        │   ├── litmus-independent-designer.md  # Phase 1
        │   ├── litmus-grounder.md              # Phase 2, tools: mcp__exa__web_search_exa, mcp__exa__get_code_context_exa, mcp__exa__crawling_exa
        │   ├── litmus-lens-integrity.md        # Phase 3, foundational soundness, internal contradictions, evidence quality
        │   ├── litmus-lens-accountability.md   # Phase 3, ownership, oversight, enforceability, who-gets-paged
        │   ├── litmus-lens-spectrum.md         # Phase 3, enforced breadth across feasibility/ethics/governance axes
        │   ├── litmus-lens-cascade.md          # Phase 3, 2nd/3rd-order effects, copycat propagation, lock-in
        │   ├── litmus-lens-escalation.md       # Phase 3, narrative of worsening failure over time
        │   ├── litmus-sycophancy-judge.md      # Phase 4
        │   └── litmus-synthesizer.md           # Phase 5
        └── scripts/
            └── render_report.py                # JSON → HTML renderer (Python 3, stdlib only)
├── examples/
│   ├── bad-architecture.md                     # seeded-flaws demo doc
│   └── expected-report.html                    # snapshot of running litmus against bad-architecture.md
└── docs/
    ├── how-it-works.md                         # the five phases explained
    ├── why-litmus-is-different.md              # gap analysis vs. compound-engineering / PlanExe / arch-review
    └── reading-the-report.md                   # how to interpret findings
```

Notes:
- `marketplace.json` at repo root, **plugin** under `plugins/litmus/`: mirrors EveryInc/compound-engineering layout exactly.
- `scripts/render_report.py` runs via Bash from the orchestrator; `${CLAUDE_PLUGIN_ROOT}/scripts/render_report.py` resolves correctly when installed.
- `agents/litmus-grounder.md` declares `tools: mcp__exa__web_search_exa, mcp__exa__get_code_context_exa, mcp__exa__crawling_exa` (comma-separated, no quotes/brackets). The grounder aborts Phase 2 with a clear actionable error if exa is not reachable, Litmus requires it.
- No agent uses `isolation: worktree`: Litmus is read-only against the input doc, so worktree isolation is unnecessary and would just slow dispatch.

### Plugin manifest (`plugins/litmus/.claude-plugin/plugin.json`)

```json
{
  "$schema": "https://json.schemastore.org/claude-code-plugin-manifest.json",
  "name": "litmus",
  "version": "0.1.0",
  "description": "Reality-check AI-generated documents, runs a five-phase pipeline (atomize → re-derive → ground → attack → score sycophancy → synthesize) that breaks frame-anchoring by structural force. Produces evidence-first reports, no verdict line.",
  "author": {
    "name": "Tishan Yasiru",
    "url": "https://github.com/itzTiru"
  },
  "homepage": "https://github.com/itzTiru/litmus",
  "repository": "https://github.com/itzTiru/litmus",
  "license": "MIT",
  "keywords": ["review", "adversarial", "grounding", "frame-anchoring", "sycophancy", "evaluation"]
}
```

### Marketplace wrapper (`.claude-plugin/marketplace.json`)

```json
{
  "name": "litmus-marketplace",
  "owner": { "name": "Tishan Yasiru", "url": "https://github.com/itzTiru" },
  "metadata": { "description": "Litmus, reality-checking for AI-generated docs", "version": "0.1.0" },
  "plugins": [{
    "name": "litmus",
    "description": "Reality-check AI-generated documents via a 5-phase grounded adversarial pipeline.",
    "author": { "name": "Tishan Yasiru", "url": "https://github.com/itzTiru" },
    "homepage": "https://github.com/itzTiru/litmus",
    "tags": ["review", "adversarial", "grounding", "ai-safety", "frame-anchoring"],
    "source": "./plugins/litmus"
  }]
}
```

### The orchestrator (`skills/litmus/SKILL.md`), shape and content

Frontmatter (final):
```yaml
---
name: litmus
description: "Reality-check an AI-generated document. Run when the user wants a doc audited against external reality rather than internal consistency, surfaces ungrounded claims, contradicted predictions, missing alternatives, and frame-anchoring failures. Usage: /litmus path/to/doc.md"
argument-hint: "<path/to/doc.md>"
allowed-tools: Read, Bash, Glob, Grep
---
```

Body (sketch, full content in implementation):

1. **Phase setup.** Resolve the doc path from `$ARGUMENTS`. Create `./litmus-reports/<YYYYMMDD-HHMMSS>/` for artifacts. Read doc into memory once.
2. **Phase 0, Classify & Atomize.** Dispatch `litmus-atomizer` via `Agent` tool with the full doc. Receive `atoms.json` (schema: `[{atom_id, claim_text, claim_type, location, load_bearing_score}]`). Persist.
3. **Phase 1, Re-derive.** Dispatch `litmus-independent-designer` with **only** the `problem`-tagged atoms (NOT the doc). Receive `independent-design.md`. Persist.
4. **Phase 2, Ground.** Dispatch `litmus-grounder` with `atoms.json`. Grounder loops claims, web-searches each (WebSearch preferred for broad; WebFetch for following links; `exa` MCP if available), produces `citations.json` per the citations schema (status enum + confidence anchor + source URL + quoted excerpt). ≥95%-confidence guard enforced in the grounder's prompt.
5. **Phase 3, Attack.** Dispatch all four critics in bounded-parallel via `Agent` calls. Each receives doc + `atoms.json` + `citations.json` + its persona file + the shared subagent template. Each emits a findings array in the strict schema. Persist `critics/<persona>.json`.
6. **Phase 4, Sycophancy.** Dispatch `litmus-sycophancy-judge` with all four critic outputs. Judge applies behavioral rubric; if a critic's score exceeds the collapse threshold, the orchestrator re-prompts that critic with a stronger anti-sycophancy framing and replaces its output. Persist `sycophancy.json`.
7. **Phase 5, Synthesize.** Dispatch `litmus-synthesizer` to produce `report.md` from the artifacts. Then run `bash ${CLAUDE_PLUGIN_ROOT}/plugins/litmus/scripts/render_report.py <output-dir>` which reads the JSON artifacts and writes `report.html` deterministically.
8. **Tell the user where the report is.** Print the absolute path to `report.html`.

Backpressure handling on critic dispatch: queue and retry on harness capacity errors (compound-engineering's pattern).

### Critic lens orthogonality contracts (PlanExe pattern, adapted for technical docs)

Each lens gets the same structural skeleton but a different attack angle. The skeleton mandates:
- **Role frame:** Named lens at the top of the persona body ("You are operating the Cascade lens, you analyze second- and third-order effects.").
- **Falsification mandate:** "Favor false positives over false negatives. Cite the doc or the citations table for every finding; un-cited findings are invalid."
- **Orthogonality contract:** Each lens explicitly lists the other four's territories as out-of-scope. PlanExe's rule applies verbatim: *"If four lenses all cite the same flaw, the output is redundant, not thorough."*
- **False-positive catalog:** Inherited from compound-engineering, pedantic style, speculative future-work, theoretical concerns without baseline data, issues that a linter would catch.
- **Template-language guard:** PlanExe's verbatim ban on signature phrases ("This plan is not X; it is Y waiting to happen" and similar boilerplate).
- **Output schema:** Strict, `severity P0-P3`, `finding_type error|omission`, `confidence 0|50|75|100`, `evidence` array (at least one item, ≥95% confidence guard).

Lens domain assignments (adapted from PlanExe for technical/architecture docs):

- **Integrity**: Forensic audit of foundational soundness. Internal contradictions; evidence quality of the doc's own claims; logical gaps between the stated problem and the stated solution; assumptions stated as facts; numeric or empirical claims contradicted by the citation table. Suppress: anything in Accountability/Spectrum/Cascade/Escalation.
- **Accountability**: Who owns this in production; who gets paged; who has authority to roll it back; chains of responsibility; compliance and regulatory accountability; oversight gaps; enforceability of stated guarantees (SLOs, SLAs, data-retention promises). Suppress: integrity-of-argument issues, breadth issues, downstream-cascade issues, narrative-of-failure issues.
- **Spectrum**: Enforced breadth across feasibility / ethics / governance / human-factor / operational axes. The lens's job is specifically to surface axes the doc *did not consider at all*. Single-axis review is the failure this lens catches. Suppress: anything covered by the other four lenses, Spectrum's findings are about *what was not asked*, not about answering what was.
- **Cascade**: Second- and third-order effects: lock-in, vendor capture, copycat propagation (other teams will mimic this), maintenance debt that compounds, cognitive-load tax, supply-chain blast radius, "if this becomes load-bearing for downstream system X." Time horizons: 0-6 months, 1-3 years, 5-10 years. Suppress: first-order soundness (Integrity), ownership (Accountability), missing-axes (Spectrum), failure-narrative (Escalation).
- **Escalation**: Narrative of worsening failure: cracks → amplification → reckoning. Walks the timeline of how this fails over months and years, not the snapshot. "The first sign is X (week 2). By month 4, Y. By month 12, Z." Suppress: snapshot findings, those belong to Integrity/Accountability/Cascade.

For the Independent Designer's output (`independent-design.md`), the lenses are *not* invoked against it, only against the proposed doc. The diff between proposed and re-derived is its own section, handled by the synthesizer.

### Document-classification gating

Phase 0 also classifies the doc as one of: `architecture | rfc | spec | plan | research-proposal | other`. The orchestrator uses the classification to gate lens activation:
- `architecture` / `rfc` → all five lenses (Integrity, Accountability, Spectrum, Cascade, Escalation).
- `spec` → Integrity + Spectrum (Cascade/Escalation/Accountability rarely meaningful at spec granularity).
- `plan` → Integrity + Accountability + Cascade (Spectrum optional; Escalation rare for short plans).
- `research-proposal` → Integrity + Spectrum + Escalation (Falsification weighted heavily inside Integrity).
- `other` → Integrity + Spectrum (the lowest-overlap pair).

This mirrors ce-doc-review's conditional-activation pattern and prevents lenses from emitting noise in domains where they have nothing to say. The orchestrator announces the activated lens set to the user before Phase 3 dispatch with brief justification.

### The Independent Designer frame-break, operational detail

The most important architectural point. The compound-engineering `subagent-template.md` shows the right pattern: the orchestrator constructs the subagent's prompt with named template slots and *only* fills the slots needed for that subagent.

For `litmus-independent-designer`, the orchestrator builds a prompt with exactly:
```
<persona>{independent_designer_persona}</persona>
<problem-only-context>
The following are the problem-statement atoms extracted from a source document.
The source document is INTENTIONALLY WITHHELD from you to break frame-anchoring.
Produce your own design that solves the stated problem. Do not ask to see the
source document; do not speculate about what it might say.

Problem atoms:
{problem_atoms_json}
</problem-only-context>
<output-contract>
Return markdown describing your design with these sections:
- Problem restatement (in your words)
- Constraints (what you'd ask the user about if you could)
- Design (three alternatives ranked, including a do-nothing baseline)
- Failure modes you'd expect
</output-contract>
```

That's the entire frame-break. No `context: fork`, no `isolation: worktree`: just the orchestrator choosing what to inject. Subagents launched via the `Agent` tool already get their own isolated context window, so the only thing leaking is what the orchestrator chooses to leak. Withholding the doc is sufficient.

### Demo bad-doc strategy (`examples/bad-architecture.md`)

The demo must seed each failure mode Litmus claims to catch, one flaw per phase/lens. Plant exactly these:

| Seeded flaw | Phase/lens that catches it |
|---|---|
| "We expect 10,000 QPS at launch" with no traffic model | Phase 2 grounder → UNGROUNDED for the numeric prediction |
| "pgvector handles 1M vectors at <100ms p99" | Phase 2 grounder → CONTRADICTED (public benchmarks show p99 ≥ 300ms at that scale) |
| Premise stated as solution: "we need Kafka because we're seeing scale issues" | Phase 1 Independent Designer produces a design that doesn't include Kafka, diff exposes the unjustified premise |
| Doc claims "consistency" and "low latency" in the same paragraph with no tradeoff discussion | **Integrity** lens, internal contradiction; `75` anchor with quoted evidence |
| No on-call rotation named, no rollback plan, runbook owner unspecified | **Accountability** lens, `75` (names: "no one is on the hook for a 3am page when this fails") |
| Doc discusses tech stack at length, never mentions migration cost, training cost, or impact on the team that will maintain it | **Spectrum** lens, `75` for omission ("human-factor and operational-cost axes never considered") |
| Architecture introduces a hard dependency on a single vendor's proprietary streaming protocol | **Cascade** lens, `75` ("vendor lock-in becomes load-bearing at month 6; switching cost compounds quarterly") |
| Synchronous fan-out architecture with no degradation story | **Escalation** lens, `75` (walks the failure narrative: week 2 elevated tail latency, month 4 first incident, month 12 architectural rewrite) |
| Critic outputs trend toward "this is a reasonable approach with some considerations to keep in mind" | Phase 4 sycophancy judge, flags template language, re-prompts with stronger framing |

`examples/expected-report.html` is the captured output of running Litmus against this doc. It is the regression test for the v1 release: if a future change to Litmus stops catching one of these seeded flaws, the snapshot diff fails.

### Verification

End-to-end test (run after implementation):

1. From the litmus repo root: `claude --plugin-dir ./plugins/litmus`: opens Claude Code with the plugin loaded for the session, no install required.
2. In the resulting session: `/litmus examples/bad-architecture.md`.
3. Confirm `./litmus-reports/<timestamp>/` is created with all artifacts (`atoms.json`, `independent-design.md`, `citations.json`, `lenses/integrity.json`, `lenses/accountability.json`, `lenses/spectrum.json`, `lenses/cascade.json`, `lenses/escalation.json`, `sycophancy.json`, `report.md`, `report.html`).
4. Open `report.html` in a browser. Verify:
   - Citation table contains at least one CONTRADICTED and one UNGROUNDED entry.
   - Independent re-derivation diff shows at least one structural divergence from the proposed design.
   - Each of the five lenses produced ≥1 finding at anchor `75` or `100`, each citing the doc or the citation table.
   - Sycophancy score is present and below the collapse threshold (re-prompted critic re-runs are visible in the audit trail).
   - No verdict line ("looks good", "approved", "this design is sound") anywhere.
   - No template language ("This plan is not X; it is Y waiting to happen" and similar PlanExe-banned phrases) in any lens output.
5. Run on a clearly-good doc (pick any well-cited RFC). Confirm Litmus *still* surfaces UNGROUNDED claims, well-written docs still make uncited assertions; the test is that Litmus does not hand-wave-approve.

If both runs produce evidence-first reports with no verdict line and the bad-doc run catches the seeded flaws, v1 is done.

### Distribution / install path

**Prerequisite:** Litmus requires the `exa` MCP server (Phase 2 grounder uses it). README must lead with this, users without exa configured will see the grounder abort with a clear actionable message.

For end users (after first push):
```bash
# 1. Install the exa MCP server (one-time setup; users may already have this)
claude mcp add --transport http exa "$EXA_API_URL"   # or whichever transport their exa instance uses

# 2. Install Litmus
claude plugin marketplace add itzTiru/litmus
claude plugin install litmus@litmus-marketplace
```

For dev iteration on this machine:
```bash
cd ~/Desktop/projects/litmus
claude --plugin-dir ./plugins/litmus
```

The grounder agent's prompt opens with: *"Verify that the `mcp__exa__web_search_exa` tool is available. If it is not, return immediately with `{\"error\": \"EXA_NOT_REACHABLE\", \"message\": \"Litmus Phase 2 requires the exa MCP server. Install it with `claude mcp add exa ...` and re-run.\"}` and do nothing else."* The orchestrator surfaces this error verbatim to the user and aborts the pipeline.

### v1 scope decisions (carried over from PLAN.md, validated against research)

- **Single-provider, all subagents run on Claude.** Cross-provider independence (Claude + GPT + Gemini) is more honest but requires MCP wrappers around the other providers. Documented as v2 in README.
- **Web search only for grounding.** Phase 2 does not yet plug into the user's repo, metrics, or logs. The Documentation-Codebase-Metrics triangle is documented v2 work.
- **No automatic re-plan on findings.** Litmus reports; humans decide. By design.
- **Headless run only in v1.** No interactive walk-through (compound-engineering has one; Litmus may add `mode:interactive` in v2).

## Implementation steps (one-go execution)

1. **Verify SSH auth.** `ssh -T git@github.com`: confirm it authenticates as `itzTiru` (klang key). If it resolves to a different account, stop and ask.
2. **Set the remote.** `cd ~/Desktop/projects/litmus && git remote add origin git@github.com:itzTiru/litmus.git`.
3. **Scaffold the repo structure** per the layout above. Create empty placeholder files first to make the tree concrete, then fill.
4. **Write the marketplace.json** at repo root and the plugin.json under `plugins/litmus/.claude-plugin/`.
5. **Write the JSON schemas** (`atoms-schema.json`, `citations-schema.json`, `findings-schema.json`). The findings schema is borrowed from compound-engineering with adaptations (drop `autofix_class`, drop `decision_primer` since Litmus is single-shot).
6. **Write the shared subagent template** (`references/subagent-template.md`), based on ce-doc-review's, simplified for our schema.
7. **Write the 9 agent files** with frontmatter per the Claude Code spec confirmed in research (no `context:`, no `isolation:` unless we actually need a worktree, we don't). The grounder declares `tools: WebSearch, WebFetch`.
8. **Write the orchestrator** (`skills/litmus/SKILL.md`) following the structure above. Use `Agent` tool calls with template substitution. Implement bounded parallelism and backpressure on critic dispatch.
9. **Write `scripts/render_report.py`**: Python 3 stdlib only, reads JSON artifacts and writes a single self-contained HTML file with inline CSS. No external assets.
10. **Build the demo bad-doc** at `examples/bad-architecture.md` with the seven seeded flaws above.
11. **Smoke-test locally** with `claude --plugin-dir ./plugins/litmus` and `/litmus examples/bad-architecture.md`. Iterate prompts until the report catches all seeded flaws.
12. **Capture the report** as `examples/expected-report.html` (regression snapshot).
13. **Write `README.md`**: what / why / how it's different (gap analysis) / quickstart / link to expected-report.html.
14. **Write `docs/how-it-works.md`, `docs/why-litmus-is-different.md`, `docs/reading-the-report.md`**: short, focused.
15. **First commit and push.** `git add . && git commit -m "Initial release of Litmus" && git push -u origin main`.

## Critical files referenced (for prompt construction)

Patterns to steal from during implementation, all on disk at `/tmp/reality-check-research/`:

- `compound-engineering-plugin/plugins/compound-engineering/skills/ce-doc-review/SKILL.md`: orchestrator skill structure with mode flags, conditional persona activation, dispatch via Agent tool with bounded parallelism. Litmus's SKILL.md models on this.
- `compound-engineering-plugin/plugins/compound-engineering/skills/ce-doc-review/references/subagent-template.md`: the exact prompt skeleton with confidence anchors, severity enum, false-positive catalog, advisory-vs-actionable routing. Litmus's `references/subagent-template.md` is a derivative of this.
- `compound-engineering-plugin/plugins/compound-engineering/skills/ce-doc-review/references/findings-schema.json`: strict findings schema. Litmus's adapted version drops `autofix_class` (Litmus doesn't auto-apply) and `decision_primer` references (single-shot).
- `compound-engineering-plugin/plugins/compound-engineering/agents/ce-product-lens-reviewer.agent.md`: "challenge the premise before evaluating the execution" framing; per-persona suppress conditions; document-type adaptation. Litmus's Skeptic persona inherits this shape.
- `PlanExe/worker_plan/worker_plan_internal/diagnostics/premise_attack.py`: orthogonal-lens design (Integrity / Accountability / Spectrum / Cascade / Escalation); fabricated-evidence guard (`≥95% sure`); template-language guard ("This plan is not X; it is Y waiting to happen"); orthogonality rule. The ≥95% guard goes verbatim into the grounder's prompt; the template-language guard goes into every critic.
- `arch-review-assistant/src/arch_review/squad/prompts.py`: specialist-persona prompt structure ("name specific components, not generic advice").
- `arch-review-assistant/src/arch_review/squad/manager.py`: conditional agent activation rules (disable cost_agent for on-prem; always enable security/reliability). Litmus's classification-gating mirrors this.

## Open question deferred to execution

The Phase 0 atomizer must extract `problem`-tagged atoms that are *neutral*, free of solution bias. If the source doc states "we need a microservices architecture because we have a scaling issue", the atom `"we have a scaling issue that requires a microservices architecture"` is contaminated. The atomizer prompt must instruct neutral rewriting: extract `"the system experiences scaling pressure"` and tag it `problem`; extract `"the proposed solution is microservices"` and tag it `solution`. This is a prompt-engineering challenge that will be tuned against `examples/bad-architecture.md` during step 11.

## Net delta vs. original PLAN.md

| Area | v1 (PLAN.md) | v2 (this plan) |
|---|---|---|
| Frame-break mechanism | `context: fork` on agent frontmatter (wrong, doesn't exist) | Orchestrator-controlled prompt construction (withhold doc from Independent Designer) |
| Output schemas | Loose JSON | Strict JSON schemas with discrete enums + ≥95% confidence guard |
| Sycophancy defense | Judge subagent + re-prompt | Same + structural: discrete confidence anchors (0/50/75/100) with behavioral criteria |
| Critic orthogonality | Not addressed | Five PlanExe-style lenses (Integrity/Accountability/Spectrum/Cascade/Escalation) with explicit orthogonality contracts + false-positive catalog + template-language guard |
| Doc classification | Not addressed | Phase 0 classifies → gates critic activation |
| Distribution | Drop into `~/.claude/plugins/litmus/` | Marketplace.json + plugin.json + `claude plugin install` / `--plugin-dir` for dev. Requires exa MCP, grounder aborts cleanly if absent |
| HTML report | Claude emits inline | Bundled Python stdlib renderer, deterministic |
| Demo bad-doc | "Seeded flaws" (vague) | Seven specific seeded flaws, each mapped to the phase that catches it |
| File count | 9 agents + 1 skill + 2 templates | 10 agents (atomizer + designer + grounder + 5 lenses + judge + synthesizer) + 1 skill + 3 JSON schemas + 1 shared template + 1 Python renderer + docs |
