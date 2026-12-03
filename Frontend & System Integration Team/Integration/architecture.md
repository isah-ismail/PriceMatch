# System architecture and data flow

Status: Week 1 proposal, 2026-11-05. Baseline: fork main at `f53cb3c`.

## Existing components

The repository has specification scrapers, retailer specification CSVs, PostgreSQL migrations and a migration runner. Daily price CSVs are produced externally. No integrated importer, backend API, frontend or cross-retailer matching pipeline is present in the reviewed tree.

## Proposed boundaries

The integration stages below are responsibilities to agree, not new implemented services. They may eventually run in one process; this diagram does not prescribe microservices, frameworks, queues or hosting.

```mermaid
flowchart LR
    subgraph External["External sources"]
        D["Inflation study daily price CSVs"]
        R["Retailer APIs and pages"]
    end
    subgraph Existing["Existing repository components"]
        S["Specification scrapers"]
        C["Retailer specification CSVs"]
        M["SQL migrations and runner"]
        DB[("PostgreSQL schema")]
    end
    subgraph Future["Proposed / future integration"]
        V["Validate and normalize"]
        J["Resolve retailer listing"]
        Q["Rejected or ambiguous records with reasons"]
        P["Canonical product assignment: matching-team boundary"]
        I["Transactional repeatable import"]
        A["Backend API"]
        F["Frontend"]
    end
    R --> S
    D -->|"Beymen reads existing names"| S
    S --> C
    D -.-> V
    C -.-> V
    V --> J
    V --> Q
    J -->|"Missing or ambiguous"| Q
    J -->|"Resolved"| P
    P -->|"Approved assignment"| I
    M --> DB
    I --> DB
    DB --> A
    A --> F
```

Solid connections inside the existing group describe available component relationships; all connections involving future components are proposed. The schema exists as SQL; this does not assert a deployed database.

## Proposed end-to-end sequence

```mermaid
sequenceDiagram
    participant Source as Daily prices and specifications
    participant Integration as Future integration layer
    participant Matching as Future matching boundary
    participant DB as PostgreSQL
    participant API as Future API
    participant User as Future frontend
    Source->>Integration: Source records and observation dates
    Integration->>Integration: Validate fields, identifiers, prices and currency
    Integration->>Integration: Join by retailer ID or unique grocery name
    alt Invalid, missing or ambiguous
        Integration->>Integration: Record reason and retain provenance
    else Resolved listing
        Integration->>Matching: Request canonical product assignment
        Matching-->>Integration: Assignment or unresolved result
        opt Assignment approved under agreed contract
            Integration->>DB: Transactional offer and history write
            Note over Integration,DB: Deduplication and stale-update policy require team agreement
            DB-->>Integration: Commit result
        end
    end
    User->>API: Search, comparison or history request
    API->>DB: Query comparable products and offers
    DB-->>API: Results
    API-->>User: Offers, history and freshness
```

## Existing database relationships

```mermaid
erDiagram
    categories o|--o{ categories : parent
    categories ||--o{ products : contains
    brands o|--o{ products : labels
    products ||--o{ offers : has
    retailers ||--o{ offers : publishes
    offers ||--o{ price_history : records
```

The schema also has `schema_migrations`. Category self-parenting is prohibited, but longer cycles are not prevented by that check.

## Ownership boundaries to confirm

Data collection owns source extraction and source-format documentation; matching owns canonical product and hierarchy decisions; database/backend owns persistence and API contracts; system integration coordinates contracts, environment setup, test evidence and deployment planning. These are proposed responsibility boundaries, not assignments of unapproved work.

See [open decisions](integration-contract.md). The section above documents the **Week 1 baseline (6-table `pricematch_db` proposal)**.

---

## Week 5 Updated Architecture: Distributed Shared Database (Nov 29–30, 2026)

Per Team 03 database updates (PR #16, Migrations `003`–`021`) and `backend/shared-db-schema` (`v0.5.0`), the active target architecture replaces the standalone 6-table database with the **shared PostgreSQL 16 `enf` database (`pricematch` schema) on server `195`**, federating all **13 COICOP categories** across four servers (`195`, `119`, `201`, `88`) via `postgres_fdw`.

```mermaid
flowchart LR
    subgraph Sources["Distributed Data & Automation (119, 201, 88, 195)"]
        S119["Server 119: Twice-daily systemd ingestion (02:30 & 09:30 TR) + Cat 02,06,09,10,11,12"]
        S201["Server 201: Cat 05, 13"]
        S88["Server 88: Cat 07, 08"]
        S195["Server 195: Cat 01, 03, 04 (528k rows)"]
    end

    subgraph DB["Server 195: PostgreSQL 16 (enf / pricematch schema)"]
        FDW["postgres_fdw Federation (1.64M raw records)"]
        MAT["mv_combined_latest_prices (35,349 listings, Migration 019)"]
        CAN["v_canonical_products + product_canonical_map (35,287 products)"]
        FIN["Financial Views (477 services, 52,232 comparisons)"]
        INF["v_inflation_classified_catalog (~500k browsable records)"]
        USR["favorites & price_alerts (UUID user_id -> public.users)"]
    end

    subgraph App["Application & UI Layer"]
        API["FastAPI Backend v0.5.0 (/api/v1/products, /financial, /inflation, /favorites, /alerts)"]
        UI["Static HTML/CSS/JS Frontend (index, search, product)"]
    end

    S119 --> FDW
    S201 --> FDW
    S88 --> FDW
    S195 --> FDW
    FDW --> INF
    FDW --> MAT
    MAT --> API
    CAN --> API
    FIN --> API
    INF --> API
    USR --> API
    API <-->|"HTTPS / Reverse Proxy (Pending Ata Özyeğin)"| UI
```

### Key Architectural Shifts (Week 1 ➔ Week 5)
1. **6 Tables ➔ 20 Tables & 18 Views:** Expanded beyond `categories/brands/products/retailers/offers/price_history` to include `listings`, `listing_specs`, `match_reviews`, `product_canonical_map`, `favorites`, `price_alerts`, `alert_events`, financial service tables, and distributed inflation views.
2. **Automated Scheduled Ingestion:** Replaced ad-hoc CSV imports (`import_week3.py`) with automated `systemd` + `flock` ingestion on server `119` (`02:30` and `09:30` Europe/Istanbul) and materialized view refreshes (Migration 019–020).
3. **Canonical Grouping Boundary:** Only approved match reviews (`match_reviews`, currently 56 smartphone groups / 105 audited listings) merge listings into canonical products; unconfirmed pairs and `raw_only` inflation records remain isolated.
4. **Expanded API Scope:** Added `/api/v1/financial/*` (credit card annual fees) and `/api/v1/inflation/*` (all 13 categories) alongside core retail product comparisons.
