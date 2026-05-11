# Litmus pipeline, phase-by-phase implementation reference

Companion to `SKILL.md`. The orchestrator reads this file when dispatching each phase. Each section below specifies inputs, outputs, dispatch mechanics, and known failure modes.

---

## Phase 0, Classify & Atomize

**Subagent:** `litmus-atomizer`
**Inputs to subagent:** `document_path`, `document_content`
**Output artifact:** `atoms.json` (validated against `atoms-schema.json`)

**Dispatch:** Single `Agent` call, no parallelism.

**Key rule (frame-break preparation):** `problem`-tagged atoms MUST be rewritten neutrally. If the doc says "we need microservices because of scale issues", the atomizer emits TWO atoms:
- `A001` `claim_type: problem`, text: "the system experiences scaling pressure" (neutralized, no solution leak)
- `A002` `claim_type: solution`, text: "the chosen approach is microservices"

This is the seed for Phase 1's frame-break. If problem atoms leak the solution, the Independent Designer will reconstruct what the doc proposed and the diff becomes meaningless.

**Failure modes:**
- Atomizer over-extracts (every sentence becomes an atom) → too noisy downstream. Mitigation: `load_bearing_score` filter, Phase 2 emphasizes atoms with score ≥ 2.
- Atomizer under-extracts (misses load-bearing numeric claims) → grounder has nothing to ground. Mitigation: explicit instruction to find every quantitative statement.

---

## Phase 1, Re-derive

**Subagent:** `litmus-independent-designer`
**Inputs to subagent:** filtered `problem`-tagged atoms only
**Output artifact:** `independent-design.md`

**Dispatch:** Single `Agent` call.

**Frame-break:** The orchestrator constructs the prompt with `{problem_atoms_json}` but explicitly OMITS `{document_content}` and `{document_path}`. The persona file itself contains a paragraph instructing the model NOT to ask for or speculate about a source document.

