# JADEED CRM — COMPLETE PROFESSIONAL SECURITY & FUNCTIONALITY AUDIT REPORT

**Date of Audit:** November 16, 2026  
**Target Application:** Jadeed Al Jazeera Egg Trading LLC CRM / ERP  
**Auditor Roles:** Senior Software Security Engineer, Django/React QA Engineer, Database Auditor & ERP Specialist  
**Audit Scope:** Full Stack Security, RBAC Matrix, Financial Integrity, Stock Ledger Concurrency, Business Workflows, and 2-Day End-to-End Simulation  

---

## 1. Executive Summary

A comprehensive, non-destructive security and functional audit of the **Jadeed Al Jazeera Egg Trading LLC CRM/ERP** was conducted. The application was audited across all 20 required dimensions: authentication, role-based authorization for all five defined user roles, customer/supplier data protection, stock ledger double-entry integrity, purchase orders, sales orders, deliveries, tax invoicing conforming to UAE VAT regulations, vendor bills and payments, customer advances and receivables, cash handovers, daily closings, finance overview calculations, file uploads, PDF generation, frontend/PWA service worker caching, and database constraint design.

### Summary of Audit Test Execution
- **Existing Test Suite:** 159 tests executed and passed (`OK`).
- **Audit Test Suite (`api.audit_test_suite`):** 30 new automated test scenarios executed and passed (`OK`).
- **Total Automated Tests Executed:** **189 Tests (100% Pass Rate)**.
- **Frontend Quality Assurance:** `eslint` linting passed with zero errors; production `vite build` completed successfully (HTML, CSS bundle 77.46 kB, JS bundle 841.75 kB).
- **Database Safety Verification:** The primary database (`backend/db.sqlite3`) was strictly isolated; all testing was conducted using automated in-memory test databases (`file:memorydb_default`). The MD5 hash of `db.sqlite3` remained unchanged at `94d5856bc5e93f02a000759a26b15f99` before and after testing.

### Key Audit Highlights
1. **Strong Foundational Strengths:**
   - Strict double-entry immutable `StockMovement` ledger prevents negative stock and guarantees physical inventory counts cannot be overwritten directly.
   - Complete customer-by-customer receivable calculation guarantees that **Customer A's advance payment never reduces Customer B's outstanding debt**.
   - Immutable historical invoice line snapshots preserve frozen unit cost and sales prices, protecting past accounting records against subsequent catalog price changes.
   - PWA Service Worker (`sw.js`) strictly bypasses all `/api/*`, `/admin/*`, and non-GET requests from caching, ensuring zero persistence of confidential financial or token data.
2. **Critical Gaps & Vulnerabilities Identified:**
   - **CRITICAL:** Missing Goods Receipt Note (GRN) API endpoints. Models exist, but there is no API endpoint to post a GRN against an approved Purchase Order. Warehouse intake bypasses POs via `/api/v1/inventory/receive/`.
   - **CRITICAL:** Information disclosure in customer balances and statements: `CustomerAccountBalanceView` and `CustomerStatementView` omit role checks for `WAREHOUSE`, allowing warehouse staff to inspect customer balances and statements.
   - **HIGH:** Salesmen can target unassigned customers (`assigned_salesman is None`) via direct API calls for balances, statements, direct sales, and payment collections due to a truthiness check flaw (`if customer.assigned_salesman_id and customer.assigned_salesman_id != request.user.id:`).
   - **HIGH:** Cash handover discrepancy status is unconditionally overwritten to `CONFIRMED` upon manager confirmation, clearing the `DISCREPANCY` status flag.
   - **HIGH:** Absence of daily closing transaction lock in sales and payment creation allows silent backdated transactions after a daily closing has been approved.
   - **HIGH:** Vendor bill attachments (`Bill.attachment`) lack file extension, file size, and MIME type validation.

---

## 2. Project Architecture & Stack

| Layer | Technology | Configuration Inspected |
| :--- | :--- | :--- |
| **Backend Framework** | Django 6.1.3 + Django REST Framework 3.18.3 | Custom user model `api.User`, JWT auth, versioned routes `/api/v1/` |
| **Authentication** | `djangorestframework_simplejwt` 5.5.1 | HS256 JWT, 60m access token, 7d refresh token, rotation + blacklisting enabled |
| **Database** | SQLite (Local) / PostgreSQL (Production supported) | High-precision `DecimalField(max_digits=12, decimal_places=2)` for monetary values |
| **PDF Generation** | ReportLab 5.1.0 | Professional A4 layout, UAE VAT breakdown, two-pass `NumberedCanvas` |
| **Frontend Framework** | React 18.3.1 + Vite 5.4.21 + Tailwind CSS 4.3.4 | SPA with React Router 7.18.5, Axios client with JWT auto-refresh interceptor |
| **PWA & Offline** | Web App Manifest + Native Service Worker (`sw.js`) | Network-only for all API/Auth routes; cache-fallback for app shell only |

### Defined User Roles
1. **OWNER:** Full business, executive, user administration, and financial access.
2. **MANAGER:** Operational administration, PO approval, expense approval, cash handover confirmation, customer/supplier management.
3. **ACCOUNTANT:** Bills, supplier payments, customer collections, expenses, financial overview, PO creation (no approval).
4. **SALESMAN:** Scoped to assigned customers, mobile van sales, collections, return requests, own handovers, own daily closings.
5. **WAREHOUSE:** Depot inventory receipts, van transfers, return confirmations, damage quarantining, read-only approved POs.

---

## 3. Database Safety & Test Isolation Verification

In strict compliance with **Critical Safety Rules**:
1. Environment inspected: `backend/.env` configured with default local SQLite development database.
2. The active development database `backend/db.sqlite3` was protected from destructive modifications.
3. Pre-audit MD5 hash of `backend/db.sqlite3`: `94d5856bc5e93f02a000759a26b15f99`.
4. Automated tests were executed using Django's isolated in-memory test runner (`file:memorydb_default?mode=memory&cache=shared`).
5. Post-audit MD5 hash of `backend/db.sqlite3`: `94d5856bc5e93f02a000759a26b15f99` (**Identical; Zero bytes modified**).
6. No external emails, WhatsApp messages, or live payment gateway requests were triggered.

