<!-- kit: community v0.1.1 · the fleet default SECURITY policy (UPS-REPO-14), copied to add this repo's scope section and
     the bash-365 organization's contact, since bash-365/.github carries no default policy to inherit. -->

# Security Policy

> How to report a vulnerability in DjangoERP, which versions get fixes, and which parts of an ERP that keeps a company's books are in scope.

## Supported versions

| Version | Supported |
| --- | --- |
| The latest release | ✅ |
| Anything older | ❌ |

Security fixes ship as patch releases through release-please.

## Reporting a vulnerability

**Do not open a public issue.** Report privately through GitHub's [private vulnerability reporting](https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing-information-about-vulnerabilities/privately-reporting-a-security-vulnerability) on this repository (**Security → Report a vulnerability**), or email **info@bash-365.com**.

Please include the version or commit, what an attacker can do, and the steps to reproduce. A request sequence against a fresh `python manage.py demo_erp` database is the most useful attachment.

## Response window

You will get an acknowledgement **within 7 days**. We then agree a fix timeline with you, and credit you in the advisory unless you ask us not to.

## Scope

DjangoERP keeps a company's general ledger, receivables, payables and stock. Treat everything below as in scope.

- **Authentication and roles**: JWT sign-in (`accounts/`), the role checks in `accounts/permissions.py`, and any route a role can reach that its permission classes should refuse. The generated [route reference](docs/reference/api-routes.md) lists every route with the classes it enforces.
- **Ledger integrity**: anything that lets a request post an unbalanced entry, edit or delete posted history (journal entries, invoices, payments, done stock moves), post twice for one business event, or make the trial balance stop footing. The invariants are in [AGENTS.md](AGENTS.md) and [docs/constitution.md](docs/constitution.md) §2.
- **Data exposure**: a role reading documents, statements or audit entries it should not, including through the workspace shell (`/app/`) or global search.
- **The agent sandbox**: any path by which `simulation` agents write to a database not flagged `SIMULATION_SANDBOX`, or by which a model's answer is executed rather than clamped.
- **Deployment defaults**: settings in `djangoerp/settings/prod.py`, the `prod` image in `Dockerfile`, and the Docker Compose stack's port bindings.

Out of scope: the development stack's known admin password and loopback-only ports (documented in [docs/DOCKER.md](docs/DOCKER.md)), and vulnerabilities in pinned third-party packages unless DjangoERP uses them unsafely; report those upstream.