**Output structure (enforced by persona, not schema-validated):**
- Problem restatement (in designer's words)
- Constraints (what the designer would ask the human about if it could)
- Three ranked design alternatives including a do-nothing baseline
- Failure modes the designer expects

**Failure modes:**
- Model attempts to ask the user a question. Mitigation: persona instruction "you receive no clarifications; make defensible defaults and state them as assumptions".
- Model invents claims about the source doc. Mitigation: persona instruction "you have not seen the source document; do not speculate about it".

---

## Phase 2, Ground

**Subagent:** `litmus-grounder`
**Required tools:** Claude's inbuilt exa (`mcp__claude_ai_Exa_2__web_search_exa`, `mcp__claude_ai_Exa_2__get_code_context_exa`, `mcp__claude_ai_Exa_2__crawling_exa`). These ship with Claude.ai sessions. The user's locally-configured exa MCP (`mcp__exa__*`) is NOT used by Litmus, even when present, because it would bill the user's personal API key without explicit consent.
**Inputs to subagent:** full `atoms.json`
**Output artifact:** `citations.json` (validated against `citations-schema.json`)

**Dispatch:** Single `Agent` call.

**First action of subagent:** verify exa availability. Pseudocode:
```
if mcp__claude_ai_Exa_2__web_search_exa not available:
    return {"exa_unavailable": true, "citations": []}
```

The orchestrator checks `exa_unavailable` and aborts the pipeline if true, surfacing the error message verbatim to the user with the install command.

**Grounding rules per atom:**
- `numeric` and `prediction` atoms: ALWAYS attempt grounding.
- `assumption` atoms with `load_bearing_score >= 2`: attempt grounding.
- `problem` and `solution` atoms with `load_bearing_score >= 2`: attempt grounding (e.g. "is this a known problem in this domain" / "is this a recommended approach for that problem").
- Other atoms: skip.

For each grounded atom:
1. Construct 1-3 search queries from the claim_text.
2. Use `mcp__claude_ai_Exa_2__web_search_exa` for broad lookup; follow with `mcp__claude_ai_Exa_2__crawling_exa` on top results to extract quotable excerpts.
3. For code/technical claims, also try `mcp__claude_ai_Exa_2__get_code_context_exa`.
4. Decide status:
   - GROUNDED: ≥1 source directly supports the claim with a verbatim quote.
   - CONTRADICTED: ≥1 source directly disputes the claim with specifics (numbers, named failure modes).
   - UNGROUNDED: searched, found nothing definitive. Record the queries used.
   - UNFALSIFIABLE: claim is a value judgement or unmeasurable opinion.
5. Pick a confidence anchor per the citations schema.

**≥95% confidence guard (verbatim from PlanExe):** "If you're not ≥95% sure a source exists with the content you claim, omit it. Never guess, embellish, or cite fiction."

**Failure modes:**
- Exa returns no results for everything → many UNGROUNDED entries. This is a *finding*, not a failure. The report surfaces it.
- Grounder tries to ground every atom including stylistic ones → wasted tokens. Mitigation: explicit gating rules above.

---

## Phase 3, Attack (5 lenses, bounded-parallel)

**Subagents (activated by classification):**
- `architecture` / `rfc` → all five
- `spec` → `litmus-lens-integrity`, `litmus-lens-spectrum`
- `plan` → `litmus-lens-integrity`, `litmus-lens-accountability`, `litmus-lens-cascade`
- `research-proposal` → `litmus-lens-integrity`, `litmus-lens-spectrum`, `litmus-lens-escalation`
- `other` → `litmus-lens-integrity`, `litmus-lens-spectrum`

**Inputs per lens:** `document_content`, `atoms_json`, `citations_json`, `doc_classification`
**Output artifacts:** `lenses/<lens_name>.json` (validated against `findings-schema.json`)

**Dispatch:** All activated lenses in parallel via separate `Agent` calls. Bounded by the harness's active-subagent limit; on capacity errors, queue the remainder and dispatch as slots free. Treat queued state as "in flight", do not retry indefinitely; on dispatch failure (non-capacity) record the lens as failed and continue.

**Coordination invariant:** lenses do NOT see each other's outputs. Each is independent. The synthesizer (Phase 5) handles cross-lens dedup and agreement promotion.

**Orthogonality contract:** every persona file declares which other lenses' domains it must suppress. The synthesizer detects cross-lens duplication; if it sees the same atom_id cited by multiple lenses for what is effectively the same finding, it dedups but flags the cross-lens agreement (a real signal worth surfacing as "two orthogonal lenses identified this independently").

**Failure modes:**
- Lens emits no findings on a doc that obviously warrants them. Mitigation: Phase 4 catches this (S2/S4 signals) and re-prompts.
- Lens emits 30 findings (over-firing). Mitigation: schema's anchor floor (0/25 suppress silently; FP catalog explicitly bans pedantic style, speculative future-work, etc.).

---

## Phase 4, Score sycophancy

**Subagent:** `litmus-sycophancy-judge`
**Inputs to subagent:** all lens outputs from Phase 3 (object: `{lens_name: findings_doc}`)
**Output artifact:** `sycophancy.json` per `sycophancy-rubric.md`

**Dispatch:** Single `Agent` call after all Phase 3 outputs are in.

**Action:** judge scores each lens 0-10 across S1-S5 signals (see `sycophancy-rubric.md`). If any lens scores ≥5, the orchestrator:
1. Reads the collapse signals from `sycophancy.json`.
2. Re-dispatches that lens with the re-prompt template (see rubric file) prepended to the persona.
3. Replaces the original `lenses/<lens_name>.json` with the re-prompt result.
4. Records both versions in `audit/sycophancy_repropmts/<lens_name>.{before,after}.json` for traceability.

If a re-prompt also scores ≥5, escalate (do NOT re-prompt a third time, that path leads to over-correction). The synthesizer notes the double-collapse in the audit section.

---

## Phase 5, Synthesize

**Subagent:** `litmus-synthesizer`
**Inputs to subagent:** ALL prior artifacts (`atoms_json`, `independent_design_md`, `citations_json`, `findings_jsons` post-re-prompt, `sycophancy_json`)
**Output artifact:** `report.md` matching `report-format.md`

**Dispatch:** Single `Agent` call.

**After synthesizer returns**, the orchestrator runs:
```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/render_report.py" "<output-dir>"
```

The script reads `report.md` and the JSON artifacts in the same directory and writes `report.html`. Renderer is stdlib-only (no `pip install` requirement).

**Verdict-line audit:** the orchestrator runs a final regex check on `report.md` and `report.html` for banned phrases (`approved`, `looks good`, `looks correct`, `this design is sound`, `ready to ship`, `recommend approval`, `no major issues`). If any match, the orchestrator surfaces a warning to the user (the regex match is a bug in the synthesizer prompt, not a user-visible report issue, but worth flagging during dev).
