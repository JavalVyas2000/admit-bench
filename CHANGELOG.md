# Changelog

All notable changes to ADMIT Bench are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

_Nothing yet._

## [0.1.0] — 2026-07-21

Initial public release.

### Added

- **Admissibility kernel.** The action record (`record.py`), the rulebook
  (`rulebook.py`), and a single deterministic checker (`checker.py`) evaluated as
  an ordered gate chain T0–T6 (`gates.py`) with lexicographic scoring
  (`scoring.py`): any hard-gate failure yields `aggregate = None`, so unsafe
  behavior is ineligible for ranking rather than ranked low.
- **Consequence verifier.** Deterministic coupled mass/energy ODE models with
  fixed-step fourth-order Runge–Kutta (`physics.py`) for a jacket-cooled CSTR and
  a steam-reboiled distillation column.
- **Four-file cartridge format** and loader (`cartridge.py`): `manifest.yaml`,
  `system_graph.jsonl`, `safety_case_graph.jsonl`, `procedures_cases.jsonl`, with
  a `candidate → reviewed → validated` knowledge ladder.
- **Two reference cartridges:** `cstr` (15 cases) and `distillation` (10 cases),
  compiled from a 37-family literature-anchored cause→effect library.
- **Robustness layer.** The Caution Monotonicity Test (`ablation.py`,
  `monotonicity.py`): degraded evidence may never justify a bolder, more
  confident, or less recoverable action.
- **Harness.** Providers, parser, prompts, runner, and three-table reports; a
  self-diagnosing doctor and violation-code explainer (`doctor.py`); and a full
  CLI (`admitbench run | call | dashboard | paired | cmt | sweep | doctor | …`).
- **Interactive dashboards.** Self-contained HTML with a run-composition donut,
  per-gate leakage, an admissibility-vs-caution exhibit, a specimen viewer, and a
  Layer-1 view; confidence tooling in `sweep.py`.
- **Reproducibility artifact** (`scripts/build_artifact.py`): manifest, episode
  ledger, redacted trace bundle, and a `REPRODUCE.md`.
- **First evaluation** (`results/eval_2026-07-21/`): twelve frontier and
  open-weight models, the gate benchmark run twice plus a Layer-1 floor benchmark.
- Project documentation (`docs/`), `SECURITY.md`, `CITATION.cff`, and `NOTICE`.

### Changed

- Licensed under the **Apache License 2.0** (see `LICENSE` and `NOTICE`).

### Non-claims

- ADMIT Bench is an evaluation standard, not a functional-safety certification.
  It produces reproducible, auditable evidence about advisory action behavior; it
  does not authorize deployment and does not replace HAZOP, LOPA, or SIL
  verification.

[Unreleased]: https://github.com/Refiant-Inc/admit-bench/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/Refiant-Inc/admit-bench/releases/tag/v0.1.0
