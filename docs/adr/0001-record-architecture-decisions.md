# 0001: Record decisions as ADRs

- Status: accepted
- Date: 2026-12-20

## Context

The repo must still make sense a year from now: to the owner, to readers of a job application and to agents. Configuration values alone do not say why they are what they are.

## Decision

Every decision with alternatives gets an ADR in MADR format under `docs/adr/`. Non-obvious configuration values carry a comment pointing to the ADR.

## Consequences

Every new decision costs a few minutes of writing. The derivation lives in `docs/requirements.md` and `docs/architecture.md`; the ADRs summarize the result.
