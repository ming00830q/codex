# Methodology

The goal is to help a support engineer recover the current account state in
under a minute without confusing draft notes, historical context, and confirmed
production facts.

## Core Principles

1. Separate facts by confidence.
   Use labels such as `confirmed`, `pending verification`, `historical only`,
   and `expired` so readers know how much weight to place on each statement.

2. Put current state before history.
   The first screen should answer what is happening now, what is blocked, who
   owns the next action, and where the evidence lives.

3. Preserve evidence links without exposing evidence publicly.
   In private repositories, link to ticket systems, chat archives, dashboards,
   or delivery documents. In public templates, use placeholders only.

4. Distinguish temporary workarounds from formal conclusions.
   A workaround should include scope, risks, owner, expiration condition, and
   follow-up action.

5. Make handoff documents operational.
   Every repeated issue should include the symptom, known constraints, decision
   history, customer-facing wording, internal checks, and unresolved questions.

## Recommended Workflow

1. Build the first-screen Brief.
   Capture open cases, recent updates, risks, next actions, environment summary,
   information gaps, and source freshness.

2. Normalize issues into records.
   Each recurring issue gets a stable record with status, evidence, response
   guidance, and owner.

3. Record communication boundaries.
   Track what can be stated externally, what needs internal alignment, and what
   requires product, engineering, or delivery approval.

4. Refresh from source systems.
   Private implementations should refresh from tickets, chat exports, monitoring
   data, and project documents. Public templates must not include those sources.

5. Review before publication.
   Run the sanitization checklist and automated scans before pushing any derived
   material to a public repository.
