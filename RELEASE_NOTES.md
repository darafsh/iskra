# Release candidate notes

Changes relative to the supplied CEE Vote source:

- Added public configuration defaults, a separate private configuration example, deployment documentation, and the empty eight-table MariaDB schema.
- Made application name, hub name/link, committee name, header symbol and voting time zone configurable; kept attribution to the original CEE Hub and Darafsh.
- Added session-bound form CSRF tokens, POST logout, secure cookie defaults and fail-fast required configuration validation.
- Made DB connections request-scoped with explicit commits and cleanup; serialize vote submissions and admin election mutations using election row locks. Removed a duplicate, unused ballot submission function.
- Fixed page-title/script placement; locally serve Bootstrap after an integrity-checked install-time fetch rather than a visitor-side external CDN request.
- No production credentials, SQL data rows, backups, logs or historical Git metadata included. Review the package before publicly committing it.

Limitations inherited from original code: named ballots; admin bypass of membership eligibility; incomplete per-election eligibility, audit logging, early-results controls; destructive administrator operations; username-based identity; no end-to-end cryptographic verifiability. No comprehensive security or dependency audit has been performed. No live database, OAuth credentials or production deployment were used in preparing this release.

The provided schema and dependency versions originate from the supplied production snapshot. They should be tested on a fresh instance, including concurrent requests, before use for actual votes.

Validation performed for this package: all Python files parsed with `ast`, all 15 Jinja templates parsed, all 16 HTML forms checked for CSRF fields, and the SQL schema checked for eight CREATE TABLE statements and absence of INSERT statements. Runtime smoke tests are included but could not be run in the preparation environment because Flask, PyMySQL and mwoauth are not installed. Bootstrap CSS must be fetched during installation.