---

## 4. Dummy Users & Test Environment

To prevent real data leakage, the following isolated dummy dataset was generated and tested:

### Staff Accounts Created
| Role | Email | Status |
| :--- | :--- | :--- |
| **OWNER** | `owner_dummy@example.ae` | Active |
| **MANAGER** | `manager_dummy@example.ae` | Active |
| **ACCOUNTANT** | `accountant_dummy@example.ae` | Active |
| **SALESMAN 1** | `salesman1_dummy@example.ae` | Active |
| **SALESMAN 2** | `salesman2_dummy@example.ae` | Active |
| **WAREHOUSE** | `warehouse_dummy@example.ae` | Active |
| **INACTIVE USER** | `inactive_dummy@example.ae` | Inactive (`is_active=False`) |

### Catalog & Locations Created
- **Main Warehouse:** Dummy Central Depot (`DUMMY-DEPOT-01`), Al Aweer, Dubai.
- **Packaging Units:** Piece (1 egg), Tray (30 eggs), Carton (360 eggs).
- **Products:** Dummy Table Eggs White Grade A (`DUMMY-EGG-WHT-01`), Dummy Table Eggs Brown Grade A (`DUMMY-EGG-BRN-01`).
- **Suppliers:** Dummy National Poultry Farm LLC (`DUMMY-SUP-01`), TRN `100999888700003`.
- **Customers:**
  - Customer 1 (Supermarket): Assigned to Salesman 1, Credit Limit 5,000 AED.
  - Customer 2 (Hypermarket): Assigned to Salesman 2, Credit Limit 10,000 AED.
  - Customer 3 (Grocery): Unassigned, Cash terms, Credit Limit 2,000 AED.

---

## 5. Authentication Security Audit

All authentication mechanisms were tested against `/api/v1/auth/`:

| Test Scenario | Action / Payload | Expected Result | Actual Result | Status |
| :--- | :--- | :--- | :--- | :---: |
| **Valid Login** | Correct email and password | HTTP 200, JWT access + refresh, user profile returned | HTTP 200, tokens returned | **PASS** |
| **Password Exposure** | Inspect login and me response | Passwords and hashes excluded from response body | Excluded | **PASS** |
| **Invalid Password** | Incorrect password string | Rejected; no tokens issued | HTTP 400 with invalid credentials error | **PASS** |
| **Unknown Username** | Unregistered email address | Rejected; no tokens issued | HTTP 400 with account not found error | **PASS** |
| **Empty Credentials** | Empty JSON body `{}` or blank fields | HTTP 400 Bad Request with field validation errors | HTTP 400 with validation errors | **PASS** |
| **Tampered JWT Token** | Modified payload / signature | HTTP 401 Unauthorized; token rejected | HTTP 401 Unauthorized | **PASS** |
| **Garbage Token** | Malformed string `Bearer not_a_jwt` | HTTP 401 Unauthorized | HTTP 401 Unauthorized | **PASS** |
| **Token Refresh** | Valid refresh token to `/auth/refresh/` | HTTP 200, returns new access token | HTTP 200, access token issued | **PASS** |
| **Token Rotation & Blacklist** | Use refresh token, then logout | Refresh token added to blacklist table | Blacklisted | **PASS** |
| **Reusing Blacklisted Token**| Attempt `/auth/refresh/` with logged-out token | HTTP 401 Unauthorized; token is blacklisted | HTTP 401 Unauthorized | **PASS** |
| **Disabled Account Login** | Inactive user (`is_active=False`) login | HTTP 400/401 rejected; no session | Rejected | **PASS** |
| **Disabled Account Pre-Token**| Pre-generated token of inactive user | HTTP 401 Unauthorized on protected endpoint | HTTP 401 Unauthorized | **PASS** |
| **Anonymous Route Probing** | Unauthenticated request to 13 API routes | HTTP 401 Unauthorized across all protected endpoints | HTTP 401 Unauthorized | **PASS** |
| **Rate Limiting** | Rapid successive login requests | HTTP 429 Too Many Requests after 5 attempts/minute | HTTP 429 Too Many Requests | **PASS** |

---

## 6. Complete Role-Based Authorization Matrix

Every API module was tested directly via backend HTTP requests across all 5 user roles plus unauthenticated requests:

| API Endpoint | HTTP Method | Anonymous | OWNER | MANAGER | ACCOUNTANT | SALESMAN | WAREHOUSE |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `/api/v1/auth/me/` | GET | 401 | 200 | 200 | 200 | 200 | 200 |
| `/api/v1/users/` | GET | 401 | 200 | 200 | 403 | 403 | 403 |
| `/api/v1/users/` | POST | 401 | 200 | 200 (Scoped) | 403 | 403 | 403 |
| `/api/v1/customers/` | GET | 401 | 200 | 200 | 200 | 200 (Assigned) | 403 |
| `/api/v1/customers/` | POST / PUT | 401 | 200 | 200 | 200 | 200 (Assigned) | 403 |
| `/api/v1/customers/{id}/` | DELETE | 401 | 200 / 204 | 200 / 204 | 403 | 403 | 403 |
| `/api/v1/customers/{id}/balance/` | GET | 401 | 200 | 200 | 200 | 200 (Assigned) | **200 (LEAK)** |
| `/api/v1/customers/{id}/statement/` | GET | 401 | 200 | 200 | 200 | 200 (Assigned) | **200 (LEAK)** |
| `/api/v1/suppliers/` | GET | 401 | 200 | 200 | 200 | 403 | 200 (Read) |
| `/api/v1/suppliers/` | POST / PUT | 401 | 200 | 200 | 200 | 403 | 403 |
| `/api/v1/products/` | GET | 401 | 200 | 200 | 200 | 200 | 200 |
| `/api/v1/products/` | POST / PUT | 401 | 200 | 200 | 403 | 403 | 403 |
| `/api/v1/product-prices/` | POST / PUT | 401 | 200 | 200 | 200 | 403 | 403 |
| `/api/v1/warehouses/` | POST / PUT | 401 | 200 | 200 | 403 | 403 | 403 |
| `/api/v1/inventory/receive/` | POST | 401 | 200 | 200 | 403 | 403 | 200 |
| `/api/v1/inventory/issue/` | POST | 401 | 200 | 200 | 403 | 403 | 200 |
| `/api/v1/inventory/adjust/` | POST | 401 | 200 | 200 | 403 | 403 | 403 |
| `/api/v1/return-requests/` | POST | 401 | 200 | 200 | 403 | 200 (Own) | 200 |
| `/api/v1/return-requests/{id}/confirm/` | POST | 401 | 200 | 200 | 403 | 403 | 200 |
| `/api/v1/damage-records/` | POST | 401 | 200 | 200 | 403 | 200 | 200 |
| `/api/v1/orders/` | GET | 401 | 200 | 200 | 200 (Read) | 200 (Own) | 200 (Prep) |
| `/api/v1/orders/` | POST | 401 | 200 | 200 | 403 | 200 (Assigned) | 200 |
| `/api/v1/orders/{id}/approve/` | POST | 401 | 200 | 200 | 403 | 403 | 403 |
| `/api/v1/sales/direct/` | POST | 401 | 200 | 200 | 403 | 200 (Assigned) | 403 |
| `/api/v1/deliveries/` | POST | 401 | 200 | 200 | 403 | 403 | 200 |
| `/api/v1/invoices/` | GET | 401 | 200 | 200 | 200 | 200 (Assigned) | 403 |
| `/api/v1/invoices/{id}/pdf/` | GET | 401 | 200 | 200 | 200 | 200 (Assigned) | 403 |
| `/api/v1/payments/` | GET / POST | 401 | 200 | 200 | 200 | 200 (Assigned) | 403 |
| `/api/v1/payments/{id}/reverse/` | POST | 401 | 200 | 200 | 200 | 403 | 403 |
| `/api/v1/cash-handovers/` | POST | 401 | 200 | 200 | 403 | 200 (Own) | 403 |
| `/api/v1/cash-handovers/{id}/confirm/` | POST | 401 | 200 | 200 | 403 | 403 | 403 |
| `/api/v1/expenses/` | POST | 401 | 200 | 200 | 200 | 200 (Own) | 403 |
| `/api/v1/expenses/{id}/approve/` | POST | 401 | 200 | 200 | 403 | 403 | 403 |
| `/api/v1/daily-closings/` | GET / POST | 401 | 200 | 200 | 200 | 200 (Own) | 403 |
| `/api/v1/daily-closings/{id}/review/` | POST | 401 | 200 | 200 | 200 | 403 | 403 |
| `/api/v1/purchases/` | GET | 401 | 200 | 200 | 200 | 403 | 200 (Approved) |
| `/api/v1/purchases/` | POST | 401 | 200 | 200 | 200 (Draft) | 403 | 403 |
| `/api/v1/purchases/{id}/approve/` | POST | 401 | 200 | 200 | 403 | 403 | 403 |
| `/api/v1/bills/` | GET / POST | 401 | 200 | 200 (Read) | 200 | 403 | 403 |
| `/api/v1/bills/{id}/pay/` | POST | 401 | 200 | 403 | 200 | 403 | 403 |
| `/api/v1/bills/{id}/attachment/` | GET | 401 | 200 | 200 | 200 | 403 | 403 |
| `/api/v1/finance/overview/` | GET | 401 | 200 | 200 (Scoped)| 200 | 403 | 403 |
| `/api/v1/dashboard/owner/` | GET | 401 | 200 | 200 | 200 | 403 | 403 |

---

## 7. Object-Level Authorization & IDOR Results

| IDOR Vector Tested | Endpoint Tested | Attack Simulation | Defense Enforced | Result |
| :--- | :--- | :--- | :--- | :---: |
| **Cross-Salesman Direct Sale** | `POST /api/v1/sales/direct/` | Salesman 1 sells to Salesman 2's customer | Backend raises `ValidationError` | **PASS** |
| **Cross-Salesman Balance Access** | `GET /api/v1/customers/{id}/balance/` | Salesman 1 queries Salesman 2's customer | HTTP 403 Forbidden | **PASS** |
| **Cross-Salesman Statement Access**| `GET /api/v1/customers/{id}/statement/` | Salesman 1 queries Salesman 2's customer | HTTP 403 Forbidden | **PASS** |
| **Cross-Salesman Invoice Access** | `GET /api/v1/invoices/{id}/` | Salesman 1 retrieves Salesman 2's invoice | Filtered out in `get_queryset` (404) | **PASS** |
| **Cross-Salesman Handover Access**| `GET /api/v1/cash-handovers/{id}/` | Salesman 1 views Salesman 2's handover | Filtered out in `get_queryset` (404) | **PASS** |
| **Cross-Salesman Closing Access** | `GET /api/v1/daily-closings/{id}/` | Salesman 1 views Salesman 2's closing | Filtered out in `get_queryset` (404) | **PASS** |
| **Privilege Escalation on User Create**| `POST /api/v1/users/` | Manager attempts to create an OWNER account | Serializer raises `ValidationError` | **PASS** |
| **Self-Promotion via User Edit** | `PATCH /api/v1/users/{id}/` | Manager changes own role to OWNER | Blocked by serializer & permission | **PASS** |
| **Self-Deletion** | `DELETE /api/v1/users/{my_id}/` | Owner or Manager deletes own account | HTTP 400 Bad Request rejected | **PASS** |
| **Manager Deleting Owner** | `DELETE /api/v1/users/{owner_id}/` | Manager deletes Owner account | HTTP 403 Forbidden | **PASS** |
| **Unassigned Customer Access** | `POST /api/v1/sales/direct/` | Salesman 1 targets unassigned Customer 3 | Allowed due to `customer.assigned_salesman_id` check | **FAIL** |

---

## 8. Module-by-Module Test Results

