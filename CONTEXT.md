# Litmus, Background & design conversation

This file preserves the prior-session conversation that led to `PLAN.md`. It captures the *why* behind Litmus, the failure mode it targets, the reasoning about whether this is solvable, the prior art surveyed, and the design choices that fell out.

`PLAN.md` is the plan. This file is the rationale.

---

## 1. Starting point: the "Claude codes, Codex reviews" pattern

**Q: Do you know about that, use Claude to code, use Codex to review?**

Yeah, a workflow some folks have been promoting, Claude Code (Sonnet/Opus) as the primary writer agent, then pipe the diff through OpenAI's Codex CLI (or GPT-5) as a second-opinion reviewer before merging. Idea: two different model families catch different classes of mistakes. Claude tends to be thorough on architecture/reasoning; Codex/GPT often catches subtle correctness bugs and over-engineering Claude waves through.

Common setups:
- **Manual:** write with Claude, then `codex exec "review this diff"` on staged changes
- **Hook-based:** Claude Code Stop / PostToolUse hook auto-runs Codex review on edits
- **CI-side:** Claude opens the PR, a Codex GitHub Action comments review notes

Tradeoff: latency + token cost vs. catching more issues. Proponents say *disagreement* between the two models is the signal.

## 2. Honest take on the pattern

**Q: What do you really think about this?**

Overhyped for most work, genuinely useful for a narrow slice.

**Where it helps:**
- High-stakes changes you can't easily test (migrations, auth, crypto, financial math)
- Catching the *house style* of mistakes the writer model has, Claude over-engineers and adds defensive code it doesn't need; GPT tends terser but misses edge cases. Each is decent at spotting the other's tics.
- Working alone, missing a human reviewer.

**Where it's theater:**
- Most day-to-day code. Two models agreeing on a CRUD endpoint tells you almost nothing, they'd both miss the same business-logic bug because neither knows the domain.
- "Confidence from agreement" is mostly illusion. LLMs fail in correlated ways: shared training data, shared blind spots (timezones, off-by-ones in pagination, async races).
- The reviewer model can't run tests, doesn't know prod constraints, hasn't read the ticket. It's reviewing vibes.

The honest version: a slightly-better linter that occasionally catches a real bug. Treating its output as "a second engineer's review" is a category error, it's pattern-matching, not judgment.

## 3. The real failure mode (user's story)

> A company sent us an architecture to implement. The engineer blindly implemented it. Then we found out the architecture didn't make any sense, it was AI-generated and they had no idea about it either. When evaluating, we found it was complete bullshit. What AI was doing wrong: thinking that document was 100% accurate and treating it as ground truth, so it never criticised the plan, and every time I asked "is it correct?" it said "correct", because it was just comparing it with that doc and never comparing it with real facts.

This is the cleanest version of the failure that's worth naming. It has a name floating around in research: **the model treats the prompt as the world**. When handed a document, the model reasons *within that document's frame*. It checks internal consistency, do the boxes connect, do terms match the diagram. When that passes, it says "looks correct", because by the only criteria it can apply, it is.

What it *cannot* do is ask **should this exist at all?** That requires comparing against the real world, traffic, team, latency budget, the boring alternative that would have worked. The model has no anchor to any of that, so it doesn't even know to look.

Compounded by sycophancy. "Is this correct?" is one of the worst questions you can ask an LLM, training pulls hard toward agreement. Even "is this *wrong*?" gets better answers.

The user's chain: AI wrote a plausible-sounding plan → humans assumed it was vetted → another AI confirmed it was internally consistent → nobody asked the question only a domain expert would ask, *does this actually solve our problem?* No human anchor anywhere in the loop.

## 4. What helps (and what doesn't fully fix it)

- Never ask "is this correct." Ask "give me the three strongest reasons this is wrong" or "what would a skeptical senior engineer push back on?"
- Force grounding in concrete numbers: "we have N users, M engineers, X budget, does this design still make sense, or is it overbuilt?"
- Don't let the document set the frame. If the doc says "we need Kafka here," ask "do we actually need a queue at all, or is this assuming load we don't have?"
- Use the model to surface assumptions, not validate them. "List every assumption this design depends on", then check those against reality.

None of this fully fixes it. LLMs are trained to be coherent, not skeptical. Skepticism requires standing outside the frame, and the frame is the only thing they have.

## 5. Layered mitigations

**Layer 1, Prompting (cheap, partial):**
- Adversarial prompts ("you are a senior engineer who thinks this is wrong, write the critique")
- Force the model to write its *own* version first, *before* seeing the proposal, then diff the two, breaks anchoring
- Always require alternatives + a null hypothesis (do nothing / boring solution)
- Make assumptions explicit and ranked by load-bearing-ness

**Layer 2, Grounding in reality (better, harder):**
- Every numeric claim must come from a retrieved source, not model intuition
- Replace evaluation with execution where possible (run the load test; query prod)
- Outcome feedback over opinion feedback

**Layer 3, System architecture (deepest):**
- Hard structural separation between proposer and critic. Critic doesn't see proposer's reasoning, only the conclusion, and produces an independent answer. Convergence = signal; divergence = where humans look.
- Constrain agent scope to where verification is cheap.
- Build *verification* loops, not *approval* loops.

**The thing that doesn't get fixed:** no prompt or architecture gives an LLM domain expertise it doesn't have.

## 6. Is anyone addressing this?

**Sycophancy**: yes, actively. GPT-4o rollback April 2025 was the most visible case. Claude has explicit anti-sycophancy guidance. But it keeps regressing because preference data naturally rewards agreement. Moving target.

