# Production grade: DjangoERP as the open ERP of the bashOS ecosystem

> The plan to take DjangoERP from a correct, well-tested prototype to a production-grade, self-hostable open-source ERP that a company can run its books on: the bar it must meet, where it stands against that bar today (measured), the phases that close the gap, how it joins the bashOS ecosystem, and the decisions only the maintainer can make.

## Why now

The maintainer has asked for DjangoERP to become a production-grade enterprise application, open source, and part of the bashOS ecosystem in the `bash-365` organization. The billing plan ([billing-platform.md](billing-platform.md)) already names the first business to run on it: BASH Consulting. A company's books are the system of record it is least willing to lose, so "production grade" here means more than a hardened deployment. The ledger has to be controllable (closed periods, approvals, segregation of duties), operable (logs, metrics, backups that have been restored), and integrable (API keys, events, MCP) without breaking the invariants that make it trustworthy today.

## What "production grade" means here

A release is production grade when all seven hold. Each phase below closes part of the gap, and the PRD carries them as NFR4 to NFR10 (proposed in the same pull request as this plan).

| # | Bar | Means, concretely |
| --- | --- | --- |
| 1 | **Correct and controlled books** | The posting invariants hold under concurrency on PostgreSQL, not only SQLite. Closed periods refuse postings. Money going out needs a second person. Every change to master data and every document transition is in an audit trail that cannot be edited through the app. |
| 2 | **Secure by default** | Production refuses insecure configuration. Sign-in is rate-limited and revocable. Machine clients use scoped keys, not a person's password. Dependencies are scanned. Vulnerabilities have a private channel and a response window. |
| 3 | **Operable** | Logs are structured and correlated by request id. Health, readiness and metrics are exposed. The image runs unprivileged and is published per release. A runbook covers deploy, upgrade, rollback, backup and restore, and the restore has actually been run. |
| 4 | **Enterprise data model** | Several legal entities in one installation, documents in their own currency with revaluation, tax on documents, and unit conversions, each with posting rules in [ARCHITECTURE.md](../ARCHITECTURE.md). |
| 5 | **Integrable** | A stable, versioned OpenAPI 3 contract. Idempotent writes. A transactional outbox with signed webhooks. An MCP server and a small CLI, so bashOS and any other agent runtime use the same contract as the web shell. |
| 6 | **Fast enough, measured** | Stated targets for API latency and report generation at a stated data volume, with a load test that checks them before a release. |
| 7 | **Open and adoptable** | A documented install path for someone outside BASH, translations, accessible screens, a published image and release notes, and community files that say how to contribute and report problems. |

## Where it stands (measured 2026-12-14 on `main` at `4a889bc`)

The base is strong. Sixteen Django apps, about 15,900 lines of Python outside migrations and 239 tests cover a double-entry core with enforced invariants, idempotent posting services, immutable posted history, moving-average costing under row locks, MRP, an agent simulation sandbox that checks the books every tick, and a role-aware workspace shell. `python manage.py check --deploy --fail-level WARNING` is already clean under production settings, and `demo_erp` runs the whole loop and ends balanced.

The gaps, by bar:

