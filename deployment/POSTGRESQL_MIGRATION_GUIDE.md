# PostgreSQL Migration Guide — Jadeed Al Jazeera CRM

This guide documents the exact procedure for migrating the Jadeed Al Jazeera CRM from local development (SQLite) to production (PostgreSQL 15+ / 16).

---

## 1. Prerequisites

- PostgreSQL 15 or 16 installed or running in Docker.
- Python virtual environment with `psycopg2-binary` installed.
- Access to the existing development database (`backend/db.sqlite3`).

---

## 2. PostgreSQL Database Setup

Connect to PostgreSQL as a superuser (`postgres`) and execute:

```sql
-- 1. Create dedicated database user
CREATE USER jadeed_db_user WITH PASSWORD 'STRONG_PRODUCTION_PASSWORD_HERE';

-- 2. Create production database with UTF-8 encoding
CREATE DATABASE jadeed_crm_prod
    WITH OWNER jadeed_db_user
    ENCODING 'UTF8'
    LC_COLLATE 'en_US.UTF-8'
    LC_CTYPE 'en_US.UTF-8'
    TEMPLATE template0;

-- 3. Grant schema permissions
\connect jadeed_crm_prod
GRANT ALL ON SCHEMA public TO jadeed_db_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO jadeed_db_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO jadeed_db_user;
```

---

## 3. Data Export from SQLite

Django's `dumpdata` command exports the existing data with model relationships and UUIDs intact.

Run from the `backend/` directory:

```bash
# Export all CRM application data excluding ContentType and Permissions to avoid clashes
python manage.py dumpdata \
    --exclude contenttypes \
    --exclude auth.permission \
    --indent 2 \
    --output sqlite_export_data.json
```

Verify that `sqlite_export_data.json` is populated and contains your `api.user`, `api.customer`, `api.product`, `api.stockmovement`, `api.salesorder`, `api.invoice`, `api.payment`, and `api.dailyclosing` records.

---

## 4. PostgreSQL Schema Creation

Configure environment variables to point to PostgreSQL:

```bash
export DJANGO_SETTINGS_MODULE=core.settings_prod
export DB_ENGINE=django.db.backends.postgresql
export DB_NAME=jadeed_crm_prod
export DB_USER=jadeed_db_user
export DB_PASSWORD=STRONG_PRODUCTION_PASSWORD_HERE
export DB_HOST=localhost
export DB_PORT=5432
export SECRET_KEY=temporary_secret_key_for_migration_only
```

Run migrations on PostgreSQL to build clean relational schemas with proper foreign keys and indexes:

```bash
python manage.py migrate --run-syncdb
```

---

## 5. Data Import into PostgreSQL

Load the dumped JSON data into PostgreSQL:

```bash
python manage.py loaddata sqlite_export_data.json
```

### Handling PostgreSQL Auto-increment Sequences (if any)
While all domain models (`Customer`, `Product`, `StockMovement`, `SalesOrder`, `Invoice`, `Payment`, `DailyClosing`, etc.) use UUID primary keys, the custom `User` model inherits integer auto-increment ID (`id`). Reset PostgreSQL sequence counters:

```bash
python manage.py sqlsequencereset api | python manage.py dbshell
```

---

## 6. Post-Migration Verification Checklist

Run these queries in PostgreSQL `psql jadeed_crm_prod`:

1. **User Accounts & Roles**:
   ```sql
   SELECT username, email, role, is_active FROM api_user;
   ```
2. **Product Catalog & Prices**:
   ```sql
   SELECT product_code, name, egg_type, size FROM api_product;
   ```
3. **Stock Movements Ledger Count**:
   ```sql
   SELECT movement_type, COUNT(*), SUM(base_quantity) FROM api_stockmovement GROUP BY movement_type;
   ```
4. **Invoices and Payments Total**:
   ```sql
   SELECT COUNT(*), SUM(total_amount), SUM(paid_amount) FROM api_invoice;
   SELECT status, COUNT(*), SUM(amount) FROM api_payment GROUP BY status;
   ```
5. **Daily Closing Records**:
   ```sql
   SELECT closing_date, status, total_sales, expected_cash, actual_cash_handed_over FROM api_dailyclosing;
   ```

---

## 7. Rollback Plan

If migration fails during testing:
1. Delete the PostgreSQL database:
   ```sql
   DROP DATABASE jadeed_crm_prod;
   ```
2. Revert the Django application `.env` to SQLite:
   ```bash
   unset DB_ENGINE DB_NAME DB_USER DB_PASSWORD DB_HOST DB_PORT
   ```
3. Existing SQLite `db.sqlite3` remains completely untouched and immediately usable.
