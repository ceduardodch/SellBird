# Agents working in this fork

This repository is the BTOB fork of Sellbird (`ceduardodch/sellbird`). It is the single place lead generation is built. Read these files before changing anything, in this order:

1. `docs/btob/README.md` — what this fork is
2. `docs/btob/ESTADO.md` — where the work stands
3. `docs/btob/ROADMAP.md` — the phases
4. `docs/btob/DECISIONES.md` — decisions already made
5. `docs/btob/CONFIGURACION.md` — env vars and config keys, with no secret values

Also read `docs/deploy-coolify.md` before touching deployment.
For upstream updates and where to put new provider code, follow `docs/btob/UPSTREAM.md`.

## Rules

- Open pull requests against this fork's `main`. Do not open them against `ethanplusai/sellbird`.
- One branch and one pull request per phase.
- Every channel (email, LinkedIn, Meta, Google Ads, inbound forms) is a module in this repo.
- Keep upstream updates in their own branch and pull request. Reuse existing Sellbird flows when adding channels. Keep provider-specific calls in `sellbird/integrations/` and approval decisions in the existing flow.
- Manual approval before sending stays on. Do not turn on autopilot.
- Do not commit BTOB legal data, real prospect data, or secrets. Those belong in `sellbird.local.yaml` and in environment variables.
- The Coolify deploy is described in `docs/deploy-coolify.md`. Do not try to deploy from here; there is no access to the server.

## When you finish

Update `docs/btob/ESTADO.md` with what changed and what is next. Add a dated entry to `docs/btob/DECISIONES.md` when a decision was made. Then commit those updates with the rest of the work.
