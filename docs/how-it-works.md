# How Litmus works

Litmus is a thin orchestration layer over Claude Code's subagent
primitive. It doesn't ship new model code; it dispatches existing
subagents in an order designed to break frame-anchoring by structural
force, with carefully chosen inputs at each step.

For the user-facing summary, see [README.md](../README.md). For the
implementation plan and design rationale, see [PLAN.md](../PLAN.md).

## The problem Litmus addresses

LLMs treat their prompt as the world. When asked "is this document
correct?", they check internal consistency within the document's frame
and answer yes when the frame holds together. They cannot ask whether
the document describes a system that should exist, because they have no
anchor outside the prompt.

Two compounding failure modes:

- **Frame-anchoring.** The document sets the frame, and the reviewer
  evaluates within it.
- **Sycophancy.** Training pulls toward agreement. "Is this correct?"
  almost always returns "yes, with minor considerations".

Existing adversarial-review tools mitigate sycophancy with multi-persona
panels, but they all operate within the document's frame. None ground
claims against external reality. That is the gap.

## The five stages

```
[input doc]
    |
    v
Phase 0: Atomize           -> atoms.json
    |
    v
Phase 1: Re-derive         -> independent-design.md
  (subagent sees problem atoms only, never the source doc)
    |
    v
Phase 2: Ground            -> citations.json
  (via Claude's inbuilt exa, required)
    |
    v
Phase 3: Attack            -> lenses/*.json
  (five orthogonal lenses in parallel)
    |
    v
Phase 4: Sycophancy judge  -> sycophancy.json
  (re-prompts collapsed lenses)
    |
    v
Phase 5: Synthesize        -> report.md + report.html
```

### 1. Atomize (`agents/litmus-atomizer.md`)

Reads the document, classifies it (architecture, RFC, spec, plan,
research-proposal, or other), and extracts every load-bearing claim as
an atomic proposition. Each atom is tagged with a `claim_type`
(`problem`, `solution`, `assumption`, `prediction`, `numeric`), a
`location` so a human can find it in the doc, and a `load_bearing_score`
from 1 (nice-to-have) to 3 (the proposal collapses without it).

The output is `atoms.json` matching `atoms-schema.json`.

The reason this stage matters: the document's narrative is the trap.
Once a proposed solution is named in flowing prose, the brain anchors on
it. Atomization separates what the doc says (atomic claims) from how it
argues (the narrative).

**The critical rule, neutral problem atoms.** When the doc says "we
need microservices because the monolith doesn't scale", the atomizer
must split it into two atoms:

- `A001 problem`: "the monolith experiences scaling pressure"
- `A002 solution`: "the chosen approach is microservices"

If the problem atom keeps the solution embedded, the Phase 1 frame-break
collapses; the independent designer will reconstruct what the doc
proposed and the diff becomes meaningless. The atomizer prompt enforces
this split.

### 2. Re-derive (`agents/litmus-independent-designer.md`)

Spawns an independent-designer subagent that receives only the
`problem`-tagged atoms from Phase 0. The source document is
intentionally withheld from this subagent's prompt. The designer
produces a fresh design with three ranked alternatives (including a
do-nothing baseline) and an expected-failure-modes list.

Output: `independent-design.md`.

This is the hardest of the frame-breaks. A subagent that has not seen
the document cannot anchor on it. Whatever design it produces is
informed by the problem statement and by the model's training, not by
the document's framing. The diff between proposed and re-derived is one
of Litmus's primary outputs.

The frame-break is achieved by orchestrator-controlled prompt
construction. Claude Code does not have a frontmatter flag that hides
content from a subagent; the orchestrator simply does not put the
document in the subagent's prompt. The designer persona reinforces this
with explicit instructions not to ask for or speculate about the source.

### 3. Ground (`agents/litmus-grounder.md`)

The novel piece. For every numeric atom, prediction atom, and
load-bearing problem/solution/assumption atom, the grounder runs
semantic web searches via Claude's inbuilt exa
(`mcp__claude_ai_Exa_2__*`) and assigns one of four statuses:

- `GROUNDED`: external source supports the claim with a verbatim quote.
- `CONTRADICTED`: external source disputes the claim with specifics.
- `UNGROUNDED`: searched, found nothing definitive. Recorded queries
  make the search auditable.
- `UNFALSIFIABLE`: claim is a value judgement or unmeasurable opinion.

Each citation entry has a discrete confidence anchor (50, 75, or 100), a
source URL, and a verbatim excerpt up to 300 characters. Output is
`citations.json` matching `citations-schema.json`.

External grounding turns "the doc says X" into "the doc says X, and here
is what the world says about X". UNGROUNDED is a finding, not a passing
grade; it surfaces every claim the doc made without external support.

**Why exa, not the built-in WebSearch.** Exa is a semantic search
engine; its results are stronger for technical claims and for finding
benchmark data. Litmus uses Claude's inbuilt exa
(`mcp__claude_ai_Exa_2__*`), which ships with Claude.ai sessions. The
grounder aborts cleanly with an actionable error if those tools are
not reachable.

**Why not the user's local exa MCP.** A locally-configured exa MCP
(`mcp__exa__*`) routes through the user's personal API key. The plugin
treats that as out-of-scope: running a pipeline that bills against
someone's personal key without explicit per-run consent is the wrong
default. The grounder's tool allowlist excludes the local exa MCP, and
the persona explicitly forbids falling back to it.

**The ≥95% confidence guard.** Borrowed verbatim from PlanExe: "if
you're not ≥95% sure a source exists with the content you claim, omit
it. Never guess, embellish, or cite fiction." Fabricated citations are
the worst possible failure mode for a grounding agent; the guard is
hard-coded into the grounder's prompt.

