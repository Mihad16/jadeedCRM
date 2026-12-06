import { useRef } from 'react'
import { Printer, X, ExternalLink } from 'lucide-react'
import { buildThermalInvoiceReceiptHtml, printThermalInvoiceReceipt } from '../../utils/invoicePrint'

export default function ThermalReceiptPreviewModal({ invoice, onClose }) {
  const iframeRef = useRef(null)

  if (!invoice) return null

  const receiptHtml = buildThermalInvoiceReceiptHtml(invoice)

  const handlePrintIframe = () => {
    const win = iframeRef.current?.contentWindow
    if (win) {
      win.focus()
      win.print()
      return
    }
    printThermalInvoiceReceipt(invoice)
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-xs">
      <div className="bg-white rounded-2xl max-w-md w-full h-[88vh] flex flex-col p-4 shadow-2xl">
        <div className="flex items-center justify-between pb-3 border-b border-slate-100">
          <div>
            <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
              <Printer size={16} className="text-slate-700" />
              80mm Thermal Receipt Preview
            </h3>
            <p className="text-[11px] text-slate-500">{invoice.invoice_number}</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="text-slate-400 hover:text-slate-600 p-1 cursor-pointer"
            aria-label="Close thermal preview"
          >
            <X size={20} />
          </button>
        </div>

        <div className="flex-1 mt-3 rounded-xl overflow-hidden border border-slate-200 bg-slate-100 flex justify-center p-3 overflow-y-auto">
          <iframe
            ref={iframeRef}
            srcDoc={receiptHtml}
            title={`Thermal Receipt ${invoice.invoice_number}`}
            className="bg-white shadow-md rounded border border-slate-200"
            style={{ width: '82mm', minHeight: '100%', height: '100%' }}
          />
        </div>

        <div className="pt-3 mt-3 border-t border-slate-100 flex flex-wrap items-center justify-end gap-2">
          <button
            type="button"
            onClick={() => printThermalInvoiceReceipt(invoice)}
            className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-semibold text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-lg cursor-pointer"
          >
            <ExternalLink size={14} />
            Print Window
          </button>
          <button
            type="button"
            onClick={handlePrintIframe}
            className="inline-flex items-center gap-1.5 px-4 py-2 text-xs font-semibold text-white bg-slate-900 hover:bg-slate-800 rounded-lg shadow-sm cursor-pointer"
          >
            <Printer size={14} />
            Print Receipt (80mm)
          </button>
          <button
            type="button"
            onClick={onClose}
            className="px-3.5 py-2 text-xs font-medium text-slate-700 bg-white border border-slate-300 hover:bg-slate-50 rounded-lg cursor-pointer"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  )
}
