# Billing platform: invoicing, payments, subscriptions and the books

> The plan to grow DjangoERP's order-to-cash into a complete billing platform: quotes, subscriptions, invoices with tax and credit notes, payments through pluggable processors, collections, revenue recognition, bank reconciliation and vendor bills. Every money movement posts through the double-entry core, and any tool connects through API keys, signed webhooks and MCP. BASH Consulting runs its own business on it first.

## Why here, and who it's for

DjangoERP already keeps a double-entry ledger and posts customer invoices and payments through it (`invoices.services.post_invoice`, `post_payment`). What it lacks is everything between "a customer agreed to pay us monthly" and "the money is in the bank and the month is closed":
- recurring billing;
- tax;
- credit notes;
- a way to take a card or a bank debit;
- chasing a failed payment;
- deferring an annual prepayment;
- matching a payout to a bank deposit;
- a way for another system to hear that an invoice was paid.

Building that here, rather than renting it from a billing service, serves the constitution's second mission: order-to-cash composed as open Django apps over an auditable ledger. The first user is BASH Consulting, a small consultancy that sells software-backed services (a Google review service, website care, content packages) by the month and by the piece. It needs to invoice clients, take card and bank payments, chase what's late, recognize annual prepayments month by month, and hand its products the one fact they need: is this client paid up?

The same platform has to plug into any tool: BASH's content platform (zer0-CMS), its website, a payment processor, a bank file, an AI agent, a spreadsheet. So the integration surface is a first-class part of the plan, not an afterthought.

## Where it starts

