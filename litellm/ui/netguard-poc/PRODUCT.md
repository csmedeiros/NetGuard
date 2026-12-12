# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

delegated: static HTML, CSS and vanilla JS with synthetic data. This is a throwaway proof of concept (card zero of milestone M1), so it needs no build step and no framework, and it is discarded after the findings are recorded.

## Users

Primary: the security analyst, who opens the console several times a day to triage DLP events and to show the risk manager that the control works. Secondary, confirmed in the product request: the gateway administrator, who configures routing policy, keys, teams, and providers, and the LLM user whose calls are protected.

## Product Purpose

NetGuard is a fork of the LiteLLM AI gateway whose central value is data loss prevention for LLM traffic. It detects sensitive data in prompts, routes risky calls to a provider chosen by the customer instead of the original one, records every decision, and proves its effectiveness and risk impact on dashboards. Success: no prompt with sensitive data reaches the original provider, every decision is reviewable with its time, and the risk manager can read the effect of the control.

## Positioning

An LLM gateway where DLP decisions (block, route, mask) are first-class, auditable events with a customer-chosen destination, delivered under a cybersecurity brand identity rather than a generic developer-tool look.

## Operating Context

Gateway admin console used on desktop, inside a security or platform team. Today's console already has Guardrails, Policies, Guardrails Monitor, Logs, Virtual Keys, Teams, and Models screens (LiteLLM dashboard in `litellm/ui/litellm-dashboard`). This proof of concept re-skins that console and adds DLP-first screens, with mocked data and no backend.

## Capabilities and Constraints

Screens in scope for the PoC, confirmed by the user: DLP overview dashboard, DLP events list with prompt detail and decision time, routing policy by organization, team, and key, and the existing LiteLLM screens (Virtual Keys, Teams, Models) re-skinned. All data is synthetic and must be labelled as such. Undecided and not to be invented: whether a blocked prompt is stored masked, hashed, or in the clear and for how long; the risk-impact formula; real provider names approved for sensitive traffic.

## Brand Commitments

Binding, stated by the user: the UI must be compatible with the visual identity of netcenter.com.br, specifically its cybersecurity (Netcenter Cyber) vertical. Observed on netcenter.com.br/solucoes/ciberseguranca on 2026-12-12: dark grounds alternating near #202020 and #3c3c3b, orange primary #ff8200 with gradients toward #ffa95c, danger #760b20, neutral #878787, Barlow for body text and Sora for headings, logo "netcenter cyber" in orange and white. A second palette (#00b5eb and #003a5c) exists in the site CSS and is not part of the Cyber vertical as observed. The right to use the Netcenter logo in this public fork is not yet confirmed.

## Evidence on Hand

Screenshots of the Netcenter home and Cyber pages at `/tmp/claude-0/s/079704355333/scratchpad/netcenter-shots/`. The PRD draft at `/tmp/claude-0/s/079704355333/scratchpad/PRD-NetGuard.md`. No real DLP event data, no real customer data, and no approved logo file. Do not fabricate metrics, customers, or compliance claims.

## Product Principles

1. A DLP decision is an event with a time, an action, a rule, and an owner, and the interface always shows all four.
2. Sensitive content is masked by default. Seeing the original is a deliberate act.
3. The console must read as a working security product first and as a brand second.
4. Numbers that claim effectiveness show how they are computed.
5. Synthetic data is always labelled as synthetic.

## Accessibility & Inclusion

Not established by the user. Working assumption for the PoC: WCAG AA contrast and full keyboard operation, given the dark ground and orange accent.
