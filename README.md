# Torob Intelligence Platform

A production-grade market intelligence system that monitors Bosch appliance prices on Torob.com, Iran's leading price comparison platform.

## Overview

The Torob Intelligence Platform automatically tracks market prices for ~450 Bosch home appliances on Torob.com and compares them against Nabkade's purchase prices to provide pricing intelligence and profit margin calculations.

**Key Features:**
- Automated daily price monitoring via residential proxy
- Real-time USDT/IRT exchange rate conversion
- Market statistics (min/max/avg/median prices, seller count, competition score)
- Product matching between Nabkade and Torob catalogs
- Catalog recovery for missing Bosch models
- Production-grade error handling and recovery
- SQLite persistence with backup strategy

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    CLI Entry Points                      │
├──────────────────┬──────────────────┬───────────────────┤
│  cli/bootstrap.py│  cli/monitor.py  │  matcher/main.py  │
│  (Recovery)      │  (Daily Monitor) │  (Product Match)  │
└────────┬─────────┴────────┬─────────┴─────────┬─────────┘
         │                  │                   │
         ▼                  ▼                   ▼
┌─────────────────────────────────────────────────────────┐
│              crawler/ (Shared Infrastructure)            │
│  HttpClient │ ProxyManager │ RetryPolicy │ CircuitBreaker│
│  Fingerprint│ Scheduler    │ Metrics     │ TorobCrawler  │
│  Currency   │ SellerParser │ Statistics  │ MonitorDB     │
│  Production │ Bootstrap    │ Recovery    │               │
└─────────────────────────┬───────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────┐
│                    Data Layer                            │
│  watch_list.db │ monitor_store.db │ bosch_prefixes.json │
└─────────────────────────────────────────────────────────┘
```

## Installation

### Prerequisites

- Python 3.11+
- pip

### Setup

```bash
# Clone repository
git clone https://github.com/Manooocher/bosch-market-intelligence.git
cd torob-int

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your credentials
```

## Configuration

### Environment Variables

`.env.example` lists every variable that the Python code and the Compose files read, and holds placeholders only. The frontend has its own variable, `VITE_API_URL`: see `frontend/README.md`. Copy `.env.example` to `.env`, which Git ignores, and put your values there. The repository is public: never write a real value into a tracked file.

| Variable | Description | Required |
|----------|-------------|----------|
| `TOROB_PROXY_ENABLED` | Enable residential proxy | Yes |
| `TOROB_PROXY_USER` | Proxy-Cheap username | Yes |
| `TOROB_PROXY_PASS` | Proxy-Cheap password | Yes |
| `TOROB_PROXY_COUNTRY` | Proxy country code (IR) | Yes |
| `TABDEAL_API_URL` | Exchange rate API endpoint | Yes |
| `DB_PASSWORD` | PostgreSQL password. There is no default: without it the crawler, the matcher and both Compose files stop with an error, and so does the API when `DB_URL` is not set | Yes |
| `DB_USER` | PostgreSQL user. Set it: the default is `torob` in the code and in `docker-compose.yml`, but `torob_user` in `docker-compose.db.yml` | Recommended |
| `DB_HOST`, `DB_PORT`, `DB_NAME` | Default `localhost`, `5432`, `torob_intel` | No |
| `DB_URL` | Full address for the API and Alembic only, used instead of all `DB_*` values. The crawler and the matcher ignore it and still need `DB_PASSWORD` | No |
| `PGADMIN_PASSWORD` | pgAdmin password | Only for pgAdmin |

Use only letters, digits, `-`, `_` and `.` in `DB_PASSWORD` and `PGADMIN_PASSWORD`, and write them without quotes. Compose and the application read some other characters differently, for example `$` and quotes.

### Database with Docker Compose

The Compose files are in `docker/`, so Compose does not find the `.env` in the repository root by itself. Name it, from the repository root:

```bash
docker compose --env-file .env -f docker/docker-compose.db.yml up -d       # PostgreSQL only
docker compose --env-file .env -f docker/docker-compose.yml up -d db       # PostgreSQL of the full stack
docker compose --env-file .env -f docker/docker-compose.yml up -d pgadmin  # pgAdmin on 127.0.0.1:5050
scripts/ci/check_compose.sh                                                # validate both files, start nothing
```

- A variable set in the shell wins over `.env`.
- PostgreSQL and pgAdmin are published on `127.0.0.1` only. An existing container keeps its old port binding until it is recreated.
- PostgreSQL uses `DB_USER` and `DB_PASSWORD` only when it creates a new volume. Changing `DB_PASSWORD` later does not change the password of an existing volume: change it in PostgreSQL first (`\password` in `psql`), then in `.env`.

### Database schema

Alembic manages the schema (`db/migrations/`). Starting the API, the crawler or the matcher creates and changes no table. `alembic` connects to the same address as the API and prints host, port and database name first: read that line.

**Create a new database.** In an empty database, from the repository root or in the API image:

```bash
alembic upgrade head
```

**Adopt an existing database.** A database from before Alembic has the tables but no version. The code works with it as it is; `alembic upgrade` refuses it and changes nothing. **If it holds real data, the project owner has to approve these steps first.** Run them from the repository root in one `bash` or `zsh` shell, and close that shell afterwards.

1. Name the server, the database to adopt, and a second one that does not exist yet. The last line waits for the password, which is not shown and is part of no other line. The empty `DB_URL` is needed: without it Alembic follows a `DB_URL` in `.env`.

   ```bash
   export DB_URL= DB_HOST=localhost DB_PORT=5432 DB_USER=your_db_user
   export PGHOST=$DB_HOST PGPORT=$DB_PORT PGUSER=$DB_USER
   EXISTING=torob_intel NEW=schema_check
   read -rs DB_PASSWORD && export DB_PASSWORD PGPASSWORD=$DB_PASSWORD
   ```
2. Make a backup, then build the second database. The backup holds real data: keep it in `data/backups/`, which Git ignores.

   ```bash
   mkdir -p data/backups &&
     pg_dump -Fc -f data/backups/before-alembic.dump "${EXISTING:?}" &&
     createdb "${NEW:?}" &&
     DB_NAME=$NEW alembic upgrade head
   ```
3. Compare the structures:

   ```bash
   structure() { pg_dump --schema-only --no-owner --no-privileges "$1" | grep -vE '^(--|$|\\(un)?restrict )'; }
   ( set -o pipefail
     old=$(structure "${EXISTING:?}") && new=$(structure "${NEW:?}") &&
       grep -q '^CREATE TABLE' <<<"$old" &&
       ! difference=$(diff <(echo "$old") <(echo "$new")) &&
       echo "$difference" &&
       grep -q '^> CREATE TABLE public.alembic_version ' <<<"$difference" &&
       echo 'COMPARED: read every line above' ) || { echo 'FAILED: do not stamp'; false; }
   ```

   `alembic_version` has to show up as new (`>`). An empty result or `FAILED` means that the comparison itself failed, for example because of a wrong port or the same database twice: do not stamp. Apart from `alembic_version`, only `migration_log` may differ (`<`). A different order of the columns is harmless. With any other difference, stop: a stamp would record a schema that is not there.
4. Run `DB_NAME=${EXISTING:?} alembic stamp 0001`. It adds the table `alembic_version` and nothing else. Then remove the second database: `dropdb schema_check`.

`alembic downgrade` below `0001` is refused, because it would drop all data.

## Quick Start

A new, empty database needs `alembic upgrade head` before the first start: see [Database schema](#database-schema).

### 1. Bootstrap (Recovery)

Recover missing Bosch models and build the Watch List:

```bash
python -m cli.bootstrap
```

### 2. Daily Monitor

Run the daily price monitoring:

```bash
python -m cli.monitor
```

### 3. Product Matcher

Rebuild the Watch List from catalogs:

```bash
python -m matcher.main
```

## Recovery Pipeline

```
Missing SKUs → Torob Search → Validate → Patch Catalog → Rebuild Matcher → Watch List
```

The recovery pipeline:
1. Loads missing SKUs from `data/analysis/catalog_coverage.csv`
2. Searches Torob for each SKU via residential proxy
3. Validates results (SKU in title, Bosch brand, no duplicates)
4. Patches `bosch_products_links.final.csv` with recovered products
5. Rebuilds matcher indexes and Watch List

## Matcher Pipeline

```
Torob Catalog + Nabkade Catalog → SKU Extraction → Candidate Generation → Scoring → Confidence → Watch List
```

The matcher:
1. Extracts Bosch model numbers (149 prefixes)
2. Generates candidates via inverted index
3. Scores candidates using multi-signal matching
4. Classifies confidence (HIGH/MEDIUM/LOW)
5. Builds Watch List in SQLite

## Daily Monitor

```
Watch List → Exchange Rate → Torob Search → Seller Parse → Statistics → SQLite
```

The monitor:
1. Loads ~500 products from Watch List (HIGH + MEDIUM confidence)
2. Fetches current USDT/IRT exchange rate from Tabdeal
3. Searches Torob for each product via residential proxy
4. Parses seller data and computes market statistics
5. Stores results in SQLite

## Project Structure

```
torob-int/
├── .env.example              # Environment template
├── .gitignore                # Git ignore rules
├── requirements.txt          # Python dependencies
├── README.md                 # This file
├── LICENSE                   # License
├── CHANGELOG.md             # Version history
├── RELEASE_NOTES.md          # Release notes
│
├── crawler/                  # Shared infrastructure
│   ├── config.py            # Configuration
│   ├── interfaces.py        # Abstract base classes
│   ├── http_client.py       # HTTP client
│   ├── proxy.py             # Proxy management
│   ├── proxy_health.py      # Proxy health tracking
│   ├── fingerprint.py       # Browser identity
│   ├── circuit_breaker.py   # Circuit breaker
│   ├── retry.py             # Error classification
│   ├── scheduler.py         # Request scheduling
│   ├── metrics.py           # Metrics collection
│   ├── torob.py             # Torob API adapter
│   ├── currency.py          # Exchange rate
│   ├── seller_parser.py     # Seller data parsing
│   ├── statistics.py        # Market statistics
│   ├── monitor.py           # Daily monitor
│   ├── monitor_db.py        # Monitor database
│   ├── bootstrap.py         # Catalog bootstrap
│   ├── recovery.py          # Catalog recovery
│   ├── discovery.py         # Category discovery
│   └── production.py        # Production utilities
│
├── matcher/                 # Product matching
│   ├── main.py             # Matcher entry point
│   ├── normalize.py        # Text normalization
│   ├── sku.py              # SKU extraction
│   ├── index.py            # Inverted index
│   ├── candidate.py        # Candidate generation
│   ├── scorer.py           # Scoring engine
│   ├── confidence.py       # Confidence classification
│   ├── store.py            # SQLite storage
│   ├── qa.py               # QA report
│   └── review.py           # Review queue
│
├── cli/                     # CLI entry points
│   ├── bootstrap.py       # Recovery pipeline
│   └── monitor.py         # Daily monitor
│
├── scripts/                # Deployment scripts
│   ├── bootstrap.sh       # Linux wrapper
│   └── monitor.sh         # Linux wrapper
│
├── tests/                  # Test suite
│   └── test_monitor_modules.py
│
└── data/                   # Data directory
    ├── bosch_prefixes.json    # SKU prefix dictionary
    ├── bosch_products_links.csv
    ├── bosch_products_links.final.csv
    ├── leaf_categories.json
    └── torob.sqlite3          # Original Torob data