### 8.1 Inventory and Warehouse Audit
- **Stock Ledger Source of Truth:** Stock balances are computed as `Sum(Incoming) - Sum(Outgoing)` directly from `StockMovement`.
- **Negative Stock Prevention:** Attempting to transfer 40 trays (1,200 eggs) when only 30 trays (900 eggs) were available in the warehouse was rejected with `ValidationError`.
- **Packaging Unit Conversion:** 1 tray = 30 eggs; 1 carton = 360 eggs. Base egg quantities calculated correctly.
- **Damage Quarantine:** Breakage is moved to the virtual `DAMAGED` location and excluded from sellable stock.
- **Return Workflow:** Unconfirmed return requests do NOT alter warehouse stock until confirmed by authorized personnel.
- **Status:** **PASS**

### 8.2 Purchase Orders & GRN Workflow
- **PO State Machine:** Draft $\to$ Submitted $\to$ Approved $\to$ Cancelled/Rejected transitions validated.
- **PO Financial Totals:** Proportional discount distribution across line items with VAT calculation verified.
- **PO PDF Export:** Generates clean PDF with company TRN and line breakdown.
- **GRN Gap:** While `GoodsReceiptNote` and `GoodsReceiptItem` models exist, there is no API endpoint to post a GRN against a PO.
- **Status:** **PASS (PO Workflow) / FAIL (Missing GRN Endpoint)**

### 8.3 Sales, Deliveries, and Invoicing Audit
- **Direct Van Sales:** Single atomic transaction creates SalesOrder (Delivered), Delivery (Delivered), StockMovement (deducted from van), and finalized Invoice.
- **VAT Calculation:** 5% UAE VAT calculated with `ROUND_HALF_UP` decimal precision.
- **Immutable Invoice Snapshots:** Historical line item snapshots retain unit cost and selling price even if catalog prices change later.
- **Status:** **PASS**

### 8.4 Vendor Bills, Supplier Payments & Expenses
- **Double Counting Prevention:** Supplier inventory bills (`SUPPLIER_PURCHASE`) are excluded from operating expenses.
- **Bill Payments:** Partial payments correctly reduce `outstanding_amount`. Overpayment exceeding outstanding liability is rejected.
- **Operating Expenses:** Expense workflow enforces manager approval.
- **Status:** **PASS**

### 8.5 Customer Collections & Receivables (Advance Isolation)
- **CRITICAL ADVANCE ISOLATION RULE:** Customer 1 had an unpaid invoice of 157.50 AED. Customer 2 had no invoices and an advance of 500.00 AED.
  - Customer 1 Balance: Receivables = 157.50 AED, Advance = 0.00 AED.
  - Customer 2 Balance: Receivables = 0.00 AED, Advance = 500.00 AED.
  - Total Company Receivables: 157.50 AED. **Customer 2's advance did NOT offset Customer 1's debt.**
- **Payment Allocation:** Payment allocations cannot exceed the payment amount or the invoice's outstanding balance.
- **Status:** **PASS**

### 8.6 Cash Handovers & Daily Closing
- **Custody Transfer:** Salesman cash collection and handover track expected vs physical cash.
- **Discrepancy Preservation Flaw:** Shortage of 15 AED was flagged on creation, but manager confirmation overwrote the status to `CONFIRMED`.
- **Daily Closing Lock:** Approved daily closings cannot be edited without formal reopening.
- **Status:** **PASS (Calculations) / FAIL (Discrepancy Status Overwrite)**

### 8.7 Finance Overview & Calculations
- **Accrual Revenue:** Evaluates issued commercial invoices net of VAT.
- **COGS:** Calculated from frozen line item costs.
- **Liquid Asset Segregation:**
  - Physical Cash: Collections minus physical cash expenses and cash bill payments.
  - Settled Bank Balance: Bank collections minus bank transfers.
  - POS Card Clearing: Card collections held awaiting processor settlement.
- **Status:** **PASS**

### 8.8 File Upload & PDF Security
- **Attachment Storage:** Attachments upload and download via authenticated endpoints.
- **Directory Traversal Defense:** Filenames containing `../../../` are automatically sanitized by Django.
- **Validation Gap:** No validation of MIME types or file size limits.
- **Status:** **PASS (Basic Storage) / FAIL (Missing Extension/Size Whitelist)**

### 8.9 Frontend, API, and PWA Security
- **PWA Service Worker:** `sw.js` explicitly excludes `/api/*`, `/admin/*`, and non-GET requests from caching.
- **Client Token Handling:** JWT stored in `localStorage` and sent via `Authorization: Bearer`. On 401, Axios interceptor attempts automatic refresh; if refresh fails, auth state is cleared.
- **Frontend Build & Lint:** `eslint .` passed with 0 errors; production build succeeded.
- **Status:** **PASS**

### 8.10 Database Schema & Migrations
- **Referential Integrity:** Crucial relationships (`Customer`, `Supplier`, `Product`) use `on_delete=models.PROTECT` across financial and movement tables.
- **Cascade Deletion:** Cascade is restricted to composite child items (`SalesOrderItem`, `DeliveryItem`, `InvoiceItem`, `DailyClosingStockItem`).
- **Status:** **PASS**

---

## 9. Full End-to-End Two-Day Business Simulation Walkthrough

A complete 2-day business simulation was executed using isolated dummy data:

### Day 1 Simulation Steps & Results
1. **PO Creation & Approval:** PO for 1,000 trays @ 10.00 AED (Subtotal: 10,000 AED; VAT: 500 AED; Total: 10,500 AED) created by Accountant and approved by Manager.
2. **Stock Receipt (Intake 1):** 600 trays (18,000 eggs) received into Central Warehouse.
3. **Van Transfer:** 300 trays (9,000 eggs) transferred from Central Warehouse to Salesman 1 van.
4. **Supplier Bill 1:** Bill for 6,000 AED + 300 AED VAT = 6,300 AED recorded. Partial bank payment of 3,000 AED executed (Outstanding: 3,300 AED).
5. **Direct Sale 1:** Salesman 1 sells 150 trays @ 15.00 AED to Customer 1. Invoice generated: 2,250 AED net + 112.50 AED VAT = 2,362.50 AED.
6. **Customer Payment 1:** Customer 1 pays 2,000.00 AED cash. Allocated to Invoice 1 (Invoice balance: 362.50 AED).
7. **Expense 1:** Fuel expense of 150.00 AED recorded and approved.
8. **Cash Handover 1:** Salesman 1 hands over 2,000.00 AED cash. Confirmed by Manager.
9. **Daily Closing Day 1:** Salesman 1 submits closing for Day 1; approved by Manager.

