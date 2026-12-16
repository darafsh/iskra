# Iskra — Wikimedia hub voting tool

Iskra is a Flask application originally developed by Mohammad Heidarzadeh ([Darafsh](https://meta.wikimedia.org/wiki/User:Darafsh)) for the Wikimedia CEE Hub Steering Committee. The original instance is [cee-vote.toolforge.org](https://cee-vote.toolforge.org/). This release candidate is intended for independent deployments, including the North America Hub. It does not contain production configuration, voter records, ballots, or database credentials.

## Features and governance model

- Wikimedia account authentication (OAuth 1.0a).
- Administrators manage committee membership, votes, options and results.
- Single-choice, multiple-choice (with a selection limit), and yes/no/abstain ballots.
- Draft, open, closed and archived states; configurable opening/closing times and vote editing.
- Independent branding, time zone, OAuth consumer, administrator list and database for each hub.

**Important:** this is an internal, identified voting system, not a secret-ballot or independently audited election system. Database operators can associate votes with Wikimedia usernames. Administrators can vote even if not on the committee list, and can view aggregate results before closure. The existing `eligible_voters`, `audit_logs`, and `show_results_before_close` schema features are not fully implemented: eligibility is global (committee members plus admins), and the early-results flag does not restrict admin access. There is no complete audit trail or public results page. Administrators can permanently delete votes, including ballots. Establish appropriate governance, data access, privacy, retention and backup policies before using it. Do not use for high-stakes or secret elections without further review and implementation.

## Deploy a separate instance on Wikimedia Toolforge

These instructions assume a new, empty tool account and database. Do not run the schema against an existing installation. The name `na-hub-vote` below is only an example and must be replaced with the actual registered name.

### 1. Create a tool and obtain the source

Create a tool account at [Toolforge Toolsadmin](https://toolsadmin.wikimedia.org/tools/), with the desired maintainers. SSH to Toolforge:

```sh
ssh YOUR_WIKIMEDIA_DEVELOPER_ACCOUNT@login.toolforge.org
become na-hub-vote
mkdir -p "$HOME/www/python"
cd "$HOME/www/python"
# Substitute the actual public repository URL once published:
git clone YOUR_REPOSITORY_URL src
```

Alternatively, extract the release archive into `$HOME/www/python/src` so that `app.py` is directly in that directory. The source repository and the instance have separate lifecycles; do not copy the original CEE tool account, its database, or OAuth credentials.

### 2. Create a new ToolsDB database

The new tool's database credentials are in `$HOME/replica.my.cnf`. Inspect them privately, never paste them into an issue or repository. Database names must begin with the database username followed by two underscores. Connect and create your database, replacing `DBUSER` with your own database username:

```sh
mariadb --defaults-file="$HOME/replica.my.cnf" -h tools.db.svc.wikimedia.cloud
```

```sql
CREATE DATABASE `DBUSER__iskra` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
EXIT;
```

Then import the schema (eight empty tables):

```sh
cd "$HOME/www/python/src"
mariadb --defaults-file="$HOME/replica.my.cnf" -h tools.db.svc.wikimedia.cloud DBUSER__iskra < database/schema.sql
```

### 3. Register a separate Wikimedia OAuth consumer

Use [Meta OAuth consumer registration](https://meta.wikimedia.org/wiki/Special:OAuthConsumerRegistration/propose). Select OAuth 1.0a, for multiple users (not owner-only), using the identity/basic authentication grant only. Register the fixed callback URL `https://na-hub-vote.toolforge.org/auth/callback` with the actual tool name substituted. Do not request editing rights. Record the consumer key and secret privately and follow the approval process. The application uses the fixed callback registered with the consumer.

### 4. Set private configuration and branding

```sh
cd "$HOME/www/python/src"
umask 077
mkdir -p instance
cp config.example.py instance/config.py
chmod 600 instance/config.py
python3 -c 'import secrets; print(secrets.token_hex(32))'
nano instance/config.py
```

Use the generated value for `SECRET_KEY`. Fill in the new database and OAuth credentials, and configure `APP_NAME`, `HUB_NAME`, `HUB_URL`, `COMMITTEE_NAME`, `APP_SYMBOL`, and `VOTING_TIMEZONE` as desired. The example uses North America Hub and UTC. Select one agreed time zone before creating votes; do not change it during active voting, because existing dates are stored as local wall-clock values. Keep `SESSION_COOKIE_SECURE` enabled in production. Never commit `instance/config.py`.

### 5. Install dependencies and initialize the first administrator

Create the virtual environment within the same Toolforge Python runtime that will run the web service. Python 3.13 is an example supported runtime; check current Toolforge documentation if the image has changed.

```sh
toolforge webservice python3.13 shell
python3 -m venv "$HOME/www/python/venv"
source "$HOME/www/python/venv/bin/activate"
cd "$HOME/www/python/src"
python -m pip install -r requirements.txt
python scripts/fetch_assets.py
python scripts/init_admin.py 'Exact Wikimedia Username'
python -m unittest discover -s tests -v
exit
```

The asset script downloads Bootstrap 5.3.3 once and checks its SHA-384 integrity; it is served locally, not from a third-party CDN in visitors' browsers. If the Toolforge environment cannot access the CDN, run the script on another trusted machine and securely copy `app/static/bootstrap.min.css` to that location in the new tool. Bootstrap is separately MIT-licensed; its CSS includes the upstream copyright/license notice. The dependency list is taken from the original instance and has not been independently resolved or audited here.

### 6. Start the new service

```sh
toolforge webservice python3.13 start
toolforge webservice status
```

Visit the new tool's HTTPS URL, sign in with the first admin's Wikimedia account, and add the approved committee members and any additional admins. Create a test vote before inviting real users. The original CEE deployment is unaffected.

## Acceptance checklist (use disposable test accounts and votes)

- Sign in with an administrator, committee member and non-member; verify the non-member cannot submit a ballot or access administration.
- Create all three voting types and check selection limits and results; test edit-enabled and edit-disabled ballots.
- Verify open and close dates in the configured time zone and ensure closed votes reject submissions.
- Verify CSRF rejection, logout, and correct counts after vote edits; test simultaneous submission and admin status changes.
- Review privacy and governance limitations above with the hub. Verify backup/restore and operator access before accepting real ballots.

## Local development

Use a disposable MariaDB database and a dedicated OAuth registration if testing login. Copy `config.example.py` to `instance/config.py`, install requirements in a virtual environment and fetch assets as above. With a local configuration, run `python -m flask --app app:create_app run` (do not expose the development server publicly). For local HTTP only, explicitly set `SESSION_COOKIE_SECURE = False` in the private development config; OAuth requires a registered matching callback. For a production WSGI server outside Toolforge, use `gunicorn 'app:create_app()'` behind HTTPS with appropriate proxy settings.

## References

- [Toolforge Python web services](https://wikitech.wikimedia.org/wiki/Help:Toolforge/Web/Python)
- [Toolforge ToolsDB](https://wikitech.wikimedia.org/wiki/Help:Toolforge/ToolsDB)
- [Toolforge Flask OAuth example](https://wikitech.wikimedia.org/wiki/Help:Toolforge/My_first_Flask_OAuth_tool)
- [MediaWiki OAuth developer documentation](https://www.mediawiki.org/wiki/OAuth/For_Developers)

## License and release status

Apache License 2.0 is included for review by the original author before publication. This package is a portability and baseline-hardening release candidate, not an independently security-audited or live-tested release. Review `RELEASE_NOTES.md` before publication.
