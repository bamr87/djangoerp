# ADR 0006 — A production-grade ERP in the bashOS ecosystem, reached only through its public contract

- **Status**: proposed
- **Date**: 2026-12-14
- **Deciders**: proposed by an AI agent (Claude Code) at the maintainer's request, for the maintainer to ratify by merging
- **Related**: [docs/plan/production-grade.md](../plan/production-grade.md), amendment [0003](../amendments/0003-production-grade-direction.md), [ADR 0004](0004-registry-driven-workspace-shell.md) (the shell uses only the public API), [ADR 0005](0005-billing-keeps-the-record.md) (API keys, outbox, webhooks, MCP), bash-365/bashos `docs/ARCHITECTURE.md`

## Context

DjangoERP is moving to the `bash-365` organization, beside bashOS, and the maintainer has asked for it to become a production-grade, open-source enterprise application within the bashOS ecosystem. Two questions are hard to reverse once code depends on the answers:

1. **What "production grade" commits the project to.** The plan lists seven bars (controlled books, secure defaults, operability, an enterprise data model, integrability, measured performance, adoptability) and measures the gap against each. Without a recorded bar, "production grade" drifts into whatever the next pull request happens to harden.
2. **How DjangoERP and bashOS relate.** bashOS is a terminal-first AI runtime whose broker prefers local CLIs, then MCP servers, and whose appliance runs approved workloads as supervised containers. DjangoERP could be embedded in it (a bashOS module sharing its process or database), or stay a separate service that bashOS calls. An embedded ERP would couple a company's books to the release cycle and security posture of an agent runtime. An ERP that one tool reaches by a private path is one that tool can corrupt without the invariants noticing.

The forces are the constitution's invariants: double entry, immutable posted history, postings only through services, and roles from `accounts/permissions.py`. Add to them ADR 0004's rule that the shell uses only the public API, and the billing plan's principle of one contract for every tool.

## Decision

1. **The bar.** DjangoERP's releases are held to the seven bars in [docs/plan/production-grade.md](../plan/production-grade.md), carried in the PRD as NFR4 to NFR10. A phase of the plan is done only when its "done when" column holds on `main`.
2. **A separate service.** DjangoERP stays its own deployable: its own process, its own PostgreSQL database, and configuration only from the environment. bashOS, the workspace shell, BASH's other products and outside tools are all clients.
3. **One public contract, and nothing else.** Clients reach DjangoERP only through:
   - the versioned REST API (OpenAPI 3);
   - the event outbox and signed webhooks;
   - an `erp` CLI over the API;
   - an MCP server over the same services;
   - Markdown slash-command specs in `.claude/commands/`.

   No client reads or writes the database directly or imports DjangoERP's Python packages to change data. The CLI, MCP server and specs are thin layers over the API and the services, so every rule the API enforces holds for them too.
4. **Agents get drafts by default.** A key issued to an agent runtime, bashOS included, can read and create drafts. Posting, approving or paying needs a human, or a key explicitly scoped for that action, and every action is audit-logged with the key that made it.
5. **What bashOS runs is the published image.** This repo commits to a `prod` image with a health check, structured logs and environment-only configuration. How a bashOS host supervises it is decided in bashOS.

## Consequences

**Positive**

- A company's books are insulated from the release cycle of the agent runtime, and the reverse holds too. Either can be upgraded, replaced or run without the other.
- Every capability built for bashOS (CLI, MCP, specs) is available to any other tool, which serves the constitution's open-commons mission.
- The invariants have one enforcement point, the services behind the API, however many clients there are.
- The plan's phases have a shared definition of done.

**Negative**

- More surface to keep stable: a versioned API, an event catalog, a CLI and an MCP server each need compatibility rules and tests.
- An agent that wants to post must go through a human or a scoped key, which is slower than direct access. That is the point, but it is a cost.
- bashOS cannot rely on DjangoERP's internals for speed. A heavy query needs an API endpoint or a report, not a database read.

## Alternatives considered

- **Embed DjangoERP in bashOS (shared process or database).** Rejected: it couples the books to the agent runtime's releases and widens what an agent can touch, the opposite of bashOS's own rule that the AI loops' reach must not grow unseen.
- **MCP only, no CLI.** Rejected: bashOS's broker prefers a local CLI, which costs far fewer tokens than an MCP round-trip, and a CLI is also what an operator scripts.
- **Postpone the boundary until P3.** Rejected: P0's API versioning and P1's approvals both depend on knowing that agents are clients with scoped keys.

## Supersedes / Superseded by

None.