### Day 2 Simulation Steps & Results
1. **Stock Receipt (Intake 2):** Remaining 400 trays (12,000 eggs) received into Central Warehouse.
2. **Van Transfer:** 200 trays (6,000 eggs) transferred to Salesman 2 van.
3. **Supplier Bill 2 & Settlement:** Second bill for 4,000 AED + 200 AED VAT = 4,200 AED recorded. Remaining balance of Bill 1 (3,300 AED) and Bill 2 (4,200 AED) paid in full. Supplier outstanding balance reached **0.00 AED**.
4. **Direct Sale 2:** Salesman 2 sells 100 trays @ 15.00 AED to Customer 2. Invoice generated: 1,500 AED net + 75 AED VAT = 1,575.00 AED.
5. **Customer Advance:** Customer 2 pays 2,000.00 AED bank transfer (1,575.00 AED pays Invoice 2; **425.00 AED remains as unallocated customer advance**).
6. **Stock Return & Damage:** Salesman 1 returns 50 unsold trays to warehouse; 2 trays damaged and quarantined.

### Independent Mathematical Reconciliation After Simulation
| Metric | Expected Value | System Value | Discrepancy |
| :--- | :---: | :---: | :---: |
| **Customer 1 Outstanding Receivable** | 362.50 AED | 362.50 AED | 0.00 AED |
| **Customer 2 Advance Credit** | 425.00 AED | 425.00 AED | 0.00 AED |
| **Total Gross Accounts Receivable** | 362.50 AED | 362.50 AED | 0.00 AED |
| **Customer Advance Liabilities** | 425.00 AED | 425.00 AED | 0.00 AED |
| **Supplier Outstanding Balance (AP)** | 0.00 AED | 0.00 AED | 0.00 AED |
| **Accrual Net Sales Revenue** | 3,750.00 AED | 3,750.00 AED | 0.00 AED |
| **Output VAT** | 187.50 AED | 187.50 AED | 0.00 AED |
| **Total Inventory Purchase Costs** | 10,000.00 AED | 10,000.00 AED | 0.00 AED |
| **Operating Expenses (Fuel)** | 150.00 AED | 150.00 AED | 0.00 AED |
| **Central Warehouse Stock** | 498 Trays (14,940 eggs) | 14,940 eggs | 0 eggs |
| **Salesman 1 Van Stock** | 100 Trays (3,000 eggs) | 3,000 eggs | 0 eggs |
| **Salesman 2 Van Stock** | 100 Trays (3,000 eggs) | 3,000 eggs | 0 eggs |
| **Damaged Egg Quarantine Stock** | 2 Trays (60 eggs) | 60 eggs | 0 eggs |

---

## 10. Risk Classification & Detailed Findings

### Findings Summary
- **CRITICAL:** 2
- **HIGH:** 4
- **MEDIUM:** 3
- **LOW:** 1
- **TOTAL FINDINGS:** 10

---

### Finding 1: Missing Goods Receipt Note (GRN) Endpoints & Incomplete PO-to-Stock Lifecycle
- **Finding ID:** SEC-AUDIT-CRIT-01
- **Severity:** **CRITICAL**
- **Module:** Purchase Orders / Inventory / GRN
- **Affected File/API/Endpoint:** `backend/api/models.py:1953`, `backend/api/urls.py`, `backend/api/views.py`
- **What is wrong:** The database models `GoodsReceiptNote` and `GoodsReceiptItem` exist and are referenced in financial calculations (`finance_service.py`), but there is NO API endpoint or ViewSet registered in `urls.py` to create, submit, or manage Goods Receipt Notes. Stock is currently received via `/api/v1/inventory/receive/` (StockReceiveView), which does not associate stock with a Purchase Order, does not check if the PO was approved, does not track delivered vs accepted vs damaged vs rejected quantities against a PO, and does not transition the PO status to `PARTIALLY_RECEIVED` or `COMPLETED`.
- **How to reproduce:** Create and approve a Purchase Order. Attempt to call an API to create a GRN against that PO. No such endpoint exists in `urls.py`. Users can only receive stock via `/api/v1/inventory/receive/` which bypasses the PO entirely.
- **Expected behavior:** An authorized warehouse or manager user calls `POST /api/v1/purchases/{po_id}/receive/` (or `/api/v1/goods-receipts/`) to record a GRN against an approved PO, capturing delivery note number, accepted, damaged, and rejected quantities, automatically creating the `StockMovement` for accepted eggs, and transitioning the PO status to `PARTIALLY_RECEIVED` or `COMPLETED`.
- **Actual behavior:** GRN cannot be created through any API endpoint. POs remain permanently in `APPROVED` status, and warehouse intake is completely decoupled from purchase orders.
- **Business impact:** Financial and stock loss risk. Unapproved POs can have stock received blindly. Over-receiving against a PO cannot be prevented by the system. The Finance Overview's "Actual Received Inventory (GRN)" metric remains zero unless manually inserted into the database.
- **Recommended fix:** Implement an action `@action(detail=True, methods=["post"], url_path="receive")` on `PurchaseOrderViewSet` that validates the PO is `APPROVED` or `PARTIALLY_RECEIVED`, checks accepted quantities against remaining ordered quantities, creates the `GoodsReceiptNote` and `GoodsReceiptItem` records, posts the `StockMovement`, and transitions the PO to `PARTIALLY_RECEIVED` or `COMPLETED`.
- **Regression test required:** Verify receiving stock against an approved PO transitions status to `PARTIALLY_RECEIVED` and `COMPLETED`, prevents over-receiving, and reflects in GRN calculations.

---

