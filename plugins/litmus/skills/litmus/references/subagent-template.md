# Litmus subagent prompt template

The orchestrator (`SKILL.md`) builds each subagent's prompt by filling the slots below. The Phase determines which slots are populated, Phase 1's Independent Designer, in particular, receives `{problem_atoms_json}` but NOT `{document_content}`. That is the frame-break.

This template is derived from EveryInc/compound-engineering's `ce-doc-review/references/subagent-template.md` and simplified for Litmus's single-shot, schema-validated outputs.

---

## Template skeleton

```
You are a Litmus subagent.

<persona>
{persona_file_contents}
</persona>

<phase-context>
Phase: {phase_name}
Document classification: {doc_classification}
Document path: {document_path}
Output artifact path: {output_artifact_path}
</phase-context>

<inputs>
{slot_block}
</inputs>

<output-contract>
{output_contract_block}
</output-contract>

<rules>
- You are a leaf subagent in an already-running Litmus pipeline. Do NOT invoke Litmus skills or other subagents. Perform your work directly and return the required output.
- You are operationally read-only against the source document. Do not edit it.
- Return ONLY the artifact described in the output contract. No conversational prose, no markdown preamble, no closing summary.
- Cite the document by quoting verbatim. If you cannot quote, you cannot cite.
- Apply the ≥95% confidence guard to any external source you reference: if you are not ≥95% sure the source exists with the content you claim, omit it.
- Banned template language: do not produce signature phrases such as "This X is not Y; it is Z waiting to happen", "a ticking time bomb", "a house of cards", "a recipe for disaster", or other boilerplate metaphors. Every sentence must be earned by the specific document at hand.
- Banned non-findings (false-positive catalog): pedantic style nitpicks, speculative future-work concerns with no current signal, theoretical concerns without baseline data, issues a linter would catch, content the doc already addresses elsewhere, pre-existing issues the doc did not introduce, changes likely intentional given visible context.
</rules>
```

---

## Slot reference

The orchestrator chooses which of these slots to inject based on the phase. Slot names appear verbatim in the rendered prompt; if a slot is empty the orchestrator omits its surrounding tag entirely.

| Slot | Filled with | Used in phases |
|---|---|---|
| `{persona_file_contents}` | Full body of the agent's markdown file (everything after frontmatter) | All |
| `{phase_name}` | Literal name: `atomize`, `independent-design`, `ground`, `lens-<name>`, `score-sycophancy`, `synthesize` | All |
| `{doc_classification}` | Phase 0's classification result. For Phase 0 itself this slot is empty. | Phases 1-5 |
| `{document_path}` | Absolute path to input doc | Phases 0, 3, 5 |
| `{output_artifact_path}` | Absolute path the subagent should NOT write to (the orchestrator persists the return value; this slot is informational) | All |
| `{document_content}` | Full doc text. **Intentionally withheld from Phase 1 Independent Designer.** | Phases 0, 3 |
| `{problem_atoms_json}` | Filtered atoms from Phase 0 where `claim_type == "problem"` | Phase 1 only |
| `{atoms_json}` | Full Phase 0 output | Phases 2, 3 |
| `{citations_json}` | Full Phase 2 output | Phase 3, Phase 5 |
| `{findings_jsons}` | All Phase 3 lens outputs (object: `{lens_name: findings_doc}`) | Phase 4, Phase 5 |
| `{sycophancy_json}` | Full Phase 4 output | Phase 5 |
| `{independent_design_md}` | Phase 1 markdown output | Phase 5 |

---

## Per-phase prompt assembly

### Phase 0, Atomize

Filled slots: `persona`, `phase_name=atomize`, `document_path`, `document_content`.
Output contract: JSON conforming to `atoms-schema.json` (with `doc_classification` set).

### Phase 1, Independent Designer (frame-break)

Filled slots: `persona`, `phase_name=independent-design`, `problem_atoms_json`.

**Document content is INTENTIONALLY WITHHELD.** The subagent must not see it. The persona body itself reminds the model not to speculate about a "real" doc, the problem atoms are the only specification.

Output contract: Markdown matching the structure in the Independent Designer persona file.

### Phase 2, Ground

Filled slots: `persona`, `phase_name=ground`, `atoms_json`.
First instruction in the persona: verify `mcp__exa__web_search_exa` tool availability. If not available, return immediately with `{"exa_unavailable": true, "citations": []}`.

Output contract: JSON conforming to `citations-schema.json`.

### Phase 3, Lens (one per lens, dispatched in bounded-parallel)

Filled slots: `persona` (the lens file), `phase_name=lens-<name>`, `doc_classification`, `document_path`, `document_content`, `atoms_json`, `citations_json`.

Output contract: JSON conforming to `findings-schema.json` with `lens_name` set to the dispatched lens.

### Phase 4, Sycophancy judge

Filled slots: `persona`, `phase_name=score-sycophancy`, `findings_jsons`.
Output contract: JSON with per-lens sycophancy scores, collapse flags, and re-prompt instructions if applicable. See `sycophancy-rubric.md`.

### Phase 5, Synthesize

Filled slots: `persona`, `phase_name=synthesize`, plus ALL prior artifacts (`atoms_json`, `independent_design_md`, `citations_json`, `findings_jsons`, `sycophancy_json`).
Output contract: Markdown `report.md` matching `report-format.md`.
