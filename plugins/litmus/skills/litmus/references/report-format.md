# Litmus report format (Phase 5 synthesizer output contract)

The synthesizer produces `report.md` matching the structure below. The bundled `scripts/render_report.py` reads `report.md` plus the JSON artifacts and emits `report.html`. The HTML is purely a presentation layer, every claim in it comes from `report.md` or the JSON artifacts.

**No verdict line.** Words like "looks good", "approved", "this design is sound", "ready to implement" do not appear anywhere in `report.md`. The audit trail enforces this.

---

## Required sections (in order)

### Header

```
# Litmus Report: <doc title or filename>

**Source:** `<absolute path>`
**Classification:** <doc_classification from Phase 0>
**Generated:** <ISO 8601 timestamp>
**Litmus version:** <plugin.json version>
```

### TL;DR

A scannable summary, ≤6 bullets:

```
## TL;DR

- **Atomic claims extracted:** N total (P problems, S solutions, A assumptions, Pr predictions, Nu numeric)
- **Grounding results:** GROUNDED G · CONTRADICTED C · UNGROUNDED U · UNFALSIFIABLE Uf
- **Independent re-derivation:** <SIMILAR | DIVERGED on K dimensions>
- **Lenses activated:** <list>
- **Findings at anchor 75+:** N total across L lenses
- **Sycophancy:** <PASS | RE-PROMPTED <list of lenses>>
```

No "overall assessment" line.

### 1. Citation Table

A markdown table of every Phase 2 citation entry:

| Atom ID | Claim | Status | Confidence | Source / rationale |
|---|---|---|---|---|
| A012 | "We expect 10,000 QPS at launch" | UNGROUNDED | 75 | No traffic model in doc; no public projection found |
| A027 | "pgvector handles 1M vectors at <100ms p99" | CONTRADICTED | 100 | benchmark.example.com shows p99 = 310ms at 1M [link] |

Rows for CONTRADICTED entries include the verbatim quote from the source page. UNGROUNDED rows include the searched queries (recorded for auditability).

### 2. Independent Re-derivation Diff

A side-by-side or annotated diff between the proposed design and what `litmus-independent-designer` produced from the problem atoms alone. The synthesizer's job here is to surface *divergences*, not narrate similarities.

```
## 2. Independent Re-derivation Diff

The independent designer (Phase 1) saw only the problem atoms, never the
source document, and produced this design: [link to independent-design.md].

Material divergences from the proposed design:

1. **Data store choice.** Proposed: pgvector. Independent: Postgres with
   B-tree on vector embedding hash + numpy similarity at query time, until
   measured load forces a specialized store. Reason: the independent design
   did not assume vector workload would be load-bearing.
2. ...
```

If the two designs are SIMILAR (the proposed design is one a fresh designer would also reach), state that plainly, but list the *common assumptions* both designs share, because those are the assumptions Litmus did not interrogate.

### 3. Falsification Conditions

Ranked. Drawn from `findings` at anchor 75 or 100, finding_type=`error` or `omission`, that name forward-looking failure conditions:

```
## 3. Falsification Conditions (ranked by severity)

1. **If sustained traffic exceeds 5,000 QPS** → the proposed synchronous
   fan-out architecture cannot meet the stated p99 SLO. [Escalation lens,
   finding F-012; supported by atom A027 CONTRADICTED]
2. ...
```

### 4. Lens Findings

One subsection per activated lens, in the order: Integrity, Accountability, Spectrum, Cascade, Escalation (whichever were activated by classification).

For each lens:

```
### 4.X Integrity lens

**Coverage:** <coverage_note from findings doc>

#### Findings at anchor 100

- **F-001, [title]** (severity P0)
  > [why_it_matters lead with consequence]
  Evidence: <quoted from doc or atom IDs>
  Linked atoms: A012, A027

#### Findings at anchor 75

- ...

#### FYI (anchor 50)

- ...
```

If a lens was re-prompted, add a one-line note: *"This lens was re-prompted after Phase 4 detected sycophancy collapse (initial score X, re-prompt score Y)."*

### 5. Alternatives

Pulled from the Independent Designer's "Design (three alternatives ranked, including a do-nothing baseline)" section, augmented by any Cascade/Escalation lens findings that propose alternatives:

```
## 5. Alternatives Litmus surfaced (including do-nothing)

1. **Do nothing**: <fresh designer's framing of what the do-nothing
   trajectory looks like>
2. **<Alt B>**: ...
3. **<Alt C>**: ...

Each alternative includes: when it's the right choice, when it's wrong.
```

### 6. Open Questions for Humans

Explicit list of things Litmus cannot decide:

```
## 6. Open questions for humans

1. Whether the stated traffic projection (atom A012, currently UNGROUNDED) is
   based on internal data Litmus cannot access. If yes, attach the source.
2. Whether the team has the operational maturity for the proposed on-call
   model (Accountability lens flagged this as undecidable from the doc alone).
3. ...
```

### 7. Audit Trail

Always last:

```
## 7. Audit trail

- Atoms artifact: `atoms.json`
- Citations artifact: `citations.json`
- Independent design: `independent-design.md`
- Lens outputs: `lenses/<name>.json`
- Sycophancy scores: `sycophancy.json`

Lenses activated this run: <list with one-line classification-based justification>.
Lenses re-prompted: <list or "none">.
Pipeline runtime: <wall clock if available>.
```

---

## Synthesizer rules

1. **No verdict.** Words explicitly banned from `report.md`: "approved", "looks good", "looks correct", "this design is sound", "ready to ship", "recommend approval", "no major issues". Re-read your output and remove if present.
2. **Every claim in the report cites either an artifact file or a doc quote.** The synthesizer is a summarizer of the JSON artifacts, not an independent reviewer. It does not introduce findings of its own.
3. **De-duplicate cross-lens findings.** If two lenses produced findings rooted in the same atom_id and saying the same thing in different words, keep both but note the cross-lens agreement in §4, same flaw cited by orthogonal lenses is a signal worth surfacing, but it should not appear as two unrelated bullets.
4. **Section 2 (Diff) is the most important section for the user's failure mode.** Spend more words there than on TL;DR. The diff is what would have caught the AI-architecture-doc disaster.
