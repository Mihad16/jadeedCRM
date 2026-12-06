/**
 * Customer Statement of Account Page — Day 6.
 *
 * Implements:
 *  - Running balance ledger (Invoices as Debit, Payments as Credit)
 *  - Real-time customer balance calculations excluding drafts and cancellations
 *  - Direct ReportLab PDF statement download with company header and TRN
 *  - CSV statement export
 *  - Open invoices aging / balance breakdown
 */
import { useState, useEffect, useCallback } from 'react'
import { useSearchParams } from 'react-router-dom'
import { paymentsApi } from '../api/payments'
import { customersApi } from '../api/customers'
import {
  FileText,
  Download,
  Loader2,
  AlertCircle,
  Printer,
  ShieldCheck,
} from 'lucide-react'

export default function CustomerStatementPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const initialCustomerId = searchParams.get('customer') || ''

  const [customers, setCustomers] = useState([])
  const [selectedCustomerId, setSelectedCustomerId] = useState(initialCustomerId)
  const [statement, setStatement] = useState(null)
  const [balance, setBalance] = useState(null)
  const [loading, setLoading] = useState(false)
  const [exporting, setExporting] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')

  // Date & transaction filters
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [transactionType, setTransactionType] = useState('ALL')
  const [activeTab, setActiveTab] = useState('statement') // 'statement' or 'open_invoices'

  // Load customer list
  useEffect(() => {
    async function fetchCustomers() {
      try {
        const res = await customersApi.getCustomers({ is_active: true })
        const list = Array.isArray(res) ? res : res.results || []
        setCustomers(list)
        if (!initialCustomerId && list.length > 0) {
          setSelectedCustomerId(list[0].id)
        }
      } catch (err) {
        console.error('Failed to load customers:', err)
      }
    }
    fetchCustomers()
  }, [initialCustomerId])

  const buildFilterParams = useCallback(() => {
    const params = {}
    if (startDate) params.start_date = startDate
    if (endDate) params.end_date = endDate
    if (transactionType && transactionType !== 'ALL') params.transaction_type = transactionType
    return params
  }, [startDate, endDate, transactionType])

  // Load statement & balance whenever customer or filters change
  const loadStatementData = useCallback(async () => {
    if (!selectedCustomerId) return
    setLoading(true)
    setErrorMessage('')
    try {
      const params = buildFilterParams()

      const [stmtData, balData] = await Promise.all([
        paymentsApi.getCustomerStatement(selectedCustomerId, params),
        paymentsApi.getCustomerBalance(selectedCustomerId),
      ])
      setStatement(stmtData)
      setBalance(balData)
    } catch (err) {
      setErrorMessage(err.response?.data?.error || 'Failed to load statement of account.')
    } finally {
      setLoading(false)
    }
  }, [selectedCustomerId, buildFilterParams])

  const handleAllTimeStatement = () => {
    setStartDate('')
    setEndDate('')
    setTransactionType('ALL')
  }

  useEffect(() => {
    if (selectedCustomerId) {
      setSearchParams({ customer: selectedCustomerId })
      loadStatementData()
    }
  }, [selectedCustomerId, loadStatementData, setSearchParams])

  // Export handlers
  const handleExportCsv = async () => {
    if (!statement) return
    setExporting(true)
    try {
      await paymentsApi.downloadStatementCsv(
        selectedCustomerId,
        statement.customer?.code || statement.customer_code || 'Statement',
        buildFilterParams()
      )
    } catch (err) {
      console.error(err)
      setErrorMessage('Failed to export CSV statement.')
    } finally {
      setExporting(false)
    }
  }

  const handleExportExcel = async () => {
    if (!statement) return
    setExporting(true)
    try {
      await paymentsApi.downloadStatementExcel(
        selectedCustomerId,
        statement.customer?.code || statement.customer_code || 'Statement',
        buildFilterParams()
      )
    } catch (err) {
      console.error(err)
      setErrorMessage('Failed to export Excel statement.')
    } finally {
      setExporting(false)
    }
  }

  const handleExportPdf = async () => {
    if (!statement) return
    setExporting(true)
    try {
      await paymentsApi.downloadStatementPdf(
        selectedCustomerId,
        statement.customer?.code || statement.customer_code || 'Statement',
        buildFilterParams()
      )
    } catch (err) {
      console.error(err)
      setErrorMessage('Failed to export PDF statement.')
    } finally {
      setExporting(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Top Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-bold text-gray-900">Statement of Account</h1>
            <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-blue-100 text-blue-800">
              Audit Verified
            </span>
          </div>
          <p className="text-sm text-gray-500 mt-1">
            Running ledger statements: chronological debits (tax invoices) and credits (confirmed collections).
          </p>
        </div>

        {statement && (
          <div className="flex flex-wrap items-center gap-2">
            <button
              onClick={handleExportCsv}
              disabled={exporting}
              className="inline-flex items-center gap-1.5 px-3 py-2 border border-gray-300 rounded-lg text-sm font-medium text-gray-700 bg-white hover:bg-gray-50 shadow-sm cursor-pointer disabled:opacity-50"
            >
              <Download className="w-4 h-4" />
              Export CSV
            </button>
            <button
              onClick={handleExportExcel}
              disabled={exporting}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 border border-emerald-300 rounded-lg text-sm font-medium text-emerald-800 bg-emerald-50 hover:bg-emerald-100 shadow-sm cursor-pointer disabled:opacity-50"
            >
              <Download className="w-4 h-4" />
              Download Excel
            </button>
            <button
              onClick={handleExportPdf}
              disabled={exporting}
              className="inline-flex items-center gap-1.5 px-4 py-2 border border-transparent rounded-lg text-sm font-medium text-white bg-blue-600 hover:bg-blue-700 shadow-sm cursor-pointer disabled:opacity-50"
            >
              <Printer className="w-4 h-4" />
              Download PDF
            </button>
          </div>
        )}
      </div>

      {/* Customer Selector & Date Range Filter Bar */}
      <div className="bg-white p-4 rounded-xl border border-gray-200 shadow-sm flex flex-col md:flex-row items-stretch md:items-center gap-4">
        <div className="flex-1">
          <label className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1">
            Select Customer Account
          </label>
          <select
            value={selectedCustomerId}
            onChange={(e) => setSelectedCustomerId(e.target.value)}
            className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm bg-white focus:ring-2 focus:ring-blue-500 focus:outline-none"
          >
            {customers.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name} ({c.customer_code}) — {c.area}
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div>
            <label className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1">
              Start Date
            </label>
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="px-3 py-1.5 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1">
              End Date
            </label>
            <input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="px-3 py-1.5 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1">
              Transaction Type
            </label>
            <select
              value={transactionType}
              onChange={(e) => setTransactionType(e.target.value)}
              className="px-3 py-1.5 border border-gray-300 rounded-lg text-sm bg-white focus:ring-2 focus:ring-blue-500 focus:outline-none"
            >
              <option value="ALL">All Transactions</option>
              <option value="CREDIT_SALE">Credit Sales</option>
              <option value="CASH_SALE">Cash / Card / Bank Sales</option>
              <option value="PAYMENT">Payments Received</option>
            </select>
          </div>

          <div className="pt-5 flex items-center gap-2">
            <button
              onClick={handleAllTimeStatement}
              className="px-3 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg text-sm font-semibold cursor-pointer"
            >
              All-Time
            </button>
            <button
              onClick={loadStatementData}
              className="px-3 py-2 bg-blue-50 hover:bg-blue-100 text-blue-700 rounded-lg text-sm font-semibold cursor-pointer"
            >
              Refresh
            </button>
          </div>
        </div>
      </div>

      {/* Error state */}
      {errorMessage && (
        <div className="p-4 rounded-lg bg-red-50 border border-red-200 text-red-700 flex items-start gap-3">
          <AlertCircle className="w-5 h-5 flex-shrink-0 mt-0.5" />
          <div className="text-sm font-medium">{errorMessage}</div>
        </div>
      )}

      {/* Account Balance Summary Cards */}
      {balance && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="bg-white p-4 rounded-xl border border-gray-200 shadow-sm">
            <span className="text-xs font-semibold text-gray-500 uppercase tracking-wider">Credit Sales</span>
            <div className="mt-2 text-2xl font-bold text-gray-900">
              AED {Number(balance.total_credit_sales ?? statement?.total_credit_sales ?? balance.total_invoiced ?? 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </div>
            <p className="text-xs text-gray-500 mt-1">
              Total Invoiced: AED {Number(balance.total_invoiced || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </p>
          </div>

          <div className="bg-white p-4 rounded-xl border border-gray-200 shadow-sm">
            <span className="text-xs font-semibold text-gray-500 uppercase tracking-wider">Payments Received</span>
            <div className="mt-2 text-2xl font-bold text-emerald-600">
              AED {Number(balance.total_paid ?? balance.total_payments ?? 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </div>
            <p className="text-xs text-emerald-600 mt-1">Confirmed collections</p>
          </div>

          <div className="bg-white p-4 rounded-xl border border-gray-200 shadow-sm">
            <span className="text-xs font-semibold text-gray-500 uppercase tracking-wider">Outstanding Balance</span>
            <div className={`mt-2 text-2xl font-bold ${Number(balance.outstanding_balance ?? balance.net_balance ?? balance.outstanding_receivables ?? 0) > 0 ? 'text-rose-600' : 'text-gray-900'}`}>
              AED {Number(balance.outstanding_balance ?? Math.max(0, Number(balance.net_balance ?? balance.outstanding_receivables ?? 0))).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </div>
            <p className="text-xs text-gray-500 mt-1">
              Credit Limit: AED {Number(balance.credit_limit || 0).toLocaleString()}
            </p>
          </div>

          <div className="bg-white p-4 rounded-xl border border-gray-200 shadow-sm">
            <span className="text-xs font-semibold text-gray-500 uppercase tracking-wider">Unallocated Credit</span>
            <div className="mt-2 text-2xl font-bold text-blue-600">
              AED {Number(balance.unallocated_payments || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </div>
            <p className="text-xs text-blue-600 mt-1">Available for allocation</p>
          </div>
        </div>
      )}

      {/* Statement Summary Table */}
      {statement && (
        <div className="bg-white rounded-xl border border-gray-200 shadow-sm overflow-hidden">
          <div className="px-4 py-3 bg-gray-50 border-b border-gray-200 flex items-center justify-between">
            <span className="text-xs font-semibold text-gray-700 uppercase tracking-wider">
              Account Summary ({startDate || endDate ? `${startDate || 'Beginning'} to ${endDate || 'Present'}` : 'All Time'})
            </span>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 divide-y sm:divide-y-0 sm:divide-x divide-gray-100 text-sm">
            <div className="p-3.5">
              <div className="text-xs text-gray-500">Opening Balance</div>
              <div className="font-mono font-semibold text-gray-900 mt-1">
                AED {Number(statement.opening_balance ?? 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
              </div>
            </div>
            <div className="p-3.5">
              <div className="text-xs text-gray-500">Credit Sales</div>
              <div className="font-mono font-semibold text-blue-700 mt-1">
                AED {Number(statement.total_credit_sales ?? 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
              </div>
            </div>
            <div className="p-3.5">
              <div className="text-xs text-gray-500">Cash Sales</div>
              <div className="font-mono font-semibold text-gray-800 mt-1">
                AED {Number(statement.total_cash_sales ?? 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
              </div>
            </div>
            <div className="p-3.5">
              <div className="text-xs text-gray-500">Payments Received</div>
              <div className="font-mono font-semibold text-emerald-700 mt-1">
                AED {Number(statement.total_payments ?? statement.total_credit ?? 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
              </div>
            </div>
            <div className="p-3.5">
              <div className="text-xs text-gray-500">Discounts (Netted)</div>
              <div className="font-mono font-semibold text-gray-700 mt-1">
                AED {Number(statement.total_discounts ?? 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
              </div>
            </div>
            <div className="p-3.5 bg-gray-50/70">
              <div className="text-xs font-semibold text-gray-700">Closing Balance</div>
              <div className={`font-mono font-bold mt-1 ${Number(statement.closing_balance ?? 0) > 0 ? 'text-rose-600' : 'text-emerald-700'}`}>
                AED {Number(statement.closing_balance ?? 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Tabs */}
      <div className="border-b border-gray-200 flex gap-4 text-sm font-medium">
        <button
          onClick={() => setActiveTab('statement')}
          className={`pb-3 px-1 border-b-2 font-semibold transition-colors ${
            activeTab === 'statement'
              ? 'border-blue-600 text-blue-600'
              : 'border-transparent text-gray-500 hover:text-gray-700'
          }`}
        >
          Chronological Statement ({statement?.transactions?.length || 0})
        </button>
        <button
          onClick={() => setActiveTab('open_invoices')}
          className={`pb-3 px-1 border-b-2 font-semibold transition-colors ${
            activeTab === 'open_invoices'
              ? 'border-blue-600 text-blue-600'
              : 'border-transparent text-gray-500 hover:text-gray-700'
          }`}
        >
          Open Invoices ({balance?.open_invoices?.length || 0})
        </button>
      </div>

      {/* Tab 1: Chronological Running Ledger */}
      {activeTab === 'statement' && (
        <div className="bg-white rounded-xl border border-gray-200 shadow-sm overflow-hidden">
          {loading ? (
            <div className="p-12 text-center text-gray-500">
              <Loader2 className="w-8 h-8 animate-spin mx-auto text-blue-600 mb-2" />
              Computing running ledger statement...
            </div>
          ) : !statement || statement.transactions.length === 0 ? (
            <div className="p-12 text-center text-gray-500">
              <FileText className="w-12 h-12 text-gray-300 mx-auto mb-3" />
              <h3 className="text-base font-semibold text-gray-900">No transactions recorded</h3>
              <p className="text-sm text-gray-500 mt-1">No invoices or payments match the selected filters.</p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-sm">
                <thead>
                  <tr className="bg-gray-50 border-b border-gray-200 text-xs font-semibold text-gray-600 uppercase tracking-wider">
                    <th className="py-3 px-4">Date & Time</th>
                    <th className="py-3 px-4">Type</th>
                    <th className="py-3 px-4">Reference #</th>
                    <th className="py-3 px-4">Description</th>
                    <th className="py-3 px-4">Method</th>
                    <th className="py-3 px-4">Recorded By</th>
                    <th className="py-3 px-4 text-right">Debit (AED)</th>
                    <th className="py-3 px-4 text-right">Credit (AED)</th>
                    <th className="py-3 px-4 text-right">Running Balance</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {/* Opening balance row if filtered */}
                  {Number(statement.opening_balance) !== 0 && (
                    <tr className="bg-amber-50/50 font-semibold text-xs">
                      <td className="py-2.5 px-4 text-gray-500">{startDate}</td>
                      <td className="py-2.5 px-4" colSpan={5}>
                        Opening Balance Brought Forward
                      </td>
                      <td className="py-2.5 px-4 text-right">—</td>
                      <td className="py-2.5 px-4 text-right">—</td>
                      <td className="py-2.5 px-4 text-right font-mono text-gray-900">
                        {Number(statement.opening_balance).toFixed(2)} AED
                      </td>
                    </tr>
                  )}

                  {statement.transactions.map((tx, idx) => (
                    <tr key={idx} className="hover:bg-gray-50 transition-colors">
                      <td className="py-3 px-4 text-gray-600 text-xs whitespace-nowrap">{tx.date_time || tx.date}</td>
                      <td className="py-3 px-4">
                        <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold ${
                          tx.category === 'CREDIT_SALE'
                            ? 'bg-blue-100 text-blue-800'
                            : tx.category === 'CASH_SALE'
                            ? 'bg-slate-100 text-slate-800'
                            : 'bg-emerald-100 text-emerald-800'
                        }`}>
                          {tx.category === 'CREDIT_SALE' ? 'Credit Sale' : tx.category === 'CASH_SALE' ? 'Cash Sale' : 'Payment'}
                        </span>
                      </td>
                      <td className="py-3 px-4 font-mono font-medium text-gray-800 text-xs">
                        {tx.reference}
                      </td>
                      <td className="py-3 px-4 text-gray-600 text-xs max-w-xs truncate">
                        {tx.description}
                      </td>
                      <td className="py-3 px-4 text-gray-600 text-xs whitespace-nowrap">
                        {tx.payment_method || tx.payment_mode || '—'}
                      </td>
                      <td className="py-3 px-4 text-gray-700 text-xs whitespace-nowrap">
                        {tx.recorded_by || tx.received_by_name || '—'}
                      </td>
                      <td className="py-3 px-4 text-right font-mono font-medium text-blue-700">
                        {Number(tx.debit) > 0 ? Number(tx.debit).toFixed(2) : '—'}
                      </td>
                      <td className="py-3 px-4 text-right font-mono font-medium text-emerald-700">
                        {Number(tx.credit) > 0 ? Number(tx.credit).toFixed(2) : '—'}
                      </td>
                      <td className="py-3 px-4 text-right font-mono font-bold text-gray-900 whitespace-nowrap">
                        {Number(tx.running_balance ?? tx.balance ?? 0).toFixed(2)} AED
                      </td>
                    </tr>
                  ))}

                  {/* Closing balance row */}
                  <tr className="bg-gray-50 font-bold border-t-2 border-gray-300">
                    <td className="py-3 px-4" colSpan={6}>
                      Closing Statement Balance
                    </td>
                    <td className="py-3 px-4 text-right font-mono text-blue-800">
                      {Number(statement.total_debit).toFixed(2)} AED
                    </td>
                    <td className="py-3 px-4 text-right font-mono text-emerald-800">
                      {Number(statement.total_credit).toFixed(2)} AED
                    </td>
                    <td className="py-3 px-4 text-right font-mono text-rose-700 text-base">
                      {Number(statement.closing_balance).toFixed(2)} AED
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Tab 2: Open Invoices Breakdown */}
      {activeTab === 'open_invoices' && (
        <div className="bg-white rounded-xl border border-gray-200 shadow-sm overflow-hidden">
          {!balance || !balance.open_invoices || balance.open_invoices.length === 0 ? (
            <div className="p-12 text-center text-gray-500">
              <ShieldCheck className="w-12 h-12 text-emerald-500 mx-auto mb-3" />
              <h3 className="text-base font-semibold text-gray-900">Account is fully settled!</h3>
              <p className="text-sm text-gray-500 mt-1">This customer has no outstanding invoice balances.</p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-sm">
                <thead>
                  <tr className="bg-gray-50 border-b border-gray-200 text-xs font-semibold text-gray-600 uppercase tracking-wider">
                    <th className="py-3 px-4">Invoice #</th>
                    <th className="py-3 px-4">Invoice Date</th>
                    <th className="py-3 px-4 text-right">Invoice Total</th>
                    <th className="py-3 px-4 text-right">Total Paid</th>
                    <th className="py-3 px-4 text-right">Outstanding Balance</th>
                    <th className="py-3 px-4 text-center">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {balance.open_invoices.map((inv) => (
                    <tr key={inv.id} className="hover:bg-gray-50 transition-colors">
                      <td className="py-3 px-4 font-mono font-medium text-blue-700">
                        {inv.invoice_number}
                      </td>
                      <td className="py-3 px-4 text-gray-600 text-xs">{inv.invoice_date}</td>
                      <td className="py-3 px-4 text-right font-mono font-medium text-gray-900">
                        {Number(inv.total_amount).toFixed(2)} AED
                      </td>
                      <td className="py-3 px-4 text-right font-mono text-emerald-700">
                        {Number(inv.total_paid).toFixed(2)} AED
                      </td>
                      <td className="py-3 px-4 text-right font-mono font-bold text-rose-600">
                        {Number(inv.outstanding_balance).toFixed(2)} AED
                      </td>
                      <td className="py-3 px-4 text-center">
                        <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold ${
                          inv.status === 'PARTIALLY_PAID'
                            ? 'bg-amber-100 text-amber-800'
                            : 'bg-blue-100 text-blue-800'
                        }`}>
                          {inv.status}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
