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

## Week 6 Live Server Topology & Launch Readiness (Updated 11 Dec 2026)

Following Team 1/3/4 updates (29 Nov – 11 Dec 2026, including the 7 Dec directive to launch a real-data website on the Cimri-reserved server by Friday 11 Dec):

| Server / Endpoint | Role & Services | Active Status (11 Dec 2026) | Open Integration / Ops Dependency |
| :--- | :--- | :--- | :--- |
| **`195` (`185.254.28.195:8000` / `enf`)** | Primary PostgreSQL 16 (`enf`, `pricematch` schema) + Confirmed FastAPI API host | DB live (`20` tables, `18` views, `mv_combined_latest_prices`); Frontend `deployment-config.js` (`5084f7b`) targets `http://185.254.28.195:8000/api/v1` | Confirm CORS, reverse proxy/HTTPS, and `user_key` vs `user_id` alignment (**DEF-19**); sync 7 Dec DB ingest updates into PR #16 (**DEF-21**). |
| **`87.248.157.147`** | Website host reserved for Cimri (`README.md` commit `d3267fd`) | Updated in root `README.md` (`:8001` removed on 9 Dec) | Deploy merged `week4/frontend-api-integration` build (`f6b28c7`) and verify live search/product/favorites flow. |
| **`119`** (`87.248.157.119`) | Twice-daily automated ingestion (`systemd` + `flock`, 02:30 & 09:30 TR), Cat `02,06,09–12` | Automated ingestion active | Configure automated `mv_combined_latest_prices` refresh cron (**Alp**, **DEF-14**). |
| **`201` & `88`** | Distributed inflation nodes (Cat `05, 13` on `201`; Cat `07, 08` on `88`) | Connected to `195` via `postgres_fdw` (Migration 017) | Read-only FDW federation operational. |

### Week 6 Friday Launch Gate Checklist
1. **Live API Check (`185.254.28.195:8000`):** Run `python "Frontend & System Integration Team/Integration/smoke_test.py" --url http://185.254.28.195:8000 --v05` to verify health, real category counts (`8` domains / `13` COICOP), multi-offer comparison, and `/financial` + `/inflation` responses.
2. **Code Integration Gate (`DEF-10`, `DEF-19`, `DEF-21`):** Reconcile `/favorites` identity (`user_key` vs `user_id`), update `PR #16` with 7 Dec dataset ingestion changes, and merge **PR #16 ➔ `backend/shared-db-schema` ➔ `week4/frontend-api-integration`** onto `main`.
3. **Browser E2E Check (`87.248.157.147`):** Verify real product search across the extended catalog (tech + 7 new categories), EN/TR/AR switcher, pagination, cheapest offer highlighting, and zero console/CORS errors.
4. **Hardening Checks:** Confirm PostgreSQL service auto-starts on reboot, MV refresh cron runs after `02:30`/`09:30` ingestion, and backup restoration is verified (`DATABASE_STATUS.md`).