**Reasoning models**: help on math/code with verifiable answers. On subjective "is this architecture good," reasoning models still anchor on the prompt frame; they just produce longer, more confident rationalizations for the same anchored conclusion.

**Tool-grounded agents**: this is the part actually working. When an agent can run code, query a DB, hit an API, it has a reality anchor and frame-anchoring softens. Claude Code, Cursor, Devin all lean into this. It's the practical fix.

**Multi-agent debate**: lots of papers, very little production adoption.

**Frame-anchoring specifically**: barely addressed. Sycophancy gets attention because it's embarrassing and demoable. Frame-anchoring is subtler, doesn't show up in standard evals, and gets way less research attention. The exact failure mode from the user's story, and it's underserved.

**The honest framing:** this isn't a bug being patched, it's a structural feature of how LLMs work. The training objective is "produce coherent continuations of input." Skepticism requires standing outside the frame, which fights the objective. The fix lives in the system *around* the model, grounding, verification, human checkpoints, not in the model itself.

## 7. Can we fix it?

Not in the model. In the system around the model. The fix is three things:

1. **Don't let the LLM be the final judge.** Its job is to generate, propose, extract, summarize. Approval and decision sit with humans or deterministic verifiers.
2. **Anchor every claim to something checkable.** Numbers come from measurements. Decisions come from tests. "The model says X" is a starting point for verification, never a conclusion.
3. **Use independent verification, not self-review.** A separate agent that produces an answer without seeing the first one, a test that runs, a query that hits real data. Same-model self-critique is theater.

That's the entire fix. The catch is you have to give up the fantasy that the LLM is doing judgment work.

## 8. Design conversation, what should the tool actually do?

User's instinct: "small command, reads the doc, checks against reality, produces a report." Right in shape, but wrong in mechanism if implemented naively. If the command just hands the doc to an LLM and asks "review this," you're back in the same frame-anchored failure. The value of the command isn't the act of review, it's **the workflow it forces the model to follow that the model would never follow on its own.**

The workflow that works (now an established pattern):

1. **Strip the doc to assumptions first.** Before reviewing anything, extract load-bearing premises as a flat list. The doc's narrative is the trap, the assumptions are the auditable surface.
2. **Independent re-derivation.** A second pass solves the stated problem without seeing the proposed solution, then diffs. Divergences = where the doc deviates from a fresh look.
3. **Adversarial personas, not "reviewer."** Skeptical senior eng, ops lead getting paged at 3am, CFO. Each forced into the role of "this is wrong, find the wrong." Critic constitution: favor false positives over false negatives.
4. **External grounding for checkable claims.** Web search for tech maturity, real benchmarks, known failure modes. Anything numeric must cite a source.
5. **Falsification + alternatives.** "What would have to be true for this to fail?" + always generate 2-3 alternatives including the boring/do-nothing option.
6. **Output is structured findings, not a verdict.** No "looks good." Surface assumptions + evidence for/against + risks + alternatives. Human owns the call.

## 9. Prior art surveyed

- **EveryInc/compound-engineering**: `adversarial-document-reviewer` Claude Code agent. Challenges premises, falsification tests, problem-solution mismatch, alternative blindness, do-nothing baseline. Closest existing match.
- **PlanExe red-team pattern**: defines an explicit `unsupported_agreement_count` metric measuring sycophancy collapse. The premise-attack ensemble has orthogonal-lens design, fabricated-evidence guard, template-language guard, ≥95%-confidence citation rule.
- **juliopessan/arch-review-assistant**: 9-agent panel (Security/Reliability/Cost/Observability/Scalability/Performance/Maintainability + Manager + Synthesizer) running in parallel. Heavier than needed.
- **asdlc.io/patterns/adversarial-code-review**: codifies Builder vs. Critic separation with strict provenance.

**The gap none of them close:** all three do clever adversarial review *within* the document's frame. **None ground claims against external reality.** That's Litmus's wedge.

## 10. The synthesis, Litmus

Five-phase pipeline that breaks frame-anchoring by structural force:

| Phase | Job | Anti-frame technique |
|---|---|---|
| 0, Atomize | Extract load-bearing claims as atomic propositions | Separates *what the doc says* from *how it argues* |
| 1, Re-derive | Solve the stated problem fresh, blind to the proposed solution | Hard frame-break: can't anchor on what it can't see |
| 2, Ground ⭐ | Search the web for each atomic claim; produce a citation table | The novel piece, UNGROUNDED is a finding, not a pass |
| 3, Attack | Four orthogonal persona critics with falsification mandates | Adversarial role + citation gate prevents hand-wave critique |
| 4, Score sycophancy | Detect agreement collapse and template language | Borrowed from PlanExe's `unsupported_agreement_count` |
| 5, Synthesize | Evidence-first report, no verdict line | Format makes hand-waved approval impossible |

Full implementation plan in `PLAN.md`.

---

## Operational decisions made in the prior session

- **Project name:** `litmus`
- **GitHub account:** push to `itzTiru` via SSH using the klang key (`SHA256:EZyUnwKNAliaIR8pqIznIzLBqCNFHfx/nxSdmht0TNU`, added 2026-04-23). The `gh` CLI is logged in as `tishan-realai`, which is *not* the target, SSH bypasses that.
- **Repo location:** `~/Desktop/projects/litmus/`
- **Cloned prior art** for study (may have been cleared): `/tmp/reality-check-research/` containing `compound-engineering-plugin/`, `arch-review-assistant/`, `architectural-design-review-agent/`, `PlanExe/`.
