# Why Litmus is different

A gap analysis against the leading prior-art adversarial-review tools.

## The shared failure mode

Every existing tool I surveyed runs clever adversarial review within
the document's frame. None of them ground claims against external
reality. They check internal consistency, surface contradictions,
role-play critics, but the entire conversation happens inside the
document's world.

That is the failure mode Litmus exists to break. The novel synthesis is
making external grounding a mandatory pipeline phase, not an optional
consideration.

## Comparison

The five questions worth asking of any adversarial-review tool:

1. Does it ground claims against sources outside the document?
2. Does it re-derive the proposal independently from the problem
   statement alone, so the diff catches frame-anchoring?
3. Does it use discrete confidence anchors with behavioral criteria,
   so the model cannot soften findings with a fake "0.72"?
4. Does it enforce orthogonality between critics, so the output isn't
   the same flaw cited four times?
5. Does it produce a standalone HTML report a human can audit
   end-to-end?

| Tool | 1 grounding | 2 re-derive | 3 anchors | 4 orthogonality | 5 HTML report |
|---|---|---|---|---|---|
| Litmus | yes (Claude inbuilt exa, ≥95% guard) | yes (Phase 1, doc-blind) | yes (0, 50, 75, 100, behavioral) | yes (5 lens contracts) | yes (Python stdlib renderer) |
| EveryInc compound-engineering | no | no (personas see the doc) | yes (the design Litmus borrows) | partial (suppress conditions, not lens-orthogonal) | no (markdown only) |
| PlanExe premise-attack | no | no (lenses receive the plan) | partial (≥95% citation, no anchor enum) | yes (5 orthogonal lenses) | no (JSON only) |
| arch-review-assistant | no | no | no (continuous confidence) | partial (domain-separated, no formal contracts) | no (markdown) |
| architectural-design-review-agent | no | no | no | no (single agent) | no (JSON) |

## EveryInc compound-engineering

[Repo](https://github.com/EveryInc/compound-engineering-plugin).

A polished Claude Code plugin for adversarial document review.
Multi-persona dispatch (product-lens, design-lens, security-lens,
scope-guardian, adversarial-reviewer), conditional persona activation by
document classification, and a strict findings schema with discrete
confidence anchors. Litmus borrows compound-engineering's anchor
design verbatim. The 0/25/50/75/100 enum with behavioral criteria is
the single most rigorous structural defense against sycophancy I have
seen in shipped code.

What it does not do: external grounding. Every persona evaluates the
document against the document. The product-lens reviewer can challenge
a premise (which is excellent), but only by reasoning about the
premise, never by checking the premise against a real-world source.

Litmus's contribution relative to compound-engineering: external
grounding as a mandatory Phase 2, plus an independent re-derivation
phase that is structurally not possible in compound-engineering's
architecture (all personas there receive the full doc).

## PlanExe premise-attack

[Docs](https://docs.planexe.org/proposals/56-adversarial-red-team-reality-check-for-plans/).

A Python ensemble that attacks plan documents from five orthogonal
angles: Integrity, Accountability, Spectrum, Cascade, Escalation. The
orthogonality contract is explicit and well-designed; PlanExe's rule
that "if multiple lenses cite the same flaw, the output is redundant,
not thorough" is gold. PlanExe also pioneered:

- The fabricated-evidence guard (≥95% confidence required for any
  cited source).
- The template-language guard ("This plan is not X; it is Y waiting to
  happen", banned as a signature phrase).
- The unsupported-agreement-count metric for sycophancy detection.

Litmus borrows all three guards verbatim and adopts PlanExe's lens
shape for Phase 3.

What PlanExe does not do: external grounding (the lenses argue with the
plan, not with reality), independent re-derivation, or output beyond
structured JSON. PlanExe is also not a Claude Code plugin; it's a
Python framework.

Litmus's contribution: external grounding, independent re-derivation,
Claude Code-native distribution, and a bundled HTML renderer.

## arch-review-assistant

[Repo](https://github.com/juliopessan/arch-review-assistant) (Python).

A nine-agent panel: Security, Reliability, Cost, Observability,
Scalability, Performance, Maintainability, plus a Manager and a
Synthesizer. The Manager analyzes the architecture and emits an
`OrchestrationPlan` choosing which specialists to activate. Litmus
borrows this pattern for classification-gated lens activation.

What it does not do: external grounding, independent re-derivation,
sycophancy detection, or formal orthogonality contracts. Specialists
are domain-separated but they can all surface the same issue from
different angles, producing noisy reports.

Litmus's contribution: orthogonality-by-construction (lenses cannot
fire on each other's territory), external grounding, independent
re-derivation, sycophancy detection with a re-prompt mechanism.

## architectural-design-review-agent

A single-call LLM that produces a JSON review of an architecture brief.
Useful as a baseline but not directly comparable; single-call review
cannot break frame-anchoring at all.

## The novel synthesis

Litmus's contribution is the combination, not any single piece:

1. Atomization with neutral problem extraction. Separates *what* the
   doc says from *how* it argues.
2. Doc-blind independent re-derivation. Produces a comparison baseline
   that is structurally impossible to anchor on the doc.
3. Mandatory external grounding via Claude's inbuilt exa. The wedge no
   prior tool closes.
4. Five orthogonal PlanExe-style lenses. Borrowed from PlanExe, with
   the orthogonality contract enforced by suppress conditions in each
   persona file.
5. Discrete sycophancy anchors with behavioral criteria. Borrowed from
   compound-engineering.
6. Sycophancy judge with re-prompt mechanism. Collapsed lenses get a
   structural second pass.
7. Evidence-first report with no verdict line. Bundled stdlib Python
   renderer for HTML, regex audit for banned approval language.

No single piece is novel. The synthesis is.

## What Litmus deliberately does NOT do

- **Replace human judgment.** Litmus surfaces evidence; humans decide.
  The report is structured so that hand-waved approval is structurally
  hard.
- **Auto-apply fixes.** Compound-engineering has an `autofix_class`
  field that allows safe automatic application of certain fixes. Litmus
  drops this; every finding is for a human to decide.
- **Carry decisions across runs.** Compound-engineering's
  `decision_primer` lets a multi-round review session remember what
  was rejected in prior rounds. Litmus is single-shot; v2 may revisit
  this.
- **Provide a single-line verdict.** "Looks good", "approved", "ready
  to ship", banned from the output entirely. The whole point is to
  make the report unsayable as a summary.

When an LLM is in the final-judgment seat, the AI-architecture-doc
disaster repeats. Litmus reports; humans decide. The boundary is
intentional.
