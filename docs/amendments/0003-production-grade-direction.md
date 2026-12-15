<!-- kit: governance v0.1.0 -->
# 0003 — Production grade, open source, part of the bashOS ecosystem

- **Status:** proposed
- **Date:** 2026-12-14
- **Proposed by:** Claude Code (agent), at the maintainer's request
- **Ratified by:**
- **Affects:** constitution §1; PRD §1.1, §2, §3 and NFR4 to NFR10; feature DJERP-009
- **Supersedes:** none (extends [0002](0002-mission-statement.md))
- **Related:** [docs/plan/production-grade.md](../plan/production-grade.md); [ADR 0006](../adr/0006-production-grade-erp-in-the-bashos-ecosystem.md)

## Context

On 2026-12-14 the maintainer asked for the repository to move to the `bash-365` organization and for DjangoERP to become a production-grade enterprise application, open source, as part of the bashOS ecosystem. §1, as amendment 0002 proposed it, sets the direction as an open commons for ERP knowledge and code. It does not say that the system must be good enough for a company to run its books on, or that it belongs to a wider ecosystem with one public contract. Both now shape which work comes first (controls and operations before new modules) and how other tools may connect (only through the public contract). Without them in §1, an agent judging fit against the missions has no reason to prefer a period lock over a new report.

The fleet template fixes the opening clause ("the ultimate open home for all things …") and mission 1, so both are kept word for word. The new direction is added after the opening clause, and missions 2 and 3 are extended rather than replaced.

## Amendment

Replace the direction statement and missions 2 and 3 in constitution §1 with the following; mission 1 and the closing paragraph are unchanged:

Django ERP's direction is to become the ultimate open home for all things enterprise resource planning — a production-grade, open-source ERP that a company can run its books on, part of the bashOS ecosystem, with its data, tools, resources and transparency gathered in one place that anyone can inspect, run and reuse.

2. **Grow a modular, API-first ERP outward from a double-entry accounting core into a system a company can close its books on: order-to-cash, procure-to-pay and make-to-stock, with controls, an auditable ledger and operations that can be observed and recovered.** Chart of accounts, journal entries, invoices and payments, inventory, purchasing, sales, manufacturing and MRP planning should compose as open Django apps rather than a monolith no one can read, and every one of them should be safe to run in production: closed periods stay closed, money going out has a second pair of eyes, and a failure leaves a trail.
3. **Keep that system open, comparable and connected: Django and Django REST Framework, modular apps, designs that can be studied against established open ERPs, and one public contract (API, events, CLI and MCP) through which bashOS and any other tool work with it.** The financial core and the supply-chain and planning modules should remain something a practitioner can inspect, extend and teach from, and no tool, in the bashOS ecosystem or outside it, gets a private path to the books.

Add to the `_Source:` line: amended by [0003](amendments/0003-production-grade-direction.md) (proposed).

## Consequences

Agents and reviewers judge fit against production readiness and the public-contract rule as well as scope. The plan in [docs/plan/production-grade.md](../plan/production-grade.md) is the roadmap that serves these missions, and [ADR 0006](../adr/0006-production-grade-erp-in-the-bashos-ecosystem.md) records the bashOS boundary. The same text replaces PRD §1.1. The README and AGENTS.md taglines follow it and still link to constitution §1, as requirement MR1 asks. The PRD gains NFR4 to NFR10, one per production bar, with numeric targets left TBD until the maintainer sets them (decision D3 in the plan). Merging this PR ratifies amendment 0003. Until then the record stays `Status: proposed`.
