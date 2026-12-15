<!-- kit: community v0.1.1 · the fleet default CONTRIBUTING (UPS-REPO-15), copied to add DjangoERP's own gates (§ 9)
     since bash-365/.github carries no default guide to inherit. Sections 1 to 8 are the fleet's. -->

# Contributing

> How to pick up work, branch, commit, test and open a pull request in DjangoERP, and the ledger rules a change must not break.

Thanks for helping. Sections 1 to 8 are the fleet's default guide; section 9 adds the gates specific to an ERP that keeps a company's books.

## 1. Pick the work

- **Backlog of record: GitHub Issues** with the fleet labels. Work that is ready to pick up is labelled `agent:ready`. To propose something new, open an issue with one of the forms; it enters triage as `agent:queued`.
- Never pick up anything labelled `agent:hold` or `human-review` without asking.

## 2. Branch

Branch off `main`: `feature/…`, `fix/…`, `docs/…`, `refactor/…`, `test/…` or `chore/…`. Never push to `main` directly.

## 3. Read the agent instructions

[`AGENTS.md`](AGENTS.md) is the canonical guide for humans and agents alike: what the repo is, the exact install, run, test, lint and build commands, the layout, and the conventions. (`CLAUDE.md` is a pointer to it.) Read the nearest `README.md` before changing a directory, and update it afterwards (README-First, README-Last). The rules that win over everything else are in [`docs/constitution.md`](docs/constitution.md).

## 4. Commit with Conventional Commits

`type(scope): description`, with types `feat fix docs style refactor test chore perf ci build`. **The PR title is the commit that lands**, and it drives the next version:

| Title | Release effect |
| --- | --- |
| `fix: …` | patch |
| `feat: …` | minor |
| `feat!: …`, or a `BREAKING CHANGE:` footer | major |
| `docs:` `chore:` `refactor:` `test:` `ci:` `perf:` `style:` `build:` | no release on their own |

## 5. Run the gates locally

Run the commands in [`AGENTS.md`](AGENTS.md) § Stack & commands before you push. The CI gate (the hub's reusable `standard-ci.yml`, called from [`.github/workflows/ci.yml`](.github/workflows/ci.yml)) is the source of truth.

## 6. Open the pull request

Fill in the template and tick every box in the **Definition of Done**, including DjangoERP's boxes below the fleet block. A box that does not apply says why. Link the issue (`Closes #N`).

## 7. Record decisions and follow-ups

- Anything hard to reverse (stack, data model, security model, what automation may do) gets an ADR: `docs/adr/NNNN-slug.md`, from [`docs/adr/0000-template.md`](docs/adr/0000-template.md).
- Work you discover along the way goes into the backlog as a new issue. It is never left implicit in a PR comment.

## 8. Releases

`CHANGELOG.md` is never written by hand. release-please opens a release PR from the Conventional Commit titles; merging it bumps the version, updates `CHANGELOG.md`, tags `vX.Y.Z` and creates the GitHub Release.

## 9. DjangoERP's own gates

A change is done when all of these hold (they are the done-criteria in [`AGENTS.md`](AGENTS.md)):

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
python -m pytest
python manage.py demo_erp                   # plan → buy → make → ship → bill → collect; fails if the books don't balance
python3 tools/gen_api_routes.py --check     # --write after changing a route or a view docstring
flake8 --max-line-length=120 --exclude=.venv,migrations .
python3 tools/unwrap-prose.py --check       # markdown: one paragraph per line
```

The ledger rules are not style preferences. A pull request that breaks one is rejected however good the rest is:

- Every write into the journal goes through `journal.services` (`post_entry`, `reverse_entry`), which enforces double entry, quantizes to the cent and is idempotent per `source_reference`.
- Posted history is immutable: corrections are reversing entries and opposing stock moves, never edits or deletes.
- Reports count posted entries only. Money is `DecimalField`, never `FloatField`.
- State transitions live in each app's `services.py`, run in one transaction and call `core.audit.log_event`.
- Role checks come from `accounts/permissions.py`, never inline.

The full list, and why each rule exists, is in [`AGENTS.md`](AGENTS.md) § Domain rules.

## Submodule rule

DjangoERP is also vendored into the fleet hub ([bamr87/bamr87](https://github.com/bamr87/bamr87)) as a git submodule. Commit and push **here** first; the hub bumps its pointer afterwards.

## Standards

The fleet standard (UPS) lives in [bamr87/bamr87 `docs/specs/`](https://github.com/bamr87/bamr87/tree/main/docs/specs). A deliberate deviation is recorded in [`AGENTS.md`](AGENTS.md) under `## Standard deviations`, with a one-line reason.

## Security and conduct

Report vulnerabilities privately as [SECURITY.md](SECURITY.md) describes, never in a public issue. Participation is governed by [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