| Bar | What is missing today | Evidence |
| --- | --- | --- |
| 1 Controls | No fiscal periods or lock dates: a closed month still accepts postings | issue #45, DJERP-008 `planned` |
| 1 Controls | No approval step or segregation of duties: one accountant can create, post and pay | no approval model; roles are `admin`, `accountant`, `viewer`, `auditor` only |
| 1 Controls | Master-data changes (accounts, partners, products, GL mappings) are not audited | AGENTS.md "Audit logging is wired through services" |
| 1 Controls | The test suite never runs on PostgreSQL, the production database | the hub's `standard-ci.yml` defines no database service, and settings default to SQLite |
| 2 Security | No rate limits; DRF keyed anonymous limits on a client-written `X-Forwarded-For` | fixed by #68 |
| 2 Security | Refresh tokens cannot be revoked: `BLACKLIST_AFTER_ROTATION` is set but the blacklist app is not installed and rotation is off | `djangoerp/settings/base.py` `SIMPLE_JWT` |
| 2 Security | No machine credentials, no SSO (OIDC/SAML), no MFA | JWT username/password only |
| 2 Security | No dependency or static security scanning in CI; private vulnerability reporting is off | `gh api …/private-vulnerability-reporting` → `enabled: false` |
| 3 Operations | A production 500 left no log line: with `DEBUG` off and no `ADMINS`, Django's default logging printed nothing | fixed by #68 |
| 3 Operations | The `prod` image runs as root with no `HEALTHCHECK`; gunicorn workers are hard-coded to 3; no access log | `Dockerfile` |
| 3 Operations | No metrics endpoint, no tracing, no SLOs, no backup or restore procedure, no image published on release | release-please tags only (`release-type: python`) |
| 3 Operations | `psycopg2-binary` in production, which its maintainers advise against | `requirements.txt` |
| 4 Data model | One legal entity per installation: no document carries a company | `Company` has no foreign keys pointing at it |
| 4 Data model | One currency: documents have no currency or rate; `Company.currency_code` is a label | `company/models.py` |
| 4 Data model | No tax, credit notes, payment terms, vendor bills or bank reconciliation | [billing-platform.md](billing-platform.md) "Where it starts" |
| 4 Data model | No unit-of-measure conversion, lots or serials | [ARCHITECTURE.md](../ARCHITECTURE.md) deliberate exclusions |
| 5 Integration | Unversioned `/api/<area>/` routes; OpenAPI 2.0 through `drf-yasg` | `djangoerp/urls.py` |
| 5 Integration | No idempotency keys, outbox, webhooks, MCP server or CLI | [ADR 0005](../adr/0005-billing-keeps-the-record.md) proposes them |
| 6 Performance | No latency or volume target, no load test | not measured |
| 7 Adoption | No translations: `USE_I18N` is on but no string is marked for translation | 0 uses of `gettext`; no `locale/` |
| 7 Adoption | No deployment guide for someone outside the fleet | README covers dev and Docker dev only |

## The bashOS ecosystem

