# ADR 0005 — Billing keeps the record; payment processors only move money

- **Status**: proposed
- **Date**: 2026-11-26
- **Deciders**: proposed by an AI agent (Claude Code) for the maintainer to ratify by merging
- **Related**: [docs/plan/billing-platform.md](../plan/billing-platform.md), DJERP-008 (fiscal periods, issue #45), [ADR 0004](0004-registry-driven-workspace-shell.md)

## Context

DjangoERP posts customer invoices and payments to its ledger, but a business that bills by the month needs more:
- subscriptions;
- a way to take a card or a bank debit;
- retries and reminders when a payment fails;
- deferred revenue;
- a way for other systems to learn that a client has paid.

Payment processors sell all of that as a package. Stripe Billing, for one, charges 0.7% of billing volume on top of its card and bank-debit fees, and becomes the record of customers, subscriptions and invoices. BASH Consulting, the first business to run on this, had designed its review service's billing that way (bash-365.com `docs/campaigns/every-review-answered/billing.md`). The maintainer has since asked for payments, invoicing and accounting as a core part of DjangoERP that any tool can integrate with.

The forces:
- the constitution's second mission (order-to-cash as open Django apps over an auditable ledger);
- its invariants (double entry, immutable posted history, money as decimals, posting only through services);
- the need to switch processors without rewriting invoices;
- the need for other systems (zer0-CMS first) to learn a client's status without depending on one vendor's API.

## Decision

DjangoERP keeps the record, and a payment processor only moves money.

1. **The record.** Customers (`partners.BusinessPartner`), prices, quotes, subscriptions, invoices, credit notes, receivables and the ledger live in DjangoERP. New apps:
   - `billing`: price book, quotes, subscriptions, usage, billing runs;
   - `revrec`;
   - `collections`;
   - `payments`;
   - `tax`;
   - `banking`;
   - `payables`;
   - `integrations`.

   `invoices` grows tax lines, credit notes, write-offs and delivery. Each depends inward on `journal`, `coa`, `partners`, `products` and `invoices`.
2. **Processors behind an interface.** `payments` defines a `Provider` interface: create a hosted checkout for an invoice, charge a saved method, refund, read a balance transaction, list payouts, verify and parse a webhook. Stripe is the first provider and "manual" (check, transfer) is always present.
   - Processor objects are referenced by id and never treated as the source of truth for what a customer owes.
   - No card or bank number is stored; only the processor's tokens are kept.
3. **A clearing account per processor.** A successful charge posts Dr processor clearing, Cr receivable. Its fee posts Dr fees, Cr clearing; its payout posts Dr bank, Cr clearing. The clearing balance always equals the funds the processor holds, so the ledger reconciles to the bank.
4. **Posting stays where it is.** Every money movement is a `services.py` transition that posts through `journal.services.post_entry`, with a `source_reference` derived from the business event and namespaced by provider, event type and id (for example `stripe:dispute-lost:<id>`), within the field's 64 characters. `post_entry` returns the existing entry for a repeated `source_reference`, so a bare processor id would drop the second posting of a dispute that opens and is then lost. Schedule lines and billing periods get their own prefixes. A webhook delivered twice posts once.
5. **Other systems learn from events.** A transactional outbox records versioned events (CloudEvents 1.0, JSON Schemas committed) in the same transaction as the change. `integrations` delivers them to subscribed endpoints, signed with HMAC-SHA256 and retried. Machine clients sign in with API keys for service accounts, and unsafe requests take an `Idempotency-Key`.

## Consequences

**Positive**

- One ledger answers what a customer owes, what was collected, what the processor holds and what's in the bank. There's no mirror to drift from a vendor's copy.
- Switching processors, or adding a second one, touches `payments` alone; invoices, subscriptions and the books don't change.
- The 0.7% share of billing volume that a vendor's subscription product charges is not paid.
- Any tool integrates through the same API, events and MCP tools, and zer0-CMS learns a client's status from DjangoERP's events alone.
- The design is open and inspectable, as the constitution's third mission asks.

**Negative**

- DjangoERP has to build what a billing vendor ships ready-made:
  - subscriptions, proration and trials;
  - dunning retries and reminder emails;
  - a hosted invoice page and customer portal;
  - webhook delivery with retries;
  - tax configuration.

  It's the larger part of the plan's phases 1 and 2.
- The processor's machine-learned retry timing (Stripe's Smart Retries) is not available to payments DjangoERP initiates. The dunning policy's schedule is set by hand.
- DjangoERP becomes a system that touches money and personal data, so its deployment needs production-grade backups, monitoring and secret handling before the first real charge.

## Alternatives considered

- **The vendor keeps the record, DjangoERP mirrors it.** Stripe Billing runs subscriptions and invoices, and DjangoERP posts what Stripe's webhooks report.
  - **For:** quick to start; Smart Retries come included.
  - **Against:** the share of billing volume; customers and contracts held in a vendor's system; every other tool coupled to that vendor; two invoice numbering schemes; a mirror that drifts whenever a webhook is missed.
- **An accounting package keeps the record** (QuickBooks Online or Xero, with their own payments). Their payments cost less per transaction for small businesses, but the record isn't open, isn't extensible, and isn't the commons the constitution describes.
- **Invoices only, with payments recorded by hand.** It's possible today, and phase 0 of the plan keeps it working. It doesn't scale past a handful of clients, and it gives other systems nothing to listen to.

## Supersedes / Superseded by

- Supersedes: none
- Superseded by: none
