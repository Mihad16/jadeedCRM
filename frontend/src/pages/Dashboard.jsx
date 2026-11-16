/**
 * Role-Aware Dashboard page for Jadeed Al Jazeera Egg Trading LLC CRM.
 *
 * Shows:
 *  - Personalised greeting with current user name and role badge
 *  - Backend health-check status badge (live API call)
 *  - Role-specific KPI metrics and summary cards
 *  - Role-tailored quick action tiles
 *  - Live system information
 */
import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import {
  Egg,
  Users,
  ShoppingCart,
  TrendingUp,
  Warehouse,
  AlertCircle,
  CheckCircle2,
  Loader2,
  ArrowRight,
  Package,
  CreditCard,
  Shield,
  Truck,
  Receipt,
  UserCheck,
} from 'lucide-react'
import { fetchHealth } from '../api/health'
import { inventoryApi } from '../api/inventory'
import { financeApi } from '../api/finance'
import { useAuth } from '../context/AuthContext'
import SalesmanDashboard from './SalesmanDashboard'

// ---------------------------------------------------------------------------
// Sub-components
// ---------------------------------------------------------------------------
function StatCard({ icon: Icon, label, value, sub, accent = 'green' }) {
  const accents = {
    green: 'bg-green-50 text-green-600',
    blue: 'bg-blue-50 text-blue-600',
    amber: 'bg-amber-50 text-amber-600',
    purple: 'bg-purple-50 text-purple-600',
    teal: 'bg-teal-50 text-teal-600',
    slate: 'bg-slate-100 text-slate-600',
  }
  return (
    <div className="flex items-center gap-4 bg-white rounded-xl border border-slate-100 p-5 shadow-sm">
      <div className={`flex items-center justify-center w-11 h-11 rounded-lg shrink-0 ${accents[accent]}`}>
        <Icon size={20} />
      </div>
      <div className="min-w-0">
        <p className="text-xs text-slate-500 font-medium truncate">{label}</p>
        <p className="text-xl font-bold text-slate-800 leading-tight">{value}</p>
        {sub && <p className="text-xs text-slate-400 mt-0.5">{sub}</p>}
      </div>
    </div>
  )
}

function QuickAction({ icon: Icon, label, description, to }) {
  return (
    <Link
      to={to}
      className="group flex items-center gap-4 bg-white rounded-xl border border-slate-100 p-4 shadow-sm hover:border-green-200 hover:shadow-md transition-all"
    >
      <div className="flex items-center justify-center w-10 h-10 rounded-lg bg-green-50 text-green-600 shrink-0">
        <Icon size={18} />
      </div>
      <div className="flex-1 min-w-0">
        <p className="text-sm font-semibold text-slate-700 group-hover:text-green-700 transition-colors">
          {label}
        </p>
        <p className="text-xs text-slate-400 truncate">{description}</p>
      </div>
      <ArrowRight size={16} className="text-slate-300 group-hover:text-green-500 shrink-0 transition-colors" />
    </Link>
  )
}

function HealthBadge({ health, loading, error }) {
  if (loading) {
    return (
      <span className="inline-flex items-center gap-1.5 text-xs text-slate-500 bg-slate-50 px-2.5 py-1 rounded-full border border-slate-200">
        <Loader2 size={12} className="animate-spin" />
        Checking backend…
      </span>
    )
  }
  if (error || !health) {
    return (
      <span className="inline-flex items-center gap-1.5 text-xs text-red-600 bg-red-50 px-2.5 py-1 rounded-full border border-red-200">
        <AlertCircle size={12} />
        Backend unreachable
      </span>
    )
  }
  const isOk = health.status === 'ok'
  return (
    <span
      className={`inline-flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-full border ${
        isOk ? 'text-green-700 bg-green-50 border-green-200' : 'text-amber-700 bg-amber-50 border-amber-200'
      }`}
    >
      <CheckCircle2 size={12} />
      Backend {isOk ? 'connected' : 'degraded'} · Django {health.django_version} · JWT RBAC
    </span>
  )
}

