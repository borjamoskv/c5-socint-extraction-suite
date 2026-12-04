# Security policy

## Supported versions

Fixes are developed against the default branch. Version 1.5 introduces the
`sha256-json-v2` evidence format; earlier unversioned seals do not bind field
names or scalar types and are not accepted by the new verifier.

## Integrity and trust boundaries

- Merkle verification checks document integrity against the supplied root. It
  does not authenticate an author, source, timestamp, or factual claim. An
  attacker able to replace both the data and its seal can recompute the hash.
- Analyses are heuristic outputs, not verified evidence of identity, automation,
  or coordination. The JSON names the derived analyses separately, but they
  reside in the same capture as the collected data.
- The SQLite vault stores local captures without encryption. Its insertion
  path preserves prior captures, but this is not an immutable ledger or a
  protection against other processes with filesystem access.
- Collection performs outbound requests to public services and sometimes
  mirrors. Do not treat it as anonymous, private, or offline collection.
- URLs and remote content are untrusted. Run the CLI only with targets you
  intend to access; it is not designed as an unrestricted public URL-fetching
  service. Respect service access restrictions and applicable permissions.
- Never commit cookies, bearer tokens, private captures, or session credentials.

## Reporting a vulnerability

Avoid publishing exploitable details in an issue before a fix is available.
Use GitHub's private vulnerability reporting option when enabled, or contact
the maintainer at the email listed in `pyproject.toml` to arrange disclosure.
Include the affected revision, a minimal synthetic reproduction, expected and
actual behavior, and relevant platform/Python versions. Do not send secrets or
personal evidence datasets.

There is no formal security certification or guaranteed response-time SLA.
