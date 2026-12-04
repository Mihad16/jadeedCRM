/**
 * Comprehensive Finance Overview Dashboard — Jadeed Al Jazeera CRM.
 *
 * Dedicated executive financial dashboard for ACCOUNTANT, OWNER, and MANAGER.
 * Provides all 14 core financial metrics:
 *   1. Total Sales (Gross Sales, Discounts, Net Sales Revenue, Output VAT)
 *   2. Total Actual Purchase Costs (Posted GRN intake)
 *   3. Total Operating Expenses (Categorized approved expenditures)
 *   4. Gross Profit & Margin % (Net Sales - COGS)
 *   5. Net Profit & Margin % (Gross Profit - Operating Expenses)
 *   6. Output VAT (5% UAE VAT on sales)
 *   7. Eligible Input VAT (5% UAE VAT on received stock)
 *   8. Estimated Net VAT Payable to UAE FTA
 *   9. Total Customer Collections (Cash, POS Card, Bank Wire)
 *   10. Total Supplier Payments (clearly flagged as unavailable)
 *   11. Customer Outstanding Balances (Accounts Receivable & Unallocated Credits)
 *   12. Supplier Outstanding Balances (clearly flagged as unavailable)
 *   13. Operating Cash Balance (custody tracking, route cash in-transit)
 *   14. Operating Bank Balance (net bank & card transactions)
 */
import { useState, useEffect, useCallback } from 'react'
import { Link } from 'react-router-dom'
import {
  TrendingUp,
  DollarSign,
  CreditCard,
  Receipt,
  AlertCircle,
  RefreshCw,
  FileSpreadsheet,
  FileText,
  ChevronDown,
  ChevronUp,
  Wallet,
  Building2,
  Info,
} from 'lucide-react'
import { financeApi } from '../api/finance'
import { salesApi } from '../api/sales'

