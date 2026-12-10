# Deployment planning

Status: proposed outline only. No hosting platform, environment, CI/CD workflow or deployment is configured by this change.

## Existing foundation

PostgreSQL 17 schema and a migration runner are available. The runner targets pricematch_db and relies on local psql connection settings. There is no application artifact, health endpoint or deployment manifest in the reviewed tree.

## Decisions requiring team agreement

| Topic | Questions | Suggested reviewers |
|---|---|---|
| Hosting and environments | Where will development, staging and production run? Who owns access and cost? | Team, integration |
| Runtime and artifacts | Which backend/frontend runtimes and reproducible build process? | Backend, frontend |
| Configuration | Which settings are required per environment, and how are they validated? | Component owners, integration |
| Secrets | Which provider stores database credentials and who may access them? | Deployment owner |
| Database operations | Who runs migrations, backups, restore drills and recovery? | Database/backend, deployment owner |
| Data ingestion | How are external files delivered, scheduled, retried and audited? | Data, integration |
| Observability | Which logs, health signals, freshness metrics and alerts are needed? | Component owners |
| Rollback | Which app version and database changes remain compatible? | Backend, database, integration |

No provider or responsible individual is assumed by this document.

## Proposed release checklist for a future implementation

1. Record approved commit, build artifact, runtime versions and environment.
2. Pass applicable tests and review contract or migration changes.
3. Validate configuration and secret availability without printing values.
4. Verify backup and restore readiness before a database-affecting release.
5. Apply reviewed pending migrations using an authorized operator.
6. Deploy application components once they exist.
7. Run staging smoke checks: health, database connectivity, one comparison and one history query using controlled data.
8. Check error logs and source-data freshness; record release evidence.
9. Request explicit approval before production deployment where required by the team's agreed process.

## Proposed recovery approach

Retain the prior compatible application artifact and document restore procedures. Do not treat reversing SQL as automatically safe: migrations may be irreversible or incompatible with an older application. Decide between forward repair and verified restore with the database owner.

The current migration runner provides ordered transactional application, not a complete deployment or rollback system. Concurrent migration execution, locking and environment-specific database selection require separate review.

Week 1 deliverable: an agreed decision list and proposed runbook, not a deployed service.

---

## Week 5 Live Server Topology & Deployment Status (03 Dec 2026)

Following Team 03 & Team 04 infrastructure updates (29–30 Nov 2026), the deployment architecture spans four university/project servers:

| Server | Role & Services | Active Status | Open Integration / Ops Dependency |
| :--- | :--- | :--- | :--- |
| **`195`** (`87.248.157.195`) | Primary PostgreSQL 16 (`enf`, `pricematch` schema), Migrations `003`–`021`, Planned FastAPI host | Database deployed (`20` tables, `18` views, `mv_combined_latest_prices`) | **Blocker (DEF-09):** SSH tunneling disabled & external port/reverse proxy for FastAPI pending **Ata Özyeğin** (referred by Uraz 30 Nov). |
| **`119`** (`87.248.157.119`) | Twice-daily automated ingestion (`systemd` + `flock`, 02:30 & 09:30 TR), Cat `02,06,09–12` | Automated ingestion verified green (30 Nov); Frontend `api.js` currently targets `119:8000` | Align FastAPI deployed host (`119` vs `195`) with `frontend/js/api.js` and configure automated MV refresh cron (**Alp**). |
| **`201`** | Distributed inflation data node (Cat `05`, `13` — 477k raw rows) | Connected to `195` via `postgres_fdw` (Migration 017) | Read-only FDW federation operational. |
| **`88`** | Distributed inflation data node (Cat `07`, `08` — 165k raw rows) | Connected to `195` via `postgres_fdw` (Migration 017) | Read-only FDW federation operational. |
| **`87.248.157.147:8001`** | Live UI deployment preview noted in root `README.md` | Reachable UI preview | Sync with merged `main` build once PR #16, `backend/shared-db-schema`, and `week4/frontend-api-integration` land. |

### Week 5 Release & Verification Gate
1. **Infrastructure Gate (`Ata Özyeğin` & `Alp`):** Enable SSH tunnel on `195` for Yake, configure FastAPI reverse proxy / firewall port, and enable `mv_combined_latest_prices` auto-refresh cron.
2. **Code Integration Gate (`DEF-10`):** Merge in order: PR #16 (`fatima/database-integration`) ➔ `backend/shared-db-schema` (`v0.5.0`) ➔ `week4/frontend-api-integration` (updating `PRICE_MATCH_API_BASE`).
3. **Automated Smoke Verification:** Execute `python "Frontend & System Integration Team/Integration/smoke_test.py" --url http://<DEPLOYED_API_URL> --v05` and confirm `GET /health`, `/api/v1/products`, `/api/v1/financial/services`, and `/api/v1/inflation/catalog` return HTTP 200.
4. **Hardening Checks:** Confirm PostgreSQL service auto-starts on reboot and verify backup restoration on a non-production target (`DATABASE_STATUS.md`).
