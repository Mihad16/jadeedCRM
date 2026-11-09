/**
 * Invoice Management Page — Day 5.
 *
 * Displays immutable commercial tax invoices:
 *  - UAE VAT 5% compliant breakdown (Subtotal, Taxable, VAT, Total)
 *  - PDF Tax Invoice generation and instant download
 *  - Interactive PDF preview modal
 *  - Historical snapshot viewer (demonstrating resilience against catalog changes)
 */
import { useState, useEffect, useCallback } from 'react'
import { salesApi } from '../api/sales'
import {
  FileText,
  Search,
  Download,
  Eye,
  X,
  Loader2,
  AlertCircle,
  Printer,
  ShieldCheck,
  RefreshCw,
} from 'lucide-react'

export default function InvoiceManagementPage() {
  const [invoices, setInvoices] = useState([])
  const [loading, setLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState('')
  const [searchTerm, setSearchTerm] = useState('')
  const [statusFilter, setStatusFilter] = useState('')

  // Modals state
  const [selectedInvoice, setSelectedInvoice] = useState(null)
  const [pdfPreviewUrl, setPdfPreviewUrl] = useState(null)
  const [pdfLoading, setPdfLoading] = useState(false)
  const [downloadingId, setDownloadingId] = useState(null)

  const loadInvoices = useCallback(async () => {
    setLoading(true)
    setErrorMessage('')
    try {
      const params = {}
      if (searchTerm) params.search = searchTerm
      if (statusFilter) params.status = statusFilter
      const data = await salesApi.getInvoices(params)
      const list = Array.isArray(data) ? data : data.results || []
      setInvoices(list)
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to load tax invoices.')
    } finally {
      setLoading(false)
    }
  }, [searchTerm, statusFilter])

  useEffect(() => {
    loadInvoices()
  }, [loadInvoices])

  // Download PDF
  const handleDownload = async (invoice) => {
    setDownloadingId(invoice.id)
    try {
      await salesApi.downloadInvoicePdf(invoice.id, invoice.invoice_number)
    } catch {
      alert('Failed to generate PDF. Please try again.')
    } finally {
      setDownloadingId(null)
    }
  };

  // Preview PDF in modal
  const handlePreviewPdf = async (invoice) => {
    setPdfLoading(true)
    try {
      const url = await salesApi.getInvoicePdfUrl(invoice.id)
      setPdfPreviewUrl({ url, invoiceNumber: invoice.invoice_number })
    } catch {
      alert('Failed to render PDF preview.')
    } finally {
      setPdfLoading(false)
    }
  }

  const handleClosePreview = () => {
    if (pdfPreviewUrl?.url) {
      window.URL.revokeObjectURL(pdfPreviewUrl.url)
    }
    setPdfPreviewUrl(null)
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-800 flex items-center gap-2.5">
            <FileText className="text-purple-600" size={28} />
            Commercial Tax Invoices (UAE VAT)
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Immutable legal snapshots issued with 5% UAE VAT under TRN 100234567800003.
          </p>
        </div>
        <button
          onClick={loadInvoices}
          className="inline-flex items-center gap-1.5 px-3 py-2 text-sm font-medium text-slate-700 bg-white border border-slate-300 rounded-lg hover:bg-slate-50 transition shadow-sm self-start sm:self-auto"
        >
          <RefreshCw size={15} />
          Refresh
        </button>
      </div>

      {errorMessage && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-xl flex items-center gap-3 text-red-700 text-sm">
          <AlertCircle size={20} className="shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}

      {/* Tax Compliance Banner */}
      <div className="p-4 bg-purple-50/70 border border-purple-200 rounded-xl flex items-center justify-between text-xs text-purple-900">
        <div className="flex items-center gap-3">
          <ShieldCheck size={20} className="text-purple-700 shrink-0" />
          <div>
            <span className="font-bold">Federal Tax Authority Compliant:</span> All generated invoices
            freeze unit prices, item descriptions, and tax rates at the exact time of delivery.
          </div>
        </div>
        <div className="hidden sm:block font-mono font-semibold bg-white px-2.5 py-1 rounded border border-purple-200">
          TRN: 100234567800003
        </div>
      </div>

      {/* Filter and Search Bar */}
      <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm flex flex-col md:flex-row items-stretch md:items-center justify-between gap-3">
        <div className="relative flex-1">
          <Search size={16} className="absolute left-3 top-3 text-slate-400" />
          <input
            type="text"
            placeholder="Search by invoice number (INV-...), customer name, or order number..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full pl-9 pr-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-purple-500"
          />
        </div>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-purple-500"
        >
          <option value="">All Statuses</option>
          <option value="ISSUED">Issued</option>
          <option value="PAID">Paid</option>
          <option value="PARTIALLY_PAID">Partially Paid</option>
          <option value="CANCELLED">Cancelled</option>
        </select>
      </div>

      {/* Invoices Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        {loading ? (
          <div className="p-12 text-center text-slate-500 flex flex-col items-center justify-center gap-2">
            <Loader2 className="animate-spin text-purple-600" size={28} />
            <span className="text-sm">Loading tax invoices...</span>
          </div>
        ) : invoices.length === 0 ? (
          <div className="p-12 text-center text-slate-400">
            No tax invoices found. Dispatched deliveries automatically generate invoices.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-slate-600">
              <thead className="bg-slate-50 text-slate-700 text-xs uppercase font-semibold border-b border-slate-100">
                <tr>
                  <th className="px-5 py-3.5">Tax Invoice</th>
                  <th className="px-5 py-3.5">Customer</th>
                  <th className="px-5 py-3.5">Order Ref</th>
                  <th className="px-5 py-3.5">Status</th>
                  <th className="px-5 py-3.5 text-right">Taxable (AED)</th>
                  <th className="px-5 py-3.5 text-right">VAT 5% (AED)</th>
                  <th className="px-5 py-3.5 text-right">Total (AED)</th>
                  <th className="px-5 py-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {invoices.map((inv) => (
                  <tr key={inv.id} className="hover:bg-slate-50 transition">
                    <td className="px-5 py-4 font-semibold text-slate-900">
                      {inv.invoice_number}
                      <div className="text-[11px] font-normal text-slate-400">
                        {inv.invoice_date}
                      </div>
                    </td>

                    <td className="px-5 py-4">
                      <div className="font-medium text-slate-800">{inv.customer_name}</div>
                      <div className="text-xs text-slate-400">{inv.customer_phone || inv.customer_area}</div>
                    </td>

                    <td className="px-5 py-4 text-xs font-medium text-emerald-700">
                      {inv.order_number}
                      {inv.delivery_number && (
                        <div className="text-[11px] text-slate-400">{inv.delivery_number}</div>
                      )}
                    </td>

                    <td className="px-5 py-4">
                      <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-emerald-100 text-emerald-800">
                        {inv.status_display || 'Issued'}
                      </span>
                    </td>

                    <td className="px-5 py-4 text-right text-xs text-slate-700 font-mono">
                      AED {parseFloat(inv.taxable_amount).toFixed(2)}
                    </td>

                    <td className="px-5 py-4 text-right text-xs text-slate-700 font-mono">
                      AED {parseFloat(inv.tax_amount).toFixed(2)}
                    </td>

                    <td className="px-5 py-4 text-right font-bold text-slate-900">
                      AED {parseFloat(inv.total_amount).toFixed(2)}
                    </td>

                    <td className="px-5 py-4 text-right space-x-2">
                      <button
                        onClick={() => setSelectedInvoice(inv)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 rounded transition"
                        title="Inspect snapshot"
                      >
                        <Eye size={13} />
                        View
                      </button>

                      <button
                        onClick={() => handlePreviewPdf(inv)}
                        disabled={pdfLoading}
                        className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-medium text-purple-700 bg-purple-50 hover:bg-purple-100 rounded transition"
                        title="Preview PDF"
                      >
                        <Printer size={13} />
                        Print
                      </button>

                      <button
                        onClick={() => handleDownload(inv)}
                        disabled={downloadingId === inv.id}
                        className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-semibold text-white bg-purple-600 hover:bg-purple-700 rounded transition shadow-2xs"
                        title="Download PDF"
                      >
                        {downloadingId === inv.id ? (
                          <Loader2 size={13} className="animate-spin" />
                        ) : (
                          <Download size={13} />
                        )}
                        PDF
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Snapshot Modal */}
      {selectedInvoice && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/50 backdrop-blur-xs">
          <div className="bg-white rounded-2xl max-w-2xl w-full p-6 space-y-5 shadow-2xl max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div>
                <h3 className="text-lg font-bold text-slate-900 flex items-center gap-2">
                  <FileText size={20} className="text-purple-600" />
                  Tax Invoice: {selectedInvoice.invoice_number}
                </h3>
                <div className="text-xs text-slate-500 mt-0.5">
                  Issued on {selectedInvoice.invoice_date} • Order {selectedInvoice.order_number}
                </div>
              </div>
              <button
                onClick={() => setSelectedInvoice(null)}
                className="text-slate-400 hover:text-slate-600 p-1"
              >
                <X size={20} />
              </button>
            </div>

            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="p-3 bg-slate-50 rounded-lg">
                <span className="text-slate-400 block mb-0.5">Billed Customer:</span>
                <span className="font-semibold text-slate-800 text-sm block">
                  {selectedInvoice.customer_name}
                </span>
                <span className="text-slate-500">Phone: {selectedInvoice.customer_phone}</span>
              </div>
              <div className="p-3 bg-slate-50 rounded-lg">
                <span className="text-slate-400 block mb-0.5">Issuer:</span>
                <span className="font-semibold text-slate-800 text-sm block">
                  Jadeed Al Jazeera Egg Trading LLC
                </span>
                <span className="text-slate-500 font-mono">TRN: 100234567800003</span>
              </div>
            </div>

            {/* Frozen snapshot line items */}
            <div className="space-y-2">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-700">
                Frozen Snapshot Line Items
              </h4>
              <div className="border border-slate-200 rounded-lg overflow-hidden">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 text-slate-700 font-semibold border-b border-slate-100">
                    <tr>
                      <th className="px-3 py-2">Product</th>
                      <th className="px-3 py-2 text-center">Unit</th>
                      <th className="px-3 py-2 text-center">Qty</th>
                      <th className="px-3 py-2 text-right">Unit Price</th>
                      <th className="px-3 py-2 text-right">Discount</th>
                      <th className="px-3 py-2 text-right">VAT (5%)</th>
                      <th className="px-3 py-2 text-right">Total</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {(selectedInvoice.items || []).map((item) => (
                      <tr key={item.id}>
                        <td className="px-3 py-2 font-medium text-slate-800">
                          {item.product_name}
                          <div className="text-[10px] text-slate-400 font-mono">
                            {item.product_code}
                          </div>
                        </td>
                        <td className="px-3 py-2 text-center text-slate-600">
                          {item.packaging_unit_name || 'Piece'}
                        </td>
                        <td className="px-3 py-2 text-center font-bold text-slate-900">
                          {item.quantity}
                        </td>
                        <td className="px-3 py-2 text-right">AED {parseFloat(item.unit_price).toFixed(2)}</td>
                        <td className="px-3 py-2 text-right text-emerald-600">
                          - AED {parseFloat(item.discount || 0).toFixed(2)}
                        </td>
                        <td className="px-3 py-2 text-right">AED {parseFloat(item.tax_amount).toFixed(2)}</td>
                        <td className="px-3 py-2 text-right font-bold text-slate-900">
                          AED {parseFloat(item.line_total).toFixed(2)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Financial summary */}
            <div className="bg-slate-50 p-4 rounded-xl text-xs space-y-1.5">
              <div className="flex justify-between text-slate-600">
                <span>Gross Subtotal:</span>
                <span>AED {parseFloat(selectedInvoice.subtotal).toFixed(2)}</span>
              </div>
              <div className="flex justify-between text-slate-600">
                <span>Discount:</span>
                <span>- AED {parseFloat(selectedInvoice.discount_amount || 0).toFixed(2)}</span>
              </div>
              <div className="flex justify-between text-slate-600">
                <span>Taxable Amount:</span>
                <span>AED {parseFloat(selectedInvoice.taxable_amount).toFixed(2)}</span>
              </div>
              <div className="flex justify-between text-slate-600">
                <span>UAE VAT (5%):</span>
                <span>AED {parseFloat(selectedInvoice.tax_amount).toFixed(2)}</span>
              </div>
              <div className="border-t border-slate-200 pt-1.5 flex justify-between text-base font-bold text-slate-900">
                <span>Invoice Total:</span>
                <span className="text-purple-700">AED {parseFloat(selectedInvoice.total_amount).toFixed(2)}</span>
              </div>
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                onClick={() => handleDownload(selectedInvoice)}
                className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-purple-600 hover:bg-purple-700 rounded-lg transition shadow-2xs"
              >
                <Download size={14} />
                Download PDF
              </button>
              <button
                onClick={() => setSelectedInvoice(null)}
                className="px-4 py-2 text-xs font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-lg transition"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* PDF Viewer Modal */}
      {pdfPreviewUrl && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-xs">
          <div className="bg-white rounded-2xl max-w-4xl w-full h-[85vh] flex flex-col p-4 shadow-2xl">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <FileText size={18} className="text-purple-600" />
                Tax Invoice PDF Preview: {pdfPreviewUrl.invoiceNumber}
              </h3>
              <button
                onClick={handleClosePreview}
                className="text-slate-400 hover:text-slate-600 p-1"
              >
                <X size={20} />
              </button>
            </div>

            <div className="flex-1 mt-3 rounded-lg overflow-hidden border border-slate-200 bg-slate-100">
              <iframe
                src={pdfPreviewUrl.url}
                title="Invoice PDF"
                className="w-full h-full"
              />
            </div>

            <div className="flex justify-end pt-3">
              <button
                onClick={handleClosePreview}
                className="px-4 py-2 text-xs font-semibold text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-lg transition"
              >
                Close Preview
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