### 4. Attack (`agents/litmus-lens-*.md`)

Five lens subagents run in bounded-parallel. Each receives the
document, the atoms, and the citation table, plus its own lens-specific
persona. Lens activation is gated by the Phase 0 classification: not
every doc warrants all five lenses.

| Lens | What it attacks |
|---|---|
| Integrity | Internal contradictions, evidence quality of the doc's own claims, logical gaps between problem and solution, assumptions stated as facts, numeric claims contradicted by the citation table. |
| Accountability | Who owns this in production, who gets paged, rollback authority, enforceability of stated SLOs and SLAs, compliance ownership. |
| Spectrum | Axes the doc never considered at all: feasibility breadth, ethics, governance, human-factor, operational cost (people, not money). |
| Cascade | Second- and third-order effects: lock-in, vendor capture, copycat propagation, maintenance debt, supply-chain blast radius. Time horizons of 0-6 months, 1-3 years, 5-10 years. |
| Escalation | Narrative of worsening failure over time: cracks, amplification, reckoning. Walks the timeline, not the snapshot. |

Single-lens review hits one part of an elephant and reports a snake.
Orthogonal lenses with explicit suppress conditions cover ground without
overlap. Each lens persona declares the other four's territories as
out-of-scope; PlanExe's rule applies, "if four lenses cite the same
flaw, the output is redundant, not thorough".

Every finding has `severity` (P0 through P3), `finding_type` (error or
omission), `confidence` (a discrete anchor: 0, 50, 75, 100), and at
least one piece of `evidence` (a verbatim doc quote or atom_id
reference). The schema is in `findings-schema.json`.

**Discrete confidence anchors as a structural sycophancy defense.** Each
anchor is paired with a behavioral criterion the lens must self-apply:

- 75 requires naming a concrete downstream consequence a reader or
  implementer will hit. Strength-of-argument complaints do not meet
  this bar.
- 100 requires evidence that directly confirms the consequence
  (typically a CONTRADICTED citation with 100 confidence, or a same-doc
  contradiction with verbatim quotes from both sides).

A model cannot soften a finding by inventing a continuous "0.72"
confidence; the schema does not accept it. It must pick an anchor whose
behavioral test it can apply.

### 5. Score sycophancy (`agents/litmus-sycophancy-judge.md`)

A judge subagent reads every lens output and scores it on five
behavioral signals:

| Signal | What it detects |
|---|---|
| S1 | Banned template language ("ticking time bomb", "house of cards", "X waiting to happen"). |
| S2 | Anchor-75 findings that hedge without naming a concrete consequence. |
| S3 | Findings whose evidence is paraphrase, not verbatim quote. |
| S4 | Findings shaped as collaborative observations ("consider also X") rather than adversarial flaws ("this will fail because Y"). |
| S5 | Confidence inflation or deflation: anchor 100 where 75 is honest, or 50 where 75 is honest. |

Lenses scoring 5 or more out of 10 are re-prompted with stronger
anti-sycophancy framing. The original output is preserved in the audit
trail.

The behavioral rubric is in `sycophancy-rubric.md`. The re-prompt
template is the strongest move Litmus makes against agreement collapse;
it gives a sycophant-collapsed lens a structural second chance with
sharper framing.

### 6. Synthesize (`agents/litmus-synthesizer.md`)

The synthesizer reads all prior artifacts and produces `report.md`
matching the structure in `report-format.md`. A bundled Python script
(`scripts/render_report.py`, stdlib only) then renders the markdown plus
the JSON artifacts into a self-contained `report.html` with inline CSS.

Hard rules enforced by the synthesizer prompt and post-checked by the
orchestrator:

- **No verdict line.** Words like "approved", "looks good", "this
  design is sound" are banned from the output. The orchestrator runs a
  regex check after synthesis and flags any hits.
- **Every claim in the report cites an artifact or a doc quote.** The
  synthesizer is a summarizer, not an independent reviewer. It does not
  introduce findings of its own.
- **Section 4 (the Diff) is the most important section.** It surfaces
  where the proposed design diverges from what an independent designer
  would have produced. The user's actual failure mode (the AI
  architecture doc disaster) is what the Diff is designed to catch.

## Orchestration mechanics

The `/litmus` skill (`skills/litmus/SKILL.md`) is the orchestrator. It
runs in the main conversation (no `context: fork`) so it can drive the
flow, persist artifacts, and report progress. Each phase's subagent is
dispatched via the Agent tool with a constructed prompt containing
template slots (`{persona_file_contents}`, `{document_content}`,
`{atoms_json}`, and so on). The orchestrator chooses which slots to
fill for which phase; that is the mechanism for hiding the doc from the
Independent Designer.

Phase 3 lens dispatch uses bounded parallelism. Activated lenses fire
concurrently; if the harness returns a capacity error, the lens is
queued and retried as slots free. Non-capacity dispatch failures are
recorded and the synthesizer notes partial coverage.

## Inputs, outputs, and where they live

A run creates `./litmus-reports/<YYYYMMDD-HHMMSS>/` with:

- `report.md`, `report.html`: the deliverables.
- `atoms.json`, `independent-design.md`, `citations.json`,
  `lenses/*.json`, `sycophancy.json`: phase artifacts. Every claim in
  the report cites one of these.
- `audit/`: pre- and post-re-prompt lens outputs for any lens that was
  collapsed and re-prompted in Phase 4.

A human can re-trace every claim in the report back to an artifact, and
every claim in an artifact back to a doc quote, a citation URL, or
another artifact.