bashOS ([bash-365/bashos](https://github.com/bash-365/bashos)) is a terminal-first AI runtime. Markdown slash-command specs run on one kernel behind its CLI, desktop and GUI. On a machine of its own it is an appliance whose agent kernel is a supervised system service, and its tool broker prefers small local CLIs first and MCP servers second. DjangoERP joins that ecosystem as a peer, not a module:

- **Separate deployables, one contract.** DjangoERP stays its own service with its own database. bashOS, the workspace shell, BASH's other products and any outside tool reach it only through the public contract: the REST API, the event outbox and webhooks, and an MCP server and CLI built over the same services. No shared database, no private import path ([ADR 0004](../adr/0004-registry-driven-workspace-shell.md) already holds the shell to this).
- **CLI first, then MCP.** An `erp` command (a thin client over the API, using an API key) gives bashOS's broker the cheap path it prefers, for example "what's overdue", "post this accrual as a draft" or "trial balance at month end". The MCP server exposes the same operations for agents that speak MCP. Both are read-mostly by default, and any write is a draft a human posts, matching bashOS's "plan, diff, approve" principle and this repo's simulation guardrails.
- **Slash-command specs.** A small set of `.claude/commands/` specs for ERP questions run unchanged in Claude Code, the bashOS kernel and the OpenCode TUI, bashOS's "one spec, three runtimes".
- **A service a bashOS machine can run.** The published `prod` image, with a documented PostgreSQL and Redis pairing, is what a bashOS host (or any container host) runs. How bashOS supervises it is bashOS's decision. This repo only commits to an image with a health check, environment-only configuration and structured logs.
- **Shared governance.** Same organization, same fleet standard, same constitution template, so both repos read the same way to a contributor.

Decision D2 below asks the maintainer to confirm this boundary, and [ADR 0006](../adr/0006-production-grade-erp-in-the-bashos-ecosystem.md) records it.

## Phases

Each phase is an epic of issues. A phase is done when its "done when" holds on `main`, demonstrated in the pull request that closes it. The billing plan's phases slot into P1 to P3 and are not repeated here.

| Phase | Delivers | Done when |
| --- | --- | --- |
| **P0 Foundation** | The production baseline (#68: rate limits, JSON logs with request ids, proxy trust, connection reuse). The image runs unprivileged with a `HEALTHCHECK` and `WEB_CONCURRENCY`, gunicorn access logs, and Celery workers on the same JSON logging. `psycopg` 3 replaces `psycopg2-binary`. A PostgreSQL job runs the whole suite and `demo_erp`. Dependency and static security scanning. Revocable sessions (blacklist app, refresh rotation, sign-out). OpenAPI 3 (`drf-spectacular`) beside the current docs, and `/api/v1/` with the unversioned paths kept as aliases for one minor release. Private vulnerability reporting on. | CI is green on SQLite and PostgreSQL; the image passes a container scan with no high or critical findings; a signed-out refresh token is refused |
| **P1 Controls** | Fiscal years, periods and lock dates, with the period-close entry (#45, DJERP-008; billing plan phase 0). Approval rules (maker and checker) for posting manual entries, refunds, write-offs and payments above a threshold. A permission matrix that separates create, approve and post, published in the route reference. An audit trail for master-data changes, exportable and read-only through the app. | A posting into a locked period is refused at the service layer; an approver cannot approve their own document; every master-data write has an audit row |
| **P2 Enterprise data model** | Several legal entities in one installation (decision D1), with intercompany postings that balance per entity. Document currency, exchange rates and period-end revaluation. Tax codes on invoice and bill lines. Unit-of-measure conversions. Each comes with an ADR and an updated posting matrix. | `demo_erp` runs two companies in two currencies and every entity's trial balance foots; the end-to-end test pins the numbers |
| **P3 Integration** | API keys for service accounts with scopes, `Idempotency-Key` on unsafe requests, the transactional outbox with signed and retried webhooks (CloudEvents), the MCP server, the `erp` CLI and the bashOS slash-command specs (billing plan "Connecting any tool"). | bashOS answers "what's overdue" through the CLI with an API key; a retried webhook-triggered posting posts once; the event catalog is generated and current |
| **P4 Operations** | A deployment guide (single host with Compose, and a container platform), a metrics endpoint and OpenTelemetry tracing, SLOs with alerts, backup with point-in-time recovery and a restore drill, zero-downtime migration rules, and an upgrade and support policy. | A restore from backup into a fresh environment is run and timed; the dashboards show the SLOs; the upgrade guide has been followed for one real release |
| **P5 Product and adoption** | The workspace shell covers every daily task without the admin. Translations (strings marked, at least one second language), an accessibility pass, a documentation site, a demo instance, the image published to GHCR on every release, and governance files for outside maintainers. | Someone outside BASH installs it from the guide and closes a month on it; the a11y audit has no AA failures on the daily screens |

P0 and P1 come first because they protect the books that already exist. P2 changes the data model under every document, so it starts only after D1 is decided and P1's controls are in place. P3 can overlap P2 once API keys exist.

## How the work runs

- **One issue per deliverable**, labelled with its phase, `size:` and `agent:ready` once its acceptance criteria are written. A planned feature gets a `features.yml` id when its issue is filed, as DJERP-008 has.
- **The invariants do not bend for any phase.** Every new write into the ledger goes through `journal.services`, every transition through a `services.py` with `log_event`, and every report counts posted entries only (constitution §2).
- **Each phase extends `demo_erp` and the end-to-end test**, so the executable documentation keeps describing the real system.
- **The simulation sandbox is the load and regression harness.** A month of simulated trade at a stated volume is the performance test of bar 6, and its per-tick guardrails catch a posting rule that drifts.

## Risks

| Risk | Control |
| --- | --- |
| Multi-company touches every document model and every report | Decide D1 first; add the company key with a data migration that assigns every existing row to the one company; pin per-entity trial balances in tests before any intercompany logic |
| Versioning the API breaks the workspace shell or outside clients | Keep unversioned aliases for one minor release; the shell moves to `/api/v1/` in the same PR |
| Approvals slow a small team down | Thresholds are per company and can be zero; the rule is "a second person above the threshold", not "always" |
| Scope grows faster than the controls | P1 is a gate for P2; the done-when column is the definition of done for each epic |
| An agent integration writes to real books | Agents get drafts only by default; posting needs a human or an explicit scoped key, and every agent action is audit-logged with its key |

## Decisions for the maintainer

These are not the plan's to make. Until each is decided, the phases that depend on it stay planned.

- **D1 Multi-company model.** Options: a company key on every document in one database (the common design in Odoo and ERPNext), or one database per company. One database with a company key is recommended: consolidation and intercompany are queries, not integrations.
- **D2 The bashOS boundary.** Confirm the section above: DjangoERP is a separate service reached through its public contract, with CLI, MCP and slash-command specs as the bashOS-facing surface.
- **D3 Targets.** The expected scale of the first production tenants (users, documents a month, years of history) and the SLOs (availability, API p95, month-end report time).
- **D4 Hosting for BASH's own instance.** Google Cloud (hub ADR 0020), the `x870e` node, or a bashOS host. This plan only requires a container host with managed PostgreSQL backups.
- **D5 License and contributions.** MIT today. Keep it, and decide whether outside contributions need a DCO sign-off.
- **D6 The direction statement.** Amendment [0003](../amendments/0003-production-grade-direction.md) proposes constitution §1 wording for "production grade, open source, part of the bashOS ecosystem". Ratify it by merging, or edit it first.
