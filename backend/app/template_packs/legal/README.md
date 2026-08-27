# Legal Template Pack

A clean baseline contract set for solo counsel, a small firm, or a startup
legal-ops lead that needs a starting point — not a negotiation-fallback
engine. This pack is "ready-to-use content" in the sense the open task list
means by **BAND S1 · templates**: no negotiation logic attached, every
template has clearly labelled placeholder fields, and no clause cross-reference
leads to a clause that is not in the pack.

## What's inside

| File | Document |
|---|---|
| `nda.md` | Mutual Non-Disclosure Agreement |
| `msa.md` | Master Services Agreement |
| `sow.md` | Statement of Work (intended to sit under the MSA) |
| `employment.md` | Employment Agreement |
| `clause-library/INDEX.md` | The supporting clause library |

## Placeholder convention

Every variable field is wrapped in double curly braces, e.g.:

```
{{Company Name}}
{{Effective Date}}
{{Governing Law Jurisdiction}}
```

Fill-in instructions are kept out of the final text; each placeholder is
self-describing. A reviewer can open any template, confirm every field is
clearly labelled, and confirm there are **no orphaned cross-references** to a
clause that is not in the pack.

## Clause-library discipline

Each template references clauses **that exist** in `clause-library/INDEX.md`.
When a template needs a clause, it names the clause and points to the library
entry. Nothing in any template references `{{Clause X}}` unless `X` is defined
in the library. This keeps the pack internally consistent by construction.

## Usage

1. Copy the relevant template into your working folder.
2. Replace every `{{Placeholder}}` with the real value.
3. Pull in any referenced clauses from `clause-library/INDEX.md` if the
   template points to them.

This is **not** legal advice. Have qualified counsel review before use.
