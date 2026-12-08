# PriceMatch Database

## Current Architecture

The authoritative PriceMatch database is hosted
on server 195 using PostgreSQL 16.

- Database: enf
- Application schema: pricematch
- Shared inflation infrastructure: public schema

The previous standalone pricematch_db architecture
has been superseded.

## Database Snapshot - November 28, 2026

- 17 application tables
- 6 database views
- 35,343 product records
- 35,349 retailer listings
- 18,684 inflation-linked listings
- 8 integrated retailers
- 766 matching predictions

Canonical product grouping and distributed category
connectivity remain under development.

## Backend Integration

Start with:

- [Backend Integration Guide](handover/BACKEND_INTEGRATION.md)
- [Current Database Schema](handover/pricematch_schema.sql)
- [Column Definitions](handover/schema_columns.csv)
- [Database Views](handover/view_definitions.csv)

These files describe the current live database.

## Directory Structure

- handover/: Authoritative schema and integration documentation.
- migrations/: Server-based schema extensions 003-012.
- legacy/: Deprecated standalone database prototype.

## Important

Migrations 003-012 are extensions of the server-based
schema, not a standalone installation sequence.

The original migrations 000-002 are incompatible
with the current architecture.

Migration history reconciliation and fresh-installation
testing remain pending.

Do not execute migrations, schema exports or importers
against the shared server without database team approval.

Never commit database credentials or production data dumps.

## Financial services — Migration 014

Deployed and validated on November 28, 2026.

- 477 financial services and fee observations
- 52,232 indexed financial comparison relationships
- 46 valid zero-fee observations
- Dedicated financial catalog, history and comparison views

The current PriceMatch schema contains 20 tables and 11 views.

See financial_integration/README.md for implementation
details and handover/BACKEND_INTEGRATION.md for API guidance.

Financial services remain separate from physical products.

## Expanded inflation catalog - Migration 015

Deployed on November 28, 2026.

Provides direct access to 498,982 inflation catalog records
and approximately 19.23 million historical price observations
without duplicating the shared database.

The PriceMatch schema now contains 20 tables and 15 views.

See inflation_integration/README.md and
handover/BACKEND_INTEGRATION.md for integration details.

## Category classification - Migration 016

Deployed on November 28, 2026.

Provides category-aware discovery for the expanded
inflation catalog using the existing COICOP hierarchy.

The deployed schema contains 20 tables, 18 views,
126 validated constraints and 63 valid indexes.

Migration 016 completes the planned database architecture
for the current project milestone.

See DATABASE_STATUS.md for verified deployment metrics,
completed implementation and outstanding dependencies.
