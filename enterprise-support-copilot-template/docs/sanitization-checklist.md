# Sanitization Checklist

Use this checklist before publishing any customer-support project material to a
public repository.

## Remove Entirely

- Raw customer documents and attachments.
- Service reports, delivery reports, contracts, confirmations, licenses, keys,
  screenshots, meeting minutes, and hardware inventory.
- Ticket exports, chat exports, internal incident logs, and customer emails.
- Any copied text that identifies a real customer, partner, person, environment,
  host, account, or business system.

## Replace With Placeholders

- Customer name: `Example Customer`
- Product names that identify a private deployment: `Platform A`, `Storage B`
- Ticket numbers: `CASE-0001`
- People: `Support Owner`, `Customer Contact`
- Internal addresses: `example.internal`
- Dates that reveal incident timelines: use synthetic dates when publishing an
  example.

## Scan Patterns

At minimum, scan for:

- Private IP ranges: `10.x.x.x`, `172.16.x.x` through `172.31.x.x`,
  `192.168.x.x`
- Credentials: `password`, `passwd`, `secret`, `token`, `api_key`,
  `authorization`, `webhook`, `cookie`
- Key material: `BEGIN RSA`, `BEGIN OPENSSH`, `PRIVATE KEY`
- Customer names, aliases, project codenames, phone numbers, email addresses,
  and real ticket identifiers.

## Review Questions

- Can a reader identify the real customer or environment?
- Does any example contain copied production wording?
- Are there any file names that reveal customer identity?
- Are all examples synthetic?
- Would this repository remain safe if indexed by a public search engine?
