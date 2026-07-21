# Security Policy

## Reporting a vulnerability

If you discover a security issue in ADMIT Bench, please report it privately to
**team@refiant.ai** rather than opening a public issue. Include steps to
reproduce and, where relevant, the affected version or commit. We aim to
acknowledge reports promptly and will coordinate a fix and disclosure timeline
with you.

## Scope and intended use

ADMIT Bench is an **evaluation** framework. It is not a functional-safety
system and must not be placed in the control path of a real plant. It does not
replace HAZOP, LOPA, SIL verification, alarm rationalization, or accountable
human approval. Do not use it to justify autonomous-control deployment without
site-specific safety review.

## Credentials

The benchmark reads provider API keys from the environment (or a local, ignored
`.env`). Never commit real keys. `.env` is listed in `.gitignore`; the tracked
template is `.env.example`, which contains placeholders only.
