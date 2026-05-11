# Reading a Litmus report

The report is structured for audit, not for skim. Here is the order to
read it in, and what each section is for.

## Skim path (5 minutes)

1. **Banner and TL;DR.** Counts and classification only. Not a verdict.
   Treat the TL;DR as an index, not a summary.
2. **Section 4, Independent Re-derivation Diff.** Start here, not at
   the citation table. The diff between what the doc proposed and what
   an independent doc-blind designer produced is the single most
   informative section for catching frame-anchoring.
3. **Section 1, Citation Table, filtered to CONTRADICTED.** Any
   CONTRADICTED row is an external source disputing a doc claim.
   Investigate before accepting the proposal.
4. **Section 3, Falsification Conditions.** Ranked. These are the
   failure modes anchored at 75 or higher that name concrete triggers.

If you have only 5 minutes, those four are the ones to read.

## Full read (20 to 30 minutes)

After the skim path, read every lens subsection in Section 4. Each lens
output has been audited by the sycophancy judge; any lens that was
re-prompted is noted, and the audit directory contains both pre- and
post-re-prompt outputs.

Then read Section 2's UNGROUNDED entries. A high UNGROUNDED count is
itself a finding. The doc made claims; the world did not corroborate
them. Investigate each load-bearing UNGROUNDED claim before treating
the proposal as actionable.

Section 5 (Alternatives) and Section 6 (Open Questions) are where you,
the human reviewer, take ownership. Litmus surfaces options; it does
not decide.

## Section-by-section guide

### Banner

Counts, classification, generation timestamp. The banner is not a
verdict. A doc with zero CONTRADICTED entries and zero anchor-100
findings is not "approved by Litmus"; it just means Litmus did not
surface those specific failure modes. Many failure modes are not
externally checkable.

### TL;DR

Scannable summary. Use it to find which sections to read first. Do not
treat it as the conclusion.

### 1. Citation Table

The novel piece. Every load-bearing claim in the doc that admits
empirical check has an entry here.

- **GROUNDED.** External source supports the claim. The source URL and
  verbatim quote are in the row. Read the quote and verify it actually
  supports the claim as paraphrased.
- **CONTRADICTED.** External source disputes the claim with specifics.
  This is a stop signal. Read the source quote and the doc claim
  side-by-side.
- **UNGROUNDED.** Litmus searched, found nothing that confirms or
  denies. This is a finding, not a passing grade. Three
  interpretations: (a) the claim is true but unmeasured publicly, (b)
  the claim is wrong and nobody has written about it, (c) the claim
  lives in private data Litmus cannot access. Decide which.
- **UNFALSIFIABLE.** Value judgement or unmeasurable opinion. Out of
  grounding scope. Often legitimate but worth marking.

The "Searched queries" column on UNGROUNDED rows lets you verify the
search was reasonable. If the queries look thin, the UNGROUNDED status
may be premature.

### 2. Independent Re-derivation Diff

Read this first after the banner. Phase 1 spawned an independent
designer that received only the problem-statement atoms, never the
source doc, and produced a fresh design. The diff shows where the
proposed design diverged from what a fresh look produced.

Three patterns to look for:

1. **Material divergence.** The independent designer chose a different
   technology, a different architectural shape, or a different
   sequencing. Read the divergence carefully; it usually means the doc
   made a choice that anchored on the proposer's preferences rather
   than on the problem.
2. **Convergent design with shared assumptions.** The proposed and
   independent designs look similar. Read the *shared assumptions*
   listed in this section. Those are the assumptions Litmus did not
   interrogate. They are still load-bearing.
3. **Independent designer proposes "do nothing".** A strong signal
   that the proposal may be solving a problem that doesn't need
   solving at the scale stated.

### 3. Falsification Conditions

Ranked findings whose `why_it_matters` named a forward-looking failure
trigger. Format: "If X, then Y. [lens finding F-NNN, supported by
atom_id status]".

These are the most useful findings for go/no-go decisions. Each
condition is testable; you can ask the doc owner "what is your evidence
that X does not hold?".

### 4. Lens Findings

One subsection per activated lens. Within each, findings are grouped by
confidence anchor:

- **Anchor 100.** Airtight. Evidence directly confirms the
  consequence. Read every one.
- **Anchor 75.** Actionable. Names a concrete consequence. Read every
  one.
- **Anchor 50 (FYI).** Advisory. Verified real but won't break
  anything concrete. Skim.

If a lens was re-prompted (the sycophancy judge flagged it), the
subsection has a note. The displayed findings are the *post-re-prompt*
output; the pre-re-prompt is in the audit directory.

**Cross-lens agreement.** If two orthogonal lenses surfaced findings
rooted in the same atom, the synthesizer marks it with "also surfaced
by <lens>". Cross-lens agreement is amplifying signal: same flaw,
different attack angle.

The five lenses' domains:

| Lens | Question it asks |
|---|---|
| Integrity | Is the doc internally sound, consistent, and supported by its own evidence? |
| Accountability | Who is on the hook for each promise the doc makes? |
| Spectrum | What axes did the doc never consider? |
| Cascade | What else moves when this moves, and over what time horizon? |
| Escalation | How does this fail over months and years, not at t=0? |

### 5. Alternatives

Pulled from the Independent Designer's three ranked alternatives
(including a do-nothing baseline) and augmented by any alternatives
proposed by lens findings. Each alternative includes when it's the
right choice and when it's wrong.

The do-nothing option is always present. A strong do-nothing case from
the Independent Designer is a stop-and-think signal.

### 6. Open Questions for Humans

Explicit list of things Litmus cannot decide. Treat this as a punch
list for the proposal owner before proceeding.

### 7. Audit Trail

Artifact paths, lens activation rationale, re-prompts. Lets a human
re-trace every claim in the report back to its source.

## What Litmus does not tell you

Things the report deliberately does not say:

- Whether the proposal is "good" or "bad" overall.
- Whether to approve or reject the proposal.
- Whether the team should proceed.
- Whether the architecture is "sound".

If you find yourself looking for those signals, you are doing it
wrong. Read the diff. Read the contradictions. Read the falsification
conditions. Then you make the call.

The whole reason Litmus exists: an AI told a team a doc looked correct,
and the team implemented it faithfully. Litmus's job is to make sure
that next time, a human is reading evidence, not a verdict.