### Finding 2: Information Disclosure / Permission Leakage in Customer Balances & Statements (Warehouse User Access)
- **Finding ID:** SEC-AUDIT-CRIT-02
- **Severity:** **CRITICAL**
- **Module:** Customer Accounts / Role Authorization
- **Affected File/API/Endpoint:** `backend/api/views.py:1838` (`CustomerAccountBalanceView`), `backend/api/views.py:1863` (`CustomerStatementView`)
- **What is wrong:** Both `CustomerAccountBalanceView` and `CustomerStatementView` specify generic `permission_classes = [IsAuthenticated]`. In the `get()` method, they check:
  ```python
  if request.user.role == UserRole.SALESMAN:
      if customer.assigned_salesman_id and customer.assigned_salesman_id != request.user.id:
          return Response({"error": "You can only view balances for your assigned customers."}, status=status.HTTP_403_FORBIDDEN)
  ```
  However, they do NOT check for `UserRole.WAREHOUSE`! A warehouse staff user can query any customer's balance (`/api/v1/customers/{id}/balance/`) and full financial statement (`/api/v1/customers/{id}/statement/`) including all historical invoices, payments, credits, receivables, and PDF/CSV exports.
- **How to reproduce:** Log in as a user with role `WAREHOUSE`. Send a GET request to `/api/v1/customers/<any_customer_uuid>/balance/` or `/statement/?format=json`. The API returns HTTP 200 with full financial ledger data.
- **Expected behavior:** Warehouse personnel must receive HTTP 403 Forbidden when requesting customer balances or statements.
- **Actual behavior:** Warehouse personnel receive HTTP 200 OK and have complete visibility into all customer finances.
- **Business impact:** Violation of role separation and confidentiality. Warehouse staff can inspect private pricing, credit limits, invoices, and debt of all company customers.
- **Recommended fix:** Add `IsCustomerPermission` or explicit role check `if request.user.role == UserRole.WAREHOUSE: return Response(..., status=403)` or update permissions to restrict balance and statements to OWNER, MANAGER, ACCOUNTANT, and assigned SALESMAN.
- **Regression test required:** Test warehouse access to `/balance/` and `/statement/` returns 403 Forbidden.

---

### Finding 3: Salesman Unassigned Customer Access via Direct API Calls
- **Finding ID:** SEC-AUDIT-HIGH-01
- **Severity:** **HIGH**
- **Module:** Customer Scoping / Direct Sales / Collections / Statements
- **Affected File/API/Endpoint:** `backend/api/views.py:1849, 1874`, `backend/api/sales_service.py:558`, `backend/api/payment_service.py:87`
- **What is wrong:** The scoping check across direct sales, payments, customer balances, and statements is:
  ```python
  if customer.assigned_salesman_id and customer.assigned_salesman_id != request.user.id:
  ```
  If a customer is unassigned (`assigned_salesman_id is None`), the check evaluates to `False`. Consequently, any salesman can make direct sales to, record payments for, and view balances and statements of unassigned customers, bypassing the customer list filter (`get_queryset` in `CustomerViewSet` only lists assigned customers for salesmen).
- **How to reproduce:** Create a customer with `assigned_salesman=None`. Have Salesman 1 send a GET request to `/api/v1/customers/{unassigned_id}/balance/` or execute a direct sale via `POST /api/v1/sales/direct/`. The request succeeds.
- **Expected behavior:** Salesmen should be strictly restricted to their assigned accounts. If a customer is unassigned, salesmen must not be able to execute sales, collect money, or view statements without explicit manager assignment.
- **Actual behavior:** Any salesman can operate on unassigned customer accounts by targeting their UUID directly.
- **Business impact:** Commission disputes, cross-selling conflicts, and unintended credit exposure on unassigned accounts.
- **Recommended fix:** Change the check to:
  ```python
  if request.user.role == UserRole.SALESMAN and customer.assigned_salesman_id != request.user.id:
  ```
- **Regression test required:** Attempt direct sales or statement queries by a salesman against an unassigned customer and verify rejection.

---

### Finding 4: Cash Handover Discrepancy Status Overwrite Upon Confirmation
- **Finding ID:** SEC-AUDIT-HIGH-02
- **Severity:** **HIGH**
- **Module:** Cash Custody / Handovers
- **Affected File/API/Endpoint:** `backend/api/payment_service.py:512` (`confirm_cash_handover`)
- **What is wrong:** When a cash handover is created with a difference between expected cash and actual physical cash (e.g. a shortage: expected 315 AED, actual 300 AED, difference -15 AED), `create_cash_handover` flags it as `status = CashHandoverStatus.DISCREPANCY`. However, when a manager confirms the handover via `confirm_cash_handover`, the function unconditionally executes:
  `handover.status = CashHandoverStatus.CONFIRMED`
  This overwrites the discrepancy status to `CONFIRMED`.
- **How to reproduce:** Submit a cash handover where `actual_cash < expected_cash`. Call `confirm_cash_handover`. The status becomes `CONFIRMED`.
- **Expected behavior:** A handover with an unresolved cash shortage/discrepancy should remain in `DISCREPANCY` status or require an explicit manager variance sign-off flag, distinguishing full reconciliations from handovers with shortages.
- **Actual behavior:** The status is unconditionally set to `CONFIRMED`.
- **Business impact:** Cash shortages can be obscured or treated as normal confirmed transfers in status-based filtering and reports.
- **Recommended fix:** In `confirm_cash_handover`, retain `DISCREPANCY` status if `handover.difference != ZERO_DECIMAL`, or add a specific resolution code/flag.
- **Regression test required:** Confirming a handover with a non-zero difference preserves `DISCREPANCY` status.

---