| Already here | Missing |
|---|---|
| Double-entry journal with idempotent system postings (`journal.services.post_entry`, `source_reference`) and reversals | Fiscal periods and lock dates (DJERP-008, issue #45): a posted month can still receive entries |
| `Invoice` and `InvoiceLineItem`, posted Dr receivable, Cr revenue per product category | Tax lines; credit notes (the serializer already tells users to "issue a credit note", but no model exists); payment terms; invoice delivery |
| `Payment`, posted Dr deposit account, Cr receivable; methods: transfer, card, cash, check | A payment processor; refunds; disputes; processor fees; payouts; customers' saved payment methods |
| `BusinessPartner` with receivable and payable control accounts and a tax id | Billing contacts, a customer portal, a partner's billing preferences |
| `SalesOrder` → `create_invoice_from_order` | Quotes; subscriptions; usage; billing runs; proration; discounts |
| Reports: balance sheet, income statement, cash flow, general ledger, trial balance | AR aging, customer statements, deferred revenue, recurring revenue, collections |
| Roles (admin, accountant, viewer, auditor), JWT sign-in, `AuditLog` through `core.audit.log_event` | Machine credentials (API keys), idempotency keys, outbound events and webhooks, MCP |
| Supplier payables accrue on goods receipt | Vendor bills, bill payments, 1099 tracking ("vendor-bill matching is roadmap", [ARCHITECTURE.md](../ARCHITECTURE.md)) |
| One `Company` row, with room for a per-document key later | Several companies' books in one installation |

## Principles

1. **DjangoERP keeps the record; processors move money.** Customers, contracts, subscriptions, invoices, receivables and the ledger live here. Stripe, or another processor, only charges, refunds and pays out, and reports back through signed webhooks. A processor can be swapped without touching an invoice ([ADR 0005](../adr/0005-billing-keeps-the-record.md)).
2. **Every money movement is a service call that posts.** Each one is a `services.py` transition, transactional, audit-logged, posting through `post_entry` with a `source_reference` that makes a retried webhook post once. Nothing writes ledger models directly; the constitution's invariants hold unchanged.
3. **Posted history is immutable here too.** A posted invoice is corrected by a credit note; a payment by a refund; a write-off is its own entry. None of them edits the original.
4. **No card or bank numbers, ever.** Customers enter them on the processor's hosted pages. DjangoERP keeps only the processor's tokens and the last four digits, which keeps BASH out of most of the card industry's security rules.
5. **Maker and checker for money going out.** A refund, a write-off or a credit note above a threshold needs a second person's approval, the internal control BASH sells to its own clients.
6. **One contract for every tool.** Everything the workspace shell does goes through the public API ([ADR 0004](../adr/0004-registry-driven-workspace-shell.md)). The same is true here: every capability is an API endpoint, an event and an MCP tool, with no private path.
7. **The code is the commons; the books are private.** The apps, the posting rules and a consulting chart of accounts ship in this repository. BASH's customers, prices and books live only in BASH's own deployment.

## The modules

New apps sit beside the existing ones and depend inward, on `journal`, `coa`, `partners`, `products` and `invoices`, never the other way round. Three inner dependencies are allowed and stay narrow: `journal.post_entry` asks `periods` whether a date is locked (phase 0 adds a small lock-date check the journal calls, so `periods` holds the data and `journal` holds the hook); invoice tax lines and posting read `tax` codes through a resolver the invoice service is given; and `invoices` writes its outbox events in its own transaction into a table `integrations` delivers, so `integrations` reads the outbox and `invoices` never imports it.

| App | Owns | Posts |
|---|---|---|
| `periods` (DJERP-008) | Fiscal years and periods, lock dates, the period-close entry | Closing entries; refuses postings into a locked period |
| `invoices` (extended) | Tax lines, payment terms, credit notes, write-offs, invoice delivery (PDF and email) and a tokenized hosted page, customer statements | Invoice with tax; credit note; write-off |
| `tax` | Tax codes and rates by jurisdiction, exemptions per partner, a provider interface (manual rates first; Stripe Tax optional) | Through invoices: Cr sales tax payable |
| `payments` | Processor accounts, customers' saved payment methods (as tokens), payment attempts, refunds, disputes, fees, payouts, inbound webhooks; a `Provider` interface with Stripe first and "manual" (check, transfer) always | Payment into a processor clearing account; fees; payouts to the bank; refunds; disputes |
| `billing` | Price book (recurring and one-time prices over `products`), quotes and their acceptance, subscriptions and their items, coupons, trials, usage meters and records, billing runs on Celery beat, proration | Nothing itself: it creates invoices, which post |
| `revrec` | Revenue schedules for prepaid or multi-month lines, recognized monthly by a beat task | Dr deferred revenue, Cr revenue |
| `collections` | Dunning policies (retries, reminders, pause, cancel), the collections queue, notes and promises to pay | Write-offs through `invoices` |
| `banking` | Bank accounts, statement import (CSV, OFX, camt.053), matching to payments, payouts and bills, reconciliation sessions | Bank fees and interest found on the statement |
| `payables` | Vendor bills (matched to receipts where there is one), bill payments, contractor 1099 totals | Dr expense or inventory, Cr payable; Dr payable, Cr bank |
| `integrations` | API keys for service accounts, idempotency keys, the event outbox, webhook endpoints and signed deliveries, the event catalog, the MCP server | Nothing |

### The flow

```mermaid
flowchart LR
  Q[Quote] -->|accepted| S[Subscription]
  S -->|billing run| I[Invoice]
  U[Usage records] --> I
  I -->|posts| L[(Ledger)]
  I -->|hosted page or saved method| P[Payment via processor]
  P -->|posts to clearing| L
  P -->|payout| B[Bank deposit]
  B -->|statement match| R[Reconciled]
  I -->|unpaid| C[Collections]
  C -->|recovered| P
  C -->|written off| L
  I -->|prepaid lines| D[Revenue schedule]
  D -->|monthly| L
```

### What posts

These rows extend [ARCHITECTURE.md § GL posting matrix](../ARCHITECTURE.md#gl-posting-matrix). Account resolution stays explicit: every account comes from configuration on the processor account, the tax code, the price, the partner or the bank account, and a missing one is a configuration error.

| Business event | Debit | Credit | Source |
|---|---|---|---|
| Invoice with tax | Partner receivable (total) | Revenue (net, per line); Sales tax payable (tax, per code) | `invoices.services.post_invoice` |
| Invoice line billed ahead (annual prepayment) | Partner receivable | Deferred revenue | `invoices.services.post_invoice`, schedule created by `revrec` |
| Monthly recognition | Deferred revenue | Revenue | `revrec.services.recognize_due`, `source_reference` per schedule line |
| Credit note | Revenue (net); Sales tax payable. For a line billed to Deferred revenue, the unrecognized part debits Deferred revenue instead and its `revrec` schedule is cancelled or shortened | Partner receivable | `invoices.services.post_credit_note` |
| Card or bank debit succeeds | Processor clearing | Partner receivable | `payments.services.record_succeeded`, which also creates the `invoices.Payment` row, because `post_payment` marks an invoice paid only from posted `Payment` rows; `source_reference` is namespaced, for example `stripe:charge:<id>` |
| Processor fee | Payment processing fees (expense) | Processor clearing | `payments.services.record_fee`, from the processor's balance transaction |
| Payout | Bank | Processor clearing | `payments.services.record_payout` |
| Refund | Partner receivable (or a credit note first) | Processor clearing | `payments.services.refund` |
| Dispute opened; lost; won | Disputed funds receivable, and its fee as expense; on loss, bad debt expense; on a win, Processor clearing (and any returned fee) | Processor clearing; on loss, disputed funds receivable; on a win, Disputed funds receivable | `payments.services.record_dispute`, keyed per event, for example `stripe:dispute-opened:<id>`, `stripe:dispute-lost:<id>`, `stripe:dispute-won:<id>` |
| Overpayment | Processor clearing or bank | Customer credit (a liability), applied to the next invoice | `payments.services.record_succeeded` |
| Write-off | Bad debt expense | Partner receivable | `invoices.services.write_off` (maker and checker); `collections` calls it, so phase 0 can ship it. A write-off of an invoice with unrecognized deferred lines also debits Deferred revenue for that part and cancels its schedule |
| Vendor bill, no receipt | Expense, or inventory | Supplier payable | `payables.services.post_bill` |
| Vendor bill matched to a receipt | Price or tax variance only (inventory or expense, the difference between the bill and what the receipt accrued), and input tax | Supplier payable (the same difference) | `payables.services.post_bill`. `purchasing.services.receive_purchase_order` already posted Dr Inventory / Cr Supplier payable at the order price, so the bill never debits inventory again. Variance goes to the price variance account. If three-way matching later moves receipts to a goods received not invoiced accrual, the receipt posts Cr GR/IR and the bill clears it; that changes the existing posting and is listed then |
| Bill payment | Supplier payable | Bank | `payables.services.pay_bill` |
| Bank fee or interest on the statement | Bank fees expense, or bank | Bank, or interest income | `banking.services.post_statement_line` |

The processor clearing account is what makes the books agree with the bank. Charges and fees land there, each payout empties it to the bank, and its balance at month end is exactly the money the processor still holds.

## Connecting any tool

| Surface | What it gives a tool | Notes |
|---|---|---|
| **REST, as today** | Every model and transition | `ModelViewSet` per model, transitions as `@action`s, the generated [api-routes.md](../reference/api-routes.md) |
| **API keys** | Machine sign-in without a person's password | A service account with a role and scopes (read, write, per area), the key hashed and shown once, expiring, revocable. JWT stays for people. |
| **Idempotency keys** | A retried request that never bills twice | The `Idempotency-Key` header on every unsafe request, kept 24 hours with the response it got |
| **Events and webhooks** | Hearing about changes instead of polling | A transactional outbox (the event written in the same transaction as the change) relayed to each subscribed endpoint, signed with HMAC-SHA256 over the timestamp and body, retried with backoff for three days, each delivery logged and replayable. Envelope: CloudEvents 1.0, matching zer0-CMS's `schemas/events/`; each event's JSON Schema is committed and versioned. |
| **Inbound processor webhooks** | The processor's news, verified | One endpoint per provider, signature checked, the event id stored (repeats ignored), work queued on Celery, a fast success reply |
| **Hosted pages** | A link a customer can pay from | A tokenized invoice page (view, download the PDF, pay through the processor's checkout), a quote acceptance page, a customer portal (invoices, statements, payment method, subscriptions) |
| **MCP** | AI agents as users with a role | Tools over the same services (draft an invoice, record a manual payment, AR aging, a customer's statement, a subscription's status), each checking the service account's role; money going out stays maker and checker |
| **Generated clients** | Typed access from Python and TypeScript | Built from the committed OpenAPI document; a drift check in CI |
| **Files** | Tools that only speak files | CSV export of invoices, payments and the journal; statement import; an export for an outside accountant |

The event catalog starts with:
- `partner.created`
- `quote.accepted`
- `subscription.created`, `.updated`, `.trial_ending`, `.past_due`, `.paused`, `.canceled`
- `invoice.posted`, `.sent`, `.paid`, `.overdue`, `.voided`
- `credit_note.posted`
- `payment.succeeded`, `.failed`, `.refunded`
- `dispute.opened`, `.closed`
- `payout.paid`
- `usage.recorded`
- `period.closed`

## How BASH Consulting uses it

- **Its own installation.** BASH runs a private deployment, separate from the server that runs its clients' content, with encrypted backups that have been restored at least once. Its company row is BASH Consulting. Its chart of accounts starts from a consulting template that ships here:
  - service and subscription revenue;
  - deferred revenue;
  - processor clearing;
  - sales tax payable;
  - processing fees;
  - hosting;
  - software;
  - contractors.
- **Clients and prices.** Each client is a `BusinessPartner`. BASH's price book (each tier, package, setup fee and managed unit) comes from its private pricing model, entered as prices in its own deployment, never committed here.
- **Its products ask one question.** zer0-CMS stops talking to Stripe. Its billing app subscribes to `subscription.*` and `invoice.paid` webhooks to turn a client's features on and off, and sends `usage.recorded` for reviews BASH approved, with an idempotency key per location and day for the request, and a permanent unique business key on each usage record (location, period and review id), because request keys expire after 24 hours and a later resend or backfill must not bill twice. This supersedes the "Stripe is the record" choice in bash-365.com's `docs/campaigns/every-review-answered/billing.md`. That document's collections timeline, tax questions and processor fees still hold, now as `collections` policy, `tax` configuration and `payments` fees.
- **Getting paid:**
  1. A quote accepted on its hosted page creates the subscription.
  2. The first invoice carries the setup fee.
  3. The client pays it through Stripe's checkout on the invoice page, saving a bank debit or card for the months after.
  4. Failed payments follow the dunning policy.
  5. Payouts and fees post themselves.
  6. The monthly bank statement import leaves only exceptions to look at.
- **Closing the month:**
  1. Recognize deferred revenue.
  2. Reconcile the bank and the clearing account.
  3. Review AR aging and write-offs.
  4. Lock the period.
  5. Read the statements, monthly recurring revenue and the deferred revenue rollforward.

## Phases

Each phase ends with `demo_erp` and the end-to-end suite extended to run the new flow through the real services with the books balanced. That's the repository's own definition of done.

| Phase | Delivers | Done when |
|---|---|---|
| **0. Books BASH can close** | `periods` (DJERP-008); credit notes and write-offs; tax lines with manual rates; payment terms; invoice PDF and email; AR aging and customer statements; the consulting chart of accounts | BASH can invoice by hand, record a transfer or check, issue a credit note, age its receivables and lock a month, and `demo_erp` does the same |
| **1. Get paid** | `integrations` (API keys, idempotency, outbox, signed webhooks); `payments` with the provider interface, Stripe in test mode first, and the clearing account; the hosted invoice page | A test-mode card and bank debit pay an invoice from its hosted page, the fee and the payout post, the clearing account empties, a webhook redelivered three times posts once, and a subscriber receives `invoice.paid` |
| **2. Recurring revenue** | `billing` (price book, quotes, subscriptions, trials, coupons, proration, usage, billing runs); `revrec`; `collections` | A month of BASH's real price book runs end to end in the demo: a quote accepted, a subscription billed with a setup fee, a failed payment chased, an annual prepayment recognized each month, and zer0-CMS switching a client's features from the events |
| **3. Books that reconcile** | `banking`; `payables`; `tax` by jurisdiction with the Stripe Tax provider as an option; a recon-engine adapter for billing events | A bank statement matches its payouts and bill payments with the exceptions listed, bills are paid and 1099 totals print, sales tax payable reports by jurisdiction |
| **4. For anyone** | Documents keyed to a company (several companies in one installation); MCP; generated clients; currencies other than the company's; exports for outside accountants | A second company's books run beside BASH's without touching them; an agent drafts an invoice over MCP that a person posts |

The PRD requirements and feature ids are proposed, not yet entered. Each phase's first pull request adds its own (`FR14` onward, `DJERP-019` onward) with the `features/features.yml` entries and the PRD trace the constitution's change process asks for, so ids are given out only for work that has started.

## Risks and controls

- **Double billing or double posting.** Handled by idempotency keys on requests, `source_reference` on every posting, stored processor event ids, and billing runs that claim each period once per subscription.
- **Posting into a closed month.** Phase 0's lock dates come first for this reason. A late webhook for a locked month posts on the first open date and says so.
- **Card data.** Hosted pages and tokens only. Processor keys are restricted keys in the deployment's environment, never in this repository, never logged (constitution § 2).
- **Unauthenticated hosted pages.** Quote, invoice and statement pages open by token, unlike the authenticated-by-default API. Tokens are long and random, expire, can be revoked, are rate limited, and a page that shows payment settings asks for a stronger sign-in.
- **Outbound webhook SSRF.** Only an admin registers an endpoint; it must be HTTPS; delivery refuses private, loopback and link-local addresses and does not follow redirects to them.
- **Webhook spoofing and replay.** Signatures checked with a timestamp window, event ids stored, the processor read back before money is recorded on a surprising event.
- **Sales tax.** The rules move: Colorado taxes hosted software from 2027, and Denver already taxes SaaS. Rates and jurisdictions are configuration with effective dates, and BASH's accountant decides what's taxable.
- **Scope creep.** Every phase is usable alone, and nothing in a later phase is required to close the books in an earlier one.

## Decisions for the maintainer

1. **The record lives here** ([ADR 0005](../adr/0005-billing-keeps-the-record.md), proposed). The alternative is Stripe Billing as the record, mirrored into the ledger. It's faster to start, but it charges a share of revenue and keeps subscriptions in a vendor's system.
2. **Stripe as the first processor.** Card and bank debit through one integration; QuickBooks Payments or a bank's own debit file could follow behind the same interface.
3. **Several companies now or in phase 4.** BASH alone needs one; offering this to clients needs several.
4. **API versioning.** Routes are `/api/<area>/` today. Webhook payloads and the generated clients need a version, either in the path (`/api/v1/`) or in a header. That's hard to reverse, so it needs its own ADR before phase 1.
5. **Where BASH's books run.** A server of their own, apart from the client-facing content platform.