const ROLE_BADGES = {
  OWNER: 'bg-emerald-50 text-emerald-800 border-emerald-300',
  MANAGER: 'bg-blue-50 text-blue-800 border-blue-300',
  SALESMAN: 'bg-amber-50 text-amber-800 border-amber-300',
  WAREHOUSE: 'bg-purple-50 text-purple-800 border-purple-300',
  ACCOUNTANT: 'bg-teal-50 text-teal-800 border-teal-300',
}

// ---------------------------------------------------------------------------
// Main Dashboard
// ---------------------------------------------------------------------------
export default function Dashboard() {
  const { user, isOwner, isManager, isSalesman, isWarehouse, isAccountant } = useAuth()
  const [health, setHealth] = useState(null)
  const [healthLoading, setHealthLoading] = useState(true)
  const [healthError, setHealthError] = useState(false)
  const [invSummary, setInvSummary] = useState(null)
  const [finOverview, setFinOverview] = useState(null)

  useEffect(() => {
    if (isSalesman) return // SalesmanDashboard handles its own data fetching

    fetchHealth()
      .then((res) => setHealth(res.data))
      .catch(() => setHealthError(true))
      .finally(() => setHealthLoading(false))

    inventoryApi.getInventorySummary()
      .then(setInvSummary)
      .catch(() => {})

    if (isOwner || isManager || isAccountant) {
      financeApi.getFinanceOverview({ period: 'this_month' })
        .then(setFinOverview)
        .catch(() => {})
    }
  }, [isSalesman, isOwner, isManager, isAccountant])

  // Dedicated mobile-first dashboard for Salesmen
  if (isSalesman) {
    return <SalesmanDashboard />
  }

  const roleName = user?.role_display || user?.role || 'Staff Member'
  const roleBadgeStyle = ROLE_BADGES[user?.role] || 'bg-slate-50 text-slate-800 border-slate-300'

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      {/* Page header with User Welcome & Live Health Status */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 bg-white p-5 rounded-2xl border border-slate-100 shadow-sm">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <h2 className="text-xl font-bold text-slate-900">
              Welcome back, {user?.first_name || 'Team Member'} 👋
            </h2>
            <span
              className={`inline-flex items-center gap-1 text-[11px] font-bold uppercase tracking-wider px-2.5 py-0.5 rounded-full border ${roleBadgeStyle}`}
            >
              <Shield size={11} />
              {roleName}
            </span>
          </div>
          <p className="text-xs text-slate-500">
            {isOwner && 'Full administrative and financial oversight for Jadeed Al Jazeera Egg Trading LLC.'}
            {isManager && 'Operations management, salesman supervision, and warehouse monitoring.'}
            {isSalesman && 'Assigned sales route, van stock inventory, and customer deliveries.'}
            {isWarehouse && 'Egg warehouse inventory, intake shipments, and stock allocation.'}
            {isAccountant && 'Invoicing, daily cash handovers, expense auditing, and customer ledgers.'}
          </p>
        </div>
        <HealthBadge health={health} loading={healthLoading} error={healthError} />
      </div>

      {/* Role-Specific Metrics / Overview Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {(isOwner || isManager) && (
          <>
            <StatCard
              icon={Egg}
              label="Total Eggs in Warehouse"
              value={invSummary ? `${invSummary.total_warehouse_stock_eggs.toLocaleString()}` : '—'}
              sub={invSummary ? `${invSummary.total_sellable_cartons} Cartons available` : 'Loading ledger…'}
              accent="green"
            />
            <StatCard
              icon={Truck}
              label="Van Stock on Hand"
              value={invSummary ? `${invSummary.total_salesman_stock_eggs.toLocaleString()}` : '—'}
              sub="Distributed with salesmen"
              accent="blue"
            />
            <StatCard
              icon={Shield}
              label="Damaged / Quarantine"
              value={invSummary ? `${invSummary.total_damaged_stock_eggs.toLocaleString()}` : '—'}
              sub="Excluded from sellable stock"
              accent="amber"
            />
            <StatCard
              icon={TrendingUp}
              label="Revenue This Month"
              value={finOverview ? `AED ${Number(finOverview.sales?.net_sales || 0).toLocaleString('en-AE', { minimumFractionDigits: 2 })}` : '—'}
              sub="Net revenue excluding VAT"
              accent="green"
            />
          </>
        )}

        {isSalesman && (
          <>
            <StatCard
              icon={Package}
              label="Van Stock on Hand"
              value={invSummary ? `${invSummary.total_salesman_stock_eggs.toLocaleString()} Eggs` : '— Trays'}
              sub="Assigned van stock"
              accent="amber"
            />
            <StatCard
              icon={ShoppingCart}
              label="My Open Orders"
              value="—"
              sub="Pending deliveries"
              accent="blue"
            />
            <StatCard
              icon={Truck}
              label="Today's Deliveries"
              value="— Stops"
              sub="Scheduled routes"
              accent="green"
            />
            <StatCard
              icon={Receipt}
              label="Direct Sales Today"
              value="AED —"
              sub="Walk-in transactions"
              accent="slate"
            />
          </>
        )}

        {isWarehouse && (
          <>
            <StatCard
              icon={Warehouse}
              label="Warehouse Physical Stock"
              value={invSummary ? `${invSummary.total_warehouse_stock_eggs.toLocaleString()} Eggs` : '— Trays'}
              sub="Central Depot balance"
              accent="purple"
            />
            <StatCard
              icon={Egg}
              label="Product Catalog"
              value={invSummary ? `${invSummary.product_summaries.length} Products` : '—'}
              sub="Active egg grades"
              accent="green"
            />
            <StatCard
              icon={Package}
              label="Salesman Dispatches"
              value={invSummary ? `${invSummary.total_salesman_stock_eggs.toLocaleString()} Eggs` : '—'}
              sub="Van stock on road"
              accent="amber"
            />
            <StatCard
              icon={Truck}
              label="Damaged Quarantine"
              value={invSummary ? `${invSummary.total_damaged_stock_eggs.toLocaleString()} Eggs` : '0'}
              sub="Breakage write-offs"
              accent="blue"
            />
          </>
        )}

        {isAccountant && (
          <>
            <StatCard
              icon={TrendingUp}
              label="Revenue (This Month)"
              value={finOverview ? `AED ${Number(finOverview.sales?.net_sales || 0).toLocaleString('en-AE', { minimumFractionDigits: 2 })}` : '—'}
              sub={`${finOverview?.sales?.invoices_count || 0} commercial invoices`}
              accent="green"
            />
            <StatCard
              icon={Receipt}
              label="Operating Expenses"
              value={finOverview ? `AED ${Number(finOverview.operating_expenses?.total || 0).toLocaleString('en-AE', { minimumFractionDigits: 2 })}` : '—'}
              sub="Approved this month"
              accent="amber"
            />
            <StatCard
              icon={Users}
              label="Customer Receivables"
              value={finOverview ? `AED ${Number(finOverview.receivables?.net_receivables || 0).toLocaleString('en-AE', { minimumFractionDigits: 2 })}` : '—'}
              sub="Net outstanding balance"
              accent="blue"
            />
            <StatCard
              icon={CreditCard}
              label="Cash Custody"
              value={finOverview ? `AED ${Number(finOverview.cash_balance?.operating_cash_balance || 0).toLocaleString('en-AE', { minimumFractionDigits: 2 })}` : '—'}
              sub={`Transit: AED ${Number(finOverview?.cash_balance?.route_cash_in_transit || 0).toLocaleString('en-AE', { minimumFractionDigits: 2 })}`}
              accent="teal"
            />
          </>
        )}
      </div>

      {/* Role-Tailored Quick Actions */}
      <section>
        <h3 className="text-sm font-semibold text-slate-700 mb-3">
          {roleName} Workspace Shortcuts
        </h3>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          {(isOwner || isManager) && (
            <>
              <QuickAction
                icon={Users}
                label="Customer Directory"
                description="Manage customers, credit limits & salesmen"
                to="/customers"
              />
              <QuickAction
                icon={Egg}
                label="Product & Pricing"
                description="Manage egg grades, packaging & prices"
                to="/products"
              />
              <QuickAction
                icon={Truck}
                label="Supplier Registry"
                description="Manage egg farms & suppliers"
                to="/suppliers"
              />
              <QuickAction
                icon={UserCheck}
                label="Staff Management"
                description="Manage users, roles and passwords"
                to="/users"
              />
              <QuickAction
                icon={ShoppingCart}
                label="Sales Orders"
                description="Review customer sales orders"
                to="/orders"
              />
              <QuickAction
                icon={Warehouse}
                label="Warehouse Inventory"
                description="View egg inventory levels"
                to="/warehouse"
              />
            </>
          )}

          {isSalesman && (
            <>
              <QuickAction
                icon={ShoppingCart}
                label="New Sales Order"
                description="Book an order for a customer"
                to="/orders"
              />
              <QuickAction
                icon={Receipt}
                label="Direct OTC Sale"
                description="Record a cash or instant sale"
                to="/direct-sales"
              />
              <QuickAction
                icon={Package}
                label="Check My Stock"
                description="View on-hand egg crates in van"
                to="/salesman-stock"
              />
              <QuickAction
                icon={Truck}
                label="My Deliveries"
                description="Order delivery confirmation"
                to="/deliveries"
              />
              <QuickAction
                icon={Users}
                label="Customer Contacts"
                description="View customer addresses & phone"
                to="/customers"
              />
            </>
          )}

          {isWarehouse && (
            <>
              <QuickAction
                icon={Warehouse}
                label="Warehouse Stock"
                description="Log movements & physical counts"
                to="/warehouse"
              />
              <QuickAction
                icon={Egg}
                label="Egg Product Grades"
                description="View tray & carton units"
                to="/products"
              />
              <QuickAction
                icon={Truck}
                label="Deliveries Dispatch"
                description="Verify outgoing vehicle stock"
                to="/deliveries"
              />
            </>
          )}

          {isAccountant && (
            <>
              <QuickAction
                icon={TrendingUp}
                label="Finance Overview"
                description="Live financial dashboard & KPIs"
                to="/finance"
              />
              <QuickAction
                icon={CreditCard}
                label="Customer Invoices"
                description="Issue and track tax invoices"
                to="/invoices"
              />
              <QuickAction
                icon={Receipt}
                label="Log Payments"
                description="Record cash, bank transfer or cheque"
                to="/payments"
              />
              <QuickAction
                icon={Receipt}
                label="Operating Expenses"
                description="Record daily receipts & fuel"
                to="/expenses"
              />
              <QuickAction
                icon={TrendingUp}
                label="Financial Reports"
                description="Audit daily sales & closing"
                to="/reports"
              />
              <QuickAction
                icon={Users}
                label="Customer Balances"
                description="Ledger statements and credit limits"
                to="/customers"
              />
            </>
          )}
        </div>
      </section>

      {/* System information panel (Day 1 feature preserved) */}
      {health && (
        <section>
          <h3 className="text-sm font-semibold text-slate-700 mb-3">System Information</h3>
          <div className="bg-white rounded-xl border border-slate-100 shadow-sm overflow-hidden">
            <table className="w-full text-xs">
              <tbody>
                {[
                  ['Project', health.project],
                  ['Django version', health.django_version],
                  ['Database engine', health.database.engine],
                  ['Database connected', health.database.connected ? '✅ Yes' : '❌ No'],
                  ['Server timezone', health.timezone],
                  ['Debug mode', health.debug ? '⚠️ Enabled' : '✅ Disabled'],
                  ['Current Role', `${user?.role_display || user?.role} (${user?.email})`],
                  ['Server timestamp (UTC)', health.timestamp_utc],
                ].map(([key, val]) => (
                  <tr key={key} className="border-b border-slate-50 last:border-0">
                    <td className="px-4 py-2.5 font-medium text-slate-500 w-48">{key}</td>
                    <td className="px-4 py-2.5 text-slate-700 font-mono">{val}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* Day 2 Architecture Summary */}
      <div className="rounded-xl border border-green-200 bg-green-50/50 p-5 flex items-start gap-4">
        <div className="w-9 h-9 rounded-lg bg-green-600 text-white flex items-center justify-center shrink-0">
          <Shield size={18} />
        </div>
        <div>
          <h4 className="text-sm font-bold text-green-900">
            Day 2 — Role-Based Access Control Active
          </h4>
          <p className="text-xs text-green-800 mt-0.5 leading-relaxed">
            All API endpoints are guarded with custom Django permission classes and SimpleJWT token verification. Passwords use PBKDF2 cryptographic hashing. Only authorized roles can access privileged features.
          </p>
        </div>
      </div>
    </div>
  )
}