```

## Production Deployment

### Linux (Recommended)

```bash
# Install
cd /opt/torob
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Configure
cp .env.example .env
vim .env
alembic upgrade head  # only for a new, empty database, before the first start: see "Database schema"

# Set up cron (daily at 6 AM)
chmod +x scripts/monitor.sh
crontab -e
# Add: 0 6 * * * /opt/torob/scripts/monitor.sh
```

### Systemd Service

```ini
[Unit]
Description=Torob Bosch Product Watcher
After=network.target

[Service]
Type=oneshot
WorkingDirectory=/opt/torob
ExecStart=/opt/torob/venv/bin/python -m cli.monitor
Restart=on-failure
RestartSec=300

[Install]
WantedBy=multi-user.target
```

## Testing

With Docker, exactly as CI runs them (`.github/workflows/ci.yml`):

```bash
scripts/ci/python_tests.sh                 # unit, integration and crawler infrastructure tests
scripts/ci/frontend_checks.sh              # ESLint, Vitest, TypeScript, production build
scripts/ci/check_compose.sh                # both Compose files
scripts/ci/secret_scan.sh origin/main..HEAD  # committed files and the commits of the branch
```

The first two work in two phases. The installation phase may use the package registries and runs no test. The test phase runs in containers that have no route to an external network.

Without containers, `python -m pytest` and `npm run test:run` have only the guard inside the test process (`tests/support/network_guard.py`, `frontend/src/test/networkGuard.ts`). It stops an attempt to reach another host and fails the test, even when the code catches the error, but it does not see every attempt. In Python it covers Python sockets and host name lookups, `curl_cffi`, `libpq` (`psycopg2`) and Python child processes; in Vitest, connections through Node's `net`, which `fetch`, `XMLHttpRequest` and axios use. Other native programs, and Python started with `-I`, `-S` or `-E`, are stopped only by the network of the containers.

Integration tests write to a database, so they accept only one whose name starts with `test_` or ends with `_test` and that `seed_test_database.py` has marked. They read `TEST_DB_*` from the shell, never `DB_*`, `DB_URL` or `.env`, and are skipped when it is not set:

```bash
export TEST_DB_HOST=127.0.0.1 TEST_DB_PORT=55432 TEST_DB_NAME=market_test TEST_DB_USER=tester TEST_DB_PASSWORD=dummy_local
docker run -d --rm --name market-test-db -p 127.0.0.1:55432:5432 -e POSTGRES_USER=tester \
    -e POSTGRES_PASSWORD="$TEST_DB_PASSWORD" -e POSTGRES_DB=market_test postgres:15-alpine
until docker exec market-test-db pg_isready -q -h 127.0.0.1; do sleep 1; done
python tests/support/seed_test_database.py && python -m pytest
```

The seed script builds the tables with Alembic and stops at a test database from before Alembic. That one holds only invented rows: remove it with `docker rm -f market-test-db` and run the commands above again.

`requirements.txt` names the dependencies; CI and the API image install the exact versions in `requirements.lock`. After a change, regenerate it: `uv pip compile requirements.txt --universal --python-version 3.12 --generate-hashes -o requirements.lock` (add `--upgrade` for newer versions).

## Development

```bash
# Run matcher
python -m matcher.main

# Run monitor
python -m cli.monitor

# Run bootstrap
python -m cli.bootstrap
```

## License

MIT License

## Contributing

1. Fork the repository
2. Create a feature branch
3. Commit your changes
4. Push to the branch
5. Create a Pull Request