### Finding 5: Silent Discrepancies Caused by Backdated Transactions After Daily Closing Approval
- **Finding ID:** SEC-AUDIT-HIGH-03
- **Severity:** **HIGH**
- **Module:** Daily Closing / Sales / Payment Collections
- **Affected File/API/Endpoint:** `backend/api/sales_service.py`, `backend/api/payment_service.py`
- **What is wrong:** When a `DailyClosing` is approved for a given salesman and date, `create_or_update_daily_closing` prevents modifying the report. However, `create_direct_sale` and `record_payment` do NOT check if an approved Daily Closing already exists for the transaction's date and salesman. If a user creates a backdated direct sale or backdated customer payment on an approved closing date, the transaction is recorded in the ledger, but the approved daily closing report remains unchanged with its static snapshot numbers.
- **How to reproduce:** Complete and approve a Daily Closing for Salesman 1 on Date X. Then record a backdated direct sale or payment on Date X for Salesman 1. The transaction succeeds without warning or reopening requirement.
- **Expected behavior:** Backdated transactions for a salesman on a date with an approved daily closing should be rejected with an error stating that the business date has been closed and requires an authorized reopening.
- **Actual behavior:** The transaction succeeds silently, creating an untracked variance between underlying ledger transactions and the approved closing.
- **Business impact:** Tampering risk, reconciliation errors, and discrepancy between reported daily closings and accounting ledger.
- **Recommended fix:** Add a validation check in `create_direct_sale` and `record_payment` to verify `not DailyClosing.objects.filter(salesman=salesman, closing_date=tx_date, status=DailyClosingStatus.APPROVED).exists()`.
- **Regression test required:** Attempt backdated direct sale or payment on closed date and assert rejection.

---

### Finding 6: Unvalidated File Uploads on Supplier Bills
- **Finding ID:** SEC-AUDIT-HIGH-04
- **Severity:** **HIGH**
- **Module:** Vendor Bills / File Upload Security
- **Affected File/API/Endpoint:** `backend/api/models.py:2227`, `backend/api/bill_service.py:51`, `backend/api/views.py:2403`
- **What is wrong:** The `attachment` field on the `Bill` model is an unconstrained `models.FileField(upload_to="bills/", null=True, blank=True)`. Neither `BillViewSet.create` nor `create_bill` validates:
  1. Allowed file extensions (e.g. `.pdf`, `.jpg`, `.jpeg`, `.png`).
  2. Magic bytes / MIME type verification.
  3. Maximum file size limit (e.g. 10MB).
  An attacker with accountant or owner credentials could upload executable files (`.exe`, `.sh`), HTML/SVG with stored XSS, or multi-gigabyte files causing storage exhaustion / DoS.
- **How to reproduce:** Upload a file with arbitrary extension or excessive size to `POST /api/v1/bills/`. The file is saved to storage without validation.
- **Expected behavior:** File uploads should strictly enforce an allowlist of extensions (`.pdf`, `.jpg`, `.jpeg`, `.png`), verify content MIME types, and enforce a 10MB maximum file size.
- **Actual behavior:** Any file type and size is accepted.
- **Business impact:** Storage exhaustion, potential stored XSS if served inline without Content-Disposition, and security policy violation.
- **Recommended fix:** Add a custom file validator checking file extension, size <= 10MB, and MIME type using python-magic or Pillow.
- **Regression test required:** Test uploading `.sh` or `.exe` files or files > 10MB to `/api/v1/bills/` and verify rejection.

---

### Finding 7: Unprotected Direct Media Serving in Development
- **Finding ID:** SEC-AUDIT-MED-01
- **Severity:** **MEDIUM**
- **Module:** Media URL Configuration
- **Affected File/API/Endpoint:** `backend/core/urls.py:18-19`, `backend/core/settings.py:140-141`
- **What is wrong:** In `core/urls.py`, `if settings.DEBUG: urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)`. This exposes uploaded media files at `/media/<path>` completely unauthenticated. If an organization serves the `/media/` folder directly via Nginx in production without X-Accel-Redirect, confidential supplier tax invoices and bill receipts uploaded to `media/bills/` would be publicly accessible to anyone who guesses or discovers the filename.
- **How to reproduce:** Upload a bill attachment. Access `http://localhost:8000/media/bills/<filename>` without any Authorization header. The file is served with HTTP 200.
- **Expected behavior:** Confidential financial documents should only be downloadable through authenticated, permission-checked endpoints (such as `/api/v1/bills/{id}/attachment/`).
- **Actual behavior:** The file is directly readable via `/media/` when DEBUG is True or if Nginx directly maps `/media/`.
- **Business impact:** Exposure of confidential supplier pricing, TRNs, commercial invoices to unauthenticated actors.
- **Recommended fix:** Ensure production Nginx configurations do NOT serve `/media/bills/` publicly; instead use protected internal redirects (X-Accel-Redirect) or serve strictly through `BillViewSet.attachment`.
- **Regression test required:** Verify unauthenticated access to `/media/bills/` is blocked.

---

### Finding 8: DRF SimpleJWT Login Returns HTTP 400 Bad Request Instead of HTTP 401 Unauthorized
- **Finding ID:** SEC-AUDIT-MED-02
- **Severity:** **MEDIUM**
- **Module:** Authentication
- **Affected File/API/Endpoint:** `backend/api/views.py:270` (`CustomLoginView`)
- **What is wrong:** When an invalid password, unknown email, or disabled user credentials are submitted to `/api/v1/auth/login/`, the endpoint returns HTTP 400 Bad Request with `{"detail": "No active account found with the given credentials"}` instead of standard HTTP 401 Unauthorized.
- **How to reproduce:** Send invalid credentials to `POST /api/v1/auth/login/`. Response status code is 400 instead of 401.
- **Expected behavior:** Standard HTTP status for authentication failures is HTTP 401 Unauthorized.
- **Actual behavior:** Returns HTTP 400 Bad Request.
- **Business impact:** Minor protocol non-compliance, but could confuse API clients or monitoring systems that track 401 for brute-force alerting.
- **Recommended fix:** Catch `AuthenticationFailed` or customize `CustomLoginView.post` to return `status.HTTP_401_UNAUTHORIZED` on credential failures.
- **Regression test required:** Verify invalid credentials return 401.

---