// Helper currency formatter
function formatAED(val) {
  if (val === null || val === undefined) return '—'
  const num = Number(val)
  if (Number.isNaN(num)) return '—'
  return num.toLocaleString('en-AE', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

export default function FinanceOverviewPage() {
  const [period, setPeriod] = useState('this_month')
  const [customStart, setCustomStart] = useState('')
  const [customEnd, setCustomEnd] = useState('')
  const [data, setData] = useState(null)
  const [salesConfig, setSalesConfig] = useState(null)
  const [loading, setLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState('')
  const [showMethodology, setShowMethodology] = useState(false)
  const [showExpensesModal, setShowExpensesModal] = useState(false)

  const loadData = useCallback(async () => {
    setLoading(true)
    setErrorMessage('')
    try {
      const params = { period }
      if (period === 'custom') {
        if (customStart) params.start_date = customStart
        if (customEnd) params.end_date = customEnd
      }
      const [res, cfg] = await Promise.all([
        financeApi.getFinanceOverview(params),
        salesApi.getSalesConfig().catch(() => null),
      ])
      setData(res)
      if (cfg) setSalesConfig(cfg)
    } catch (err) {
      console.error(err)
      setErrorMessage(
        err.response?.data?.date ||
        err.response?.data?.detail ||
        'Failed to load Finance Overview. Please try again.'
      )
    } finally {
      setLoading(false)
    }
  }, [period, customStart, customEnd])

  useEffect(() => {
    loadData()
  }, [loadData])

  const sales = data?.sales || {}
  const purchases = data?.purchase_costs || {}
  const expenses = data?.operating_expenses || {}
  const profit = data?.profitability || {}
  const vat = data?.vat || {}
  const collections = data?.collections || {}
  const receivables = data?.receivables || {}
  const cash = data?.cash_balance || {}
  const bank = data?.bank_balance || {}
  const supplierPayments = data?.supplier_payments || {}
  const supplierOutstanding = data?.supplier_outstanding || {}
  const monthlyTrend = data?.monthly_trend || []
  const explanations = data?.explanations || {}

  const isNetProfitPositive = Number(profit.net_profit || 0) >= 0

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      {/* 1. Header & Controls */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 bg-white p-5 rounded-2xl border border-slate-200 shadow-sm">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-2xl font-bold text-slate-900">Finance Overview</h1>
            <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-bold uppercase tracking-wider ${
              data?.role_tier === 'OPERATIONAL' ? 'bg-blue-100 text-blue-800' : 'bg-emerald-100 text-emerald-800'
            }`}>
              {data?.role_tier === 'OPERATIONAL' ? 'Operations Manager View' : 'Accountant & Executive View'}
            </span>
          </div>
          <p className="text-sm text-slate-500 mt-1">
            {data?.notice || 'Complete audited financial overview: Accrual sales revenue, COGS gross profit, net profit, UAE VAT, collections, and cash/bank custody.'}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={loadData}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-3 py-2 border border-slate-300 rounded-lg text-sm font-medium text-slate-700 bg-white hover:bg-slate-50 shadow-sm transition-colors disabled:opacity-50"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>

          <Link
            to="/bills"
            className="inline-flex items-center gap-1.5 px-3 py-2 border border-slate-300 rounded-lg text-sm font-medium text-slate-700 bg-white hover:bg-slate-50 shadow-sm transition-colors"
          >
            <Receipt className="w-4 h-4 text-indigo-600" />
            Vendor Bills (AP)
          </Link>

          <Link
            to="/reports"
            className="inline-flex items-center gap-1.5 px-3 py-2 border border-slate-300 rounded-lg text-sm font-medium text-slate-700 bg-white hover:bg-slate-50 shadow-sm transition-colors"
          >
            <FileSpreadsheet className="w-4 h-4 text-emerald-600" />
            Financial Reports
          </Link>

          <Link
            to="/statement"
            className="inline-flex items-center gap-1.5 px-3 py-2 border border-slate-300 rounded-lg text-sm font-medium text-slate-700 bg-white hover:bg-slate-50 shadow-sm transition-colors"
          >
            <FileText className="w-4 h-4 text-blue-600" />
            Customer Statement
          </Link>
        </div>
      </div>

      {/* 2. Period Filter Selector */}
      <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-1.5">
          {[
            { key: 'today', label: 'Today' },
            { key: 'this_week', label: 'This Week' },
            { key: 'this_month', label: 'This Month' },
            { key: 'previous_month', label: 'Previous Month' },
            { key: 'this_year', label: 'This Year' },
            { key: 'custom', label: 'Custom Range' },
          ].map((btn) => (
            <button
              key={btn.key}
              onClick={() => setPeriod(btn.key)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold uppercase tracking-wider transition-colors ${
                period === btn.key
                  ? 'bg-emerald-600 text-white shadow-sm'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              {btn.label}
            </button>
          ))}
        </div>

        {period === 'custom' && (
          <div className="flex items-center gap-2 text-xs">
            <span className="text-slate-500 font-medium">From:</span>
            <input
              type="date"
              value={customStart}
              onChange={(e) => setCustomStart(e.target.value)}
              className="border border-slate-300 rounded-md px-2.5 py-1 text-slate-800 focus:outline-none focus:ring-1 focus:ring-emerald-500"
            />
            <span className="text-slate-500 font-medium">To:</span>
            <input
              type="date"
              value={customEnd}
              onChange={(e) => setCustomEnd(e.target.value)}
              className="border border-slate-300 rounded-md px-2.5 py-1 text-slate-800 focus:outline-none focus:ring-1 focus:ring-emerald-500"
            />
            <button
              onClick={loadData}
              className="px-3 py-1 bg-emerald-600 text-white font-medium rounded-md hover:bg-emerald-700"
            >
              Apply
            </button>
          </div>
        )}

        {data?.period && (
          <div className="text-xs text-slate-400 font-medium">
            Active Period: <span className="text-slate-700 font-semibold">{data.period.start_date}</span> to{' '}
            <span className="text-slate-700 font-semibold">{data.period.end_date}</span>
          </div>
        )}
      </div>

      {/* Error alert */}
      {errorMessage && (
        <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-700 flex items-start gap-3">
          <AlertCircle className="w-5 h-5 flex-shrink-0 mt-0.5" />
          <div className="text-sm font-medium">{errorMessage}</div>
        </div>
      )}

      {/* 3. Primary Financial KPIs (4 Cards) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Net Sales Revenue */}
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-2">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-semibold uppercase tracking-wider">1. Total Sales (Net Revenue)</span>
            <div className="w-8 h-8 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center">
              <TrendingUp size={18} />
            </div>
          </div>
          <p className="text-2xl font-bold text-slate-900">AED {formatAED(sales.net_sales)}</p>
          <div className="text-xs text-slate-500 space-y-0.5 pt-1 border-t border-slate-100">
            <div className="flex justify-between">
              <span>Gross Invoiced:</span>
              <span className="font-semibold text-slate-700">AED {formatAED(sales.total_invoiced)}</span>
            </div>
            <div className="flex justify-between">
              <span>Discounts Granted:</span>
              <span className="text-slate-600">AED {formatAED(sales.discount_amount)}</span>
            </div>
            <div className="flex justify-between">
              <span>Issued Invoices:</span>
              <span className="text-slate-600">{sales.invoices_count || 0} bills</span>
            </div>
            <div className="flex justify-between">
              <span>Cash / Credit Split:</span>
              <span className="text-slate-600">
                {sales.cash_invoices_count || 0} Cash / {sales.credit_invoices_count || 0} Credit
              </span>
            </div>
          </div>
        </div>

        {/* Gross Profit */}
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-2">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-semibold uppercase tracking-wider">4. Gross Profit</span>
            <div className="w-8 h-8 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center">
              <DollarSign size={18} />
            </div>
          </div>
          <div className="flex items-baseline gap-2">
            <p className="text-2xl font-bold text-slate-900">AED {formatAED(profit.gross_profit)}</p>
            <span className="inline-flex items-center px-1.5 py-0.5 rounded text-[11px] font-bold bg-blue-100 text-blue-800">
              {profit.gross_profit_margin_pct || 0}% Margin
            </span>
          </div>
          <div className="text-xs text-slate-500 space-y-0.5 pt-1 border-t border-slate-100">
            <div className="flex justify-between">
              <span>Cost of Goods Sold:</span>
              <span className="font-semibold text-slate-700">AED {formatAED(profit.cogs)}</span>
            </div>
            <div className="flex justify-between">
              <span>Eggs Sold:</span>
              <span className="text-slate-600">{(profit.eggs_sold_count || 0).toLocaleString()} eggs</span>
            </div>
            <div className="text-[11px] text-slate-400 italic">Net Sales − Cost of Goods Sold</div>
          </div>
        </div>

        {/* Operating Expenses */}
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-2">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-semibold uppercase tracking-wider">3. Operating Expenses</span>
            <div className="w-8 h-8 rounded-lg bg-amber-50 text-amber-600 flex items-center justify-center">
              <Receipt size={18} />
            </div>
          </div>
          <p className="text-2xl font-bold text-slate-900">AED {formatAED(expenses.total)}</p>
          <div className="text-xs text-slate-500 space-y-1 pt-1 border-t border-slate-100">
            <div className="flex justify-between items-center">
              <span>Approved Vouchers:</span>
              <button
                onClick={() => setShowExpensesModal(true)}
                className="text-amber-700 hover:underline font-semibold text-[11px]"
              >
                View Breakdown →
              </button>
            </div>
            <div className="text-[11px] text-slate-400 truncate">
              Fuel, Transport, Salary, Packaging & Warehouse costs
            </div>
          </div>
        </div>

        {/* Net Profit */}
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-2">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-semibold uppercase tracking-wider">5. Net Profit</span>
            <div className={`w-8 h-8 rounded-lg flex items-center justify-center ${
              isNetProfitPositive ? 'bg-emerald-50 text-emerald-600' : 'bg-rose-50 text-rose-600'
            }`}>
              <TrendingUp size={18} />
            </div>
          </div>
          <div className="flex items-baseline gap-2">
            <p className={`text-2xl font-bold ${isNetProfitPositive ? 'text-emerald-700' : 'text-rose-700'}`}>
              AED {formatAED(profit.net_profit)}
            </p>
            <span className={`inline-flex items-center px-1.5 py-0.5 rounded text-[11px] font-bold ${
              isNetProfitPositive ? 'bg-emerald-100 text-emerald-800' : 'bg-rose-100 text-rose-800'
            }`}>
              {profit.net_profit_margin_pct || 0}% Net
            </span>
          </div>
          <div className="text-xs text-slate-500 space-y-0.5 pt-1 border-t border-slate-100">
            <div className="flex justify-between">
              <span>Gross Profit:</span>
              <span className="font-semibold text-slate-700">AED {formatAED(profit.gross_profit)}</span>
            </div>
            <div className="flex justify-between">
              <span>Operating Costs:</span>
              <span className="text-slate-600">AED {formatAED(expenses.total)}</span>
            </div>
            <div className="text-[11px] text-slate-400 italic">Gross Profit − Operating Expenses</div>
          </div>
        </div>
      </div>

      {/* 4. Liquidity & Financial Position (Cash, Bank, AR, AP) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Cash Balance */}
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-2">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-semibold uppercase tracking-wider">13. Cash Balance</span>
            <div className="w-8 h-8 rounded-lg bg-teal-50 text-teal-600 flex items-center justify-center">
              <Wallet size={18} />
            </div>
          </div>
          <p className="text-2xl font-bold text-slate-900">AED {formatAED(cash.operating_cash_balance)}</p>
          <div className="text-xs text-slate-500 space-y-1 pt-1 border-t border-slate-100">
            <div className="flex justify-between">
              <span>Route Cash in Transit:</span>
              <span className="font-semibold text-amber-700">AED {formatAED(cash.route_cash_in_transit)}</span>
            </div>
            <div className="flex justify-between">
              <span>Period Cash Inflow:</span>
              <span className="text-slate-600">AED {formatAED(cash.period_cash_collected)}</span>
            </div>
            <div className="flex justify-between">
              <span>Period Cash Outflow:</span>
              <span className="text-slate-600">AED {formatAED(cash.period_cash_expenses)}</span>
            </div>
          </div>
        </div>

        {/* Bank Balance */}
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-2">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-semibold uppercase tracking-wider">14. Bank Balance</span>
            <div className="w-8 h-8 rounded-lg bg-indigo-50 text-indigo-600 flex items-center justify-center">
              <Building2 size={18} />
            </div>
          </div>
          <p className="text-2xl font-bold text-slate-900">AED {formatAED(bank.operating_bank_balance)}</p>
          <div className="text-xs text-slate-500 space-y-1 pt-1 border-t border-slate-100">
            <div className="flex justify-between">
              <span>Bank Wire & Card Inflow:</span>
              <span className="font-semibold text-slate-700">AED {formatAED(bank.period_bank_collected)}</span>
            </div>
            <div className="flex justify-between">
              <span>Bank & Card Expenses:</span>
              <span className="text-slate-600">AED {formatAED(bank.period_bank_expenses)}</span>
            </div>
            <div className="text-[11px] text-slate-400 italic">Operational Bank/Card Custody</div>
          </div>
        </div>

        {/* Customer Accounts Receivable */}
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-2">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-semibold uppercase tracking-wider">11. Customer Receivables</span>
            <div className="w-8 h-8 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center">
              <CreditCard size={18} />
            </div>
          </div>
          <p className="text-2xl font-bold text-slate-900">AED {formatAED(receivables.net_receivables)}</p>
          <div className="text-xs text-slate-500 space-y-1 pt-1 border-t border-slate-100">
            <div className="flex justify-between">
              <span>Unpaid Invoices (Gross AR):</span>
              <span className="font-semibold text-slate-700">AED {formatAED(receivables.total_unpaid_invoices)}</span>
            </div>
            <div className="flex justify-between">
              <span>Advance Customer Credits:</span>
              <span className="text-emerald-700">AED {formatAED(receivables.unallocated_customer_credits)}</span>
            </div>
            <div className="text-[11px] text-slate-400 italic">Net Outstanding Customer Balance</div>
          </div>
        </div>

        {/* Supplier Accounts Payable */}
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-2">
          <div className="flex items-center justify-between text-slate-500">
            <span className="text-xs font-semibold uppercase tracking-wider">12. Supplier Outstanding</span>
            <div className="w-8 h-8 rounded-lg bg-indigo-50 text-indigo-600 flex items-center justify-center">
              <Receipt size={18} />
            </div>
          </div>
          {supplierOutstanding.available ? (
            <>
              <p className="text-2xl font-bold text-slate-900">AED {formatAED(supplierOutstanding.total_supplier_outstanding)}</p>
              <div className="text-xs text-slate-500 space-y-1 pt-1 border-t border-slate-100">
                <div className="flex justify-between">
                  <span>Unpaid Bills:</span>
                  <span className="font-semibold text-slate-700">{supplierOutstanding.unpaid_bills_count || 0} bills</span>
                </div>
                <Link to="/bills" className="text-indigo-600 hover:underline font-semibold block text-[11px] pt-0.5">
                  View AP Bills Ledger →
                </Link>
              </div>
            </>
          ) : (
            <>
              <div className="flex items-center gap-2">
                <span className="inline-flex items-center px-2.5 py-1 rounded-md text-xs font-bold uppercase tracking-wider bg-slate-100 text-slate-700 border border-slate-200">
                  {supplierOutstanding.status_label || 'Not Implemented'}
                </span>
              </div>
              <div className="text-xs text-slate-500 space-y-1 pt-1 border-t border-slate-100">
                <p className="text-[11px] text-slate-500 leading-relaxed">
                  No supplier bills recorded yet. Record in Bills module.
                </p>
              </div>
            </>
          )}
        </div>
      </div>

      {/* 5. VAT Compliance & Audit Box (UAE FTA 5%) */}
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 pb-4">
          <div className="flex items-center gap-2">
            <h2 className="text-lg font-bold text-slate-900">UAE VAT Audit & Compliance</h2>
            <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-emerald-100 text-emerald-800">
              FTA 5% Standard Rate
            </span>
          </div>
          <span className="text-xs text-slate-500 font-mono">
            TRN: {salesConfig?.company_trn || 'Not configured'}
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {/* Output VAT */}
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-1">
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider">6. Output VAT (Sales)</p>
            <p className="text-xl font-bold text-slate-900">AED {formatAED(vat.output_vat)}</p>
            <p className="text-xs text-slate-500 pt-1">
              Collected on {sales.invoices_count || 0} valid commercial invoices issued in the active period.
            </p>
          </div>

          {/* Eligible Input VAT */}
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-1">
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider">7. Input VAT (Purchases)</p>
            <p className="text-xl font-bold text-slate-900">AED {formatAED(vat.eligible_input_vat)}</p>
            <div className="text-xs text-slate-500 pt-1 space-y-0.5">
              <div className="flex justify-between">
                <span>Verified Supplier Bills:</span>
                <span className="font-semibold text-slate-700">AED {formatAED(vat.verified_supplier_input_vat)}</span>
              </div>
              <div className="flex justify-between">
                <span>Unbilled GRNs (Estimated):</span>
                <span className="text-slate-600">AED {formatAED(vat.estimated_grn_vat)}</span>
              </div>
            </div>
          </div>

          {/* Estimated Net VAT Payable */}
          <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-200 space-y-1">
            <div className="flex items-center justify-between">
              <p className="text-xs font-semibold text-emerald-800 uppercase tracking-wider">8. Net VAT Payable (Est.)</p>
              <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${
                vat.vat_status === 'PAYABLE' ? 'bg-amber-200 text-amber-900' : 'bg-emerald-200 text-emerald-900'
              }`}>
                {vat.vat_status || 'NIL'}
              </span>
            </div>
            <p className="text-2xl font-bold text-emerald-900">AED {formatAED(vat.net_vat_payable)}</p>
            <p className="text-xs text-emerald-700 pt-1">
              Verified Net Payable: <strong className="font-semibold">AED {formatAED(vat.verified_net_vat_payable || vat.net_vat_payable)}</strong>
            </p>
          </div>
        </div>

        {/* VAT Disclaimer */}
        <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg text-xs text-slate-500 flex items-center gap-2">
          <Info className="w-4 h-4 text-slate-400 flex-shrink-0" />
          <span>{vat.disclaimer || 'Operational Tax Estimate — Subject to Verified Supplier Tax Invoices. Not an official FTA VAT return.'}</span>
        </div>
      </div>

      {/* 6. Collections & Actual Purchase Costs Breakdown */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Customer Collections Breakdown */}
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <h2 className="text-base font-bold text-slate-900">9. Total Customer Collections</h2>
            <span className="text-base font-bold text-emerald-700">AED {formatAED(collections.total)}</span>
          </div>

          <div className="space-y-3">
            <div className="flex items-center justify-between p-3 rounded-lg bg-slate-50 border border-slate-100">
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-lg bg-emerald-100 text-emerald-800 flex items-center justify-center font-bold text-xs">
                  Cash
                </div>
                <div>
                  <p className="text-xs font-semibold text-slate-800">Physical Cash Collections</p>
                  <p className="text-[11px] text-slate-500">Route van collections & office cash</p>
                </div>
              </div>
              <p className="text-sm font-bold text-slate-900">AED {formatAED(collections.cash)}</p>
            </div>

            <div className="flex items-center justify-between p-3 rounded-lg bg-slate-50 border border-slate-100">
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-lg bg-blue-100 text-blue-800 flex items-center justify-center font-bold text-xs">
                  POS
                </div>
                <div>
                  <p className="text-xs font-semibold text-slate-800">Card / POS Terminal</p>
                  <p className="text-[11px] text-slate-500">Merchant terminal receipts</p>
                </div>
              </div>
              <p className="text-sm font-bold text-slate-900">AED {formatAED(collections.card)}</p>
            </div>

            <div className="flex items-center justify-between p-3 rounded-lg bg-slate-50 border border-slate-100">
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-lg bg-indigo-100 text-indigo-800 flex items-center justify-center font-bold text-xs">
                  Wire
                </div>
                <div>
                  <p className="text-xs font-semibold text-slate-800">Direct Bank Transfer</p>
                  <p className="text-[11px] text-slate-500">Corporate customer wire transfers</p>
                </div>
              </div>
              <p className="text-sm font-bold text-slate-900">AED {formatAED(collections.bank_transfer)}</p>
            </div>
          </div>
        </div>

        {/* Actual Purchase Costs & Supplier Payments */}
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <h2 className="text-base font-bold text-slate-900">2. Actual Purchase Costs & 10. Payments</h2>
            <span className="text-xs text-slate-400">Intake Ledger</span>
          </div>

          <div className="space-y-4">
            <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
              <div className="flex justify-between items-center">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-600">
                  Actual Received Inventory (GRN)
                </span>
                <span className="text-base font-bold text-slate-900">
                  AED {formatAED(purchases.actual_received_cost)}
                </span>
              </div>
              <p className="text-xs text-slate-500">
                Total Eggs Received: <strong className="text-slate-800 font-semibold">{(purchases.total_eggs_received || 0).toLocaleString()} eggs</strong>.
              </p>
              <p className="text-[11px] text-slate-400 italic">
                {purchases.notes || 'Calculated strictly from physically received, accepted stock on posted GRNs.'}
              </p>
            </div>

            <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
              <div className="flex justify-between items-center">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-700">
                  10. Total Supplier Payments
                </span>
                {supplierPayments.available ? (
                  <span className="text-base font-bold text-emerald-700">
                    AED {formatAED(supplierPayments.total_paid)}
                  </span>
                ) : (
                  <span className="px-2 py-0.5 rounded text-[11px] font-bold bg-slate-200 text-slate-700">
                    {supplierPayments.status_label || 'Not Implemented'}
                  </span>
                )}
              </div>
              <p className="text-xs text-slate-500 leading-relaxed">
                {supplierPayments.available
                  ? 'Total confirmed payments disbursed to suppliers in active period.'
                  : 'Supplier payments recorded via Bills & AP module.'}
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* 7. Monthly Performance Summary Table (12 Months Trend) */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="p-5 border-b border-slate-100 flex items-center justify-between">
          <div>
            <h2 className="text-base font-bold text-slate-900">Monthly Financial Performance Trend</h2>
            <p className="text-xs text-slate-500">12-month summary breakdown of Revenue, COGS, Gross Profit, Expenses, and Net Profit.</p>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 text-slate-600 uppercase font-bold tracking-wider border-b border-slate-200">
              <tr>
                <th className="py-3 px-4">Month</th>
                <th className="py-3 px-4 text-right">Net Sales (AED)</th>
                <th className="py-3 px-4 text-right">COGS (AED)</th>
                <th className="py-3 px-4 text-right">Gross Profit (AED)</th>
                <th className="py-3 px-4 text-right">Expenses (AED)</th>
                <th className="py-3 px-4 text-right">Net Profit (AED)</th>
                <th className="py-3 px-4 text-right">Collections (AED)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-slate-700">
              {monthlyTrend.length === 0 ? (
                <tr>
                  <td colSpan="7" className="py-6 text-center text-slate-400">
                    No historical data available.
                  </td>
                </tr>
              ) : (
                monthlyTrend.map((m) => {
                  const isPos = m.net_profit >= 0
                  return (
                    <tr key={m.month_key} className="hover:bg-slate-50 transition-colors">
                      <td className="py-3 px-4 font-bold text-slate-900">{m.month_label}</td>
                      <td className="py-3 px-4 text-right font-medium">{formatAED(m.sales_revenue)}</td>
                      <td className="py-3 px-4 text-right text-slate-500">{formatAED(m.cogs)}</td>
                      <td className="py-3 px-4 text-right font-semibold text-blue-700">{formatAED(m.gross_profit)}</td>
                      <td className="py-3 px-4 text-right text-slate-500">{formatAED(m.operating_expenses)}</td>
                      <td className={`py-3 px-4 text-right font-bold ${isPos ? 'text-emerald-700' : 'text-rose-700'}`}>
                        {formatAED(m.net_profit)}
                      </td>
                      <td className="py-3 px-4 text-right font-medium text-slate-800">{formatAED(m.collections)}</td>
                    </tr>
                  )
                })
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* 8. Methodology & Accounting Explanations (Collapsible) */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        <button
          onClick={() => setShowMethodology(!showMethodology)}
          className="w-full p-4 flex items-center justify-between text-left hover:bg-slate-50 transition-colors"
        >
          <div className="flex items-center gap-2">
            <Info className="w-5 h-5 text-emerald-600" />
            <span className="text-sm font-bold text-slate-900">Financial Methodology & Audit Explanations</span>
          </div>
          {showMethodology ? <ChevronUp size={18} /> : <ChevronDown size={18} />}
        </button>

        {showMethodology && (
          <div className="p-5 border-t border-slate-100 bg-slate-50/50 space-y-4 text-xs text-slate-600">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <strong className="text-slate-800">1. Total Sales & Revenue:</strong>
                <p className="mt-0.5">{explanations.sales}</p>
              </div>
              <div>
                <strong className="text-slate-800">2. Actual Purchase Costs:</strong>
                <p className="mt-0.5">{explanations.purchase_costs}</p>
              </div>
              <div>
                <strong className="text-slate-800">3. Operating Expenses:</strong>
                <p className="mt-0.5">{explanations.operating_expenses}</p>
              </div>
              <div>
                <strong className="text-slate-800">4. Gross Profit & COGS:</strong>
                <p className="mt-0.5">{explanations.gross_profit}</p>
              </div>
              <div>
                <strong className="text-slate-800">5. Net Profit:</strong>
                <p className="mt-0.5">{explanations.net_profit}</p>
              </div>
              <div>
                <strong className="text-slate-800">6–8. UAE VAT (5% Standard):</strong>
                <p className="mt-0.5">{explanations.vat}</p>
              </div>
              <div>
                <strong className="text-slate-800">9 & 11. Collections & Receivables:</strong>
                <p className="mt-0.5">{explanations.receivables}</p>
              </div>
              <div>
                <strong className="text-slate-800">13 & 14. Cash & Bank Balances:</strong>
                <p className="mt-0.5">{explanations.cash_balance} {explanations.bank_balance}</p>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Operating Expenses Breakdown Modal */}
      {showExpensesModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 shadow-xl space-y-4 animate-in fade-in">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="text-base font-bold text-slate-900">Operating Expenses Breakdown</h3>
              <button
                onClick={() => setShowExpensesModal(false)}
                className="text-slate-400 hover:text-slate-600 text-lg font-bold"
              >
                ✕
              </button>
            </div>

            <div className="space-y-2.5 max-h-96 overflow-y-auto">
              {expenses.by_category?.map((cat) => (
                <div key={cat.category} className="flex justify-between items-center p-2.5 rounded-lg bg-slate-50 border border-slate-100">
                  <div>
                    <p className="text-xs font-bold text-slate-800">{cat.label}</p>
                    <p className="text-[11px] text-slate-500">{cat.count} approved voucher{cat.count === 1 ? '' : 's'}</p>
                  </div>
                  <p className="text-sm font-bold text-slate-900">AED {formatAED(cat.amount)}</p>
                </div>
              ))}
            </div>

            <div className="pt-3 border-t border-slate-100 flex justify-between items-center">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-700">Total Approved:</span>
              <span className="text-base font-bold text-slate-900">AED {formatAED(expenses.total)}</span>
            </div>

            <button
              onClick={() => setShowExpensesModal(false)}
              className="w-full py-2 bg-slate-800 text-white rounded-lg text-xs font-semibold hover:bg-slate-900 transition-colors"
            >
              Close
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