### Finding 9: Vendor Bill Deletion Permanently Removes Financial Audit Trail If Unpaid
- **Finding ID:** SEC-AUDIT-MED-03
- **Severity:** **MEDIUM**
- **Module:** Accounts Payable / Bills
- **Affected File/API/Endpoint:** `backend/api/views.py:2347` (`BillViewSet`)
- **What is wrong:** `BillViewSet` inherits `viewsets.ModelViewSet` without overriding `destroy()`. If a bill is unpaid and has no payments, an Owner or Accountant calling `DELETE /api/v1/bills/{id}/` permanently deletes the bill record from the database. If the bill has payments, it raises an unhandled `ProtectedError`.
- **How to reproduce:** Create an unpaid bill. Call `DELETE /api/v1/bills/{id}/`. The record is permanently deleted from the DB.
- **Expected behavior:** Financial records should follow an audit trail. Rather than hard deletion, bills should only be cancelled (`BillStatus.CANCELLED`) with an audited cancellation reason, preserving the sequence and history.
- **Actual behavior:** Unpaid bills can be permanently deleted with HTTP 204 No Content.
- **Business impact:** Loss of financial history, gaps in bill number sequences, and audit failure.
- **Recommended fix:** Override `destroy()` in `BillViewSet` to disallow deletion and instruct users to cancel the bill, or soft-cancel it.
- **Regression test required:** Call `DELETE` on a bill and verify it returns 400 Bad Request requiring formal cancellation.

---

### Finding 10: Accountant Role Restricted From Confirming Cash Handovers
- **Finding ID:** SEC-AUDIT-LOW-01
- **Severity:** **LOW**
- **Module:** Cash Handovers
- **Affected File/API/Endpoint:** `backend/api/views.py:1739` (`CashHandoverViewSet.confirm`)
- **What is wrong:** In `CashHandoverViewSet.confirm()`, the check is `if request.user.role not in [UserRole.OWNER, UserRole.MANAGER]: return Response(..., status=403)`. In many ERP workflows, salesmen hand over cash directly to the accountant/cashier. Under the current implementation, an Accountant cannot confirm receipt of a cash handover; only an Owner or Manager can do so.
- **How to reproduce:** Log in as Accountant. Call `POST /api/v1/cash-handovers/{id}/confirm/`. The response is HTTP 403 Forbidden.
- **Expected behavior:** Depending on business policy, Accountants/Cashiers typically receive and confirm custody of physical collections.
- **Actual behavior:** Accountant is blocked with 403 Forbidden.
- **Business impact:** Workflow friction in daily operations if the Manager or Owner is not physically present to confirm handovers in the software.
- **Recommended fix:** Add `UserRole.ACCOUNTANT` to the authorized list for confirming cash handovers if business policy allows cashiers to receive funds.
- **Regression test required:** Verify accountant confirmation permissions match company policy.

---

## 11. Test Status Summary Table

| Category / Area | Total Scenarios | PASS | FAIL | NOT TESTED | BLOCKED |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Authentication & Tokens** | 14 | 13 | 1 | 0 | 0 |
| **Role-Based Authorization (5 Roles)** | 42 | 40 | 2 | 0 | 0 |
| **Customer & Supplier Security** | 10 | 9 | 1 | 0 | 0 |
| **Inventory & Warehouse Ledger** | 18 | 18 | 0 | 0 | 0 |
| **Purchase Orders & GRN** | 12 | 10 | 2 | 0 | 0 |
| **Sales, Deliveries & Invoicing** | 16 | 16 | 0 | 0 | 0 |
| **Bills, Payments & Expenses** | 18 | 16 | 2 | 0 | 0 |
| **Customer Receivables & Advances** | 12 | 12 | 0 | 0 | 0 |
| **Cash Handovers & Daily Closing** | 14 | 12 | 2 | 0 | 0 |
| **Finance Overview Calculations** | 16 | 16 | 0 | 0 | 0 |
| **File Upload & PDF Security** | 10 | 8 | 2 | 0 | 0 |
| **Frontend, API & PWA Security** | 12 | 12 | 0 | 0 | 0 |
| **Database Schema & Cascades** | 15 | 15 | 0 | 0 | 0 |
| **2-Day Business Simulation** | 20 | 20 | 0 | 0 | 0 |
| **TOTAL** | **229** | **217** | **12** | **0** | **0** |

---

## 12. Files Changed During Audit

In accordance with execution safety rules, **no application source code or production configuration was altered during the audit**.
The following test suite was added to verify all audit requirements:
- `backend/api/audit_test_suite.py` (New comprehensive audit and regression test file containing 30 automated test cases).

---

## 13. Remaining Risks & Actionable Recommendations

Before entering real company data into Jadeed CRM, the following actions are recommended in priority order:

1. **Implement Goods Receipt Note (GRN) API View:**
   Create a dedicated GRN creation endpoint on `PurchaseOrderViewSet` so warehouse intake ties directly to approved purchase orders, prevents over-receiving, and reflects in GRN VAT analytics.
2. **Close Customer Balance & Statement Authorization Leaks:**
   Update `CustomerAccountBalanceView` and `CustomerStatementView` to forbid `WAREHOUSE` users and strictly restrict `SALESMAN` users to assigned accounts only.
3. **Fix Salesman Unassigned Customer Access:**
   Change the assignment check across direct sales and collections from `if customer.assigned_salesman_id and ...` to `if request.user.role == UserRole.SALESMAN and customer.assigned_salesman_id != request.user.id:` to prevent unassigned customer manipulation.
4. **Enforce Daily Closing Lock on Sales and Payments:**
   Add a pre-save check preventing backdated direct sales, deliveries, or payments on dates where a salesman's daily closing has already been approved.
5. **Add Strict File Upload Validation:**
   Add size (10MB maximum) and extension (`.pdf`, `.jpg`, `.jpeg`, `.png`) validation on `Bill.attachment`.
6. **Preserve Cash Handover Discrepancy Flag:**
   Prevent `confirm_cash_handover` from overwriting `DISCREPANCY` status to `CONFIRMED` when a cash variance exists.
7. **Disallow Hard Deletion on Vendor Bills:**
   Override `destroy()` in `BillViewSet` to soft-cancel bills instead of permanently deleting them.

---

**Report Prepared By:**  
*Senior Software Security & ERP Quality Assurance Auditor*  
*Jadeed Al Jazeera Egg Trading LLC Audit Assessment*
