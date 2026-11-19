/**
 * Printer Settings Page (Mobile Placeholder for Phase 3B)
 *
 * Configures the future Rongta RPP300 80mm Bluetooth thermal printer.
 * Crucial Safeguard: Printer operations are decoupled from sales transactions;
 * failed or retried print jobs never duplicate sales orders or stock movements.
 */
import { useState } from 'react'
import {
  Printer,
  Bluetooth,
  CheckCircle2,
  ShieldCheck,
  Info,
} from 'lucide-react'

export default function PrinterSettingsPage() {
  const [testStatus, setTestStatus] = useState(null)

  const handleTestPrint = () => {
    setTestStatus('simulating')
    setTimeout(() => {
      setTestStatus('done')
    }, 1200)
  }

  return (
    <div className="space-y-5 p-4 max-w-lg mx-auto">
      {/* Header Banner */}
      <div className="bg-emerald-50 border border-emerald-200 rounded-2xl p-4 flex items-start gap-3">
        <div className="w-10 h-10 rounded-xl bg-emerald-600 text-white flex items-center justify-center shrink-0 shadow-xs">
          <Printer size={22} />
        </div>
        <div>
          <h2 className="text-base font-bold text-emerald-950">Thermal Printer Integration</h2>
          <p className="text-xs text-emerald-800 mt-0.5 leading-relaxed">
            Target Hardware: <span className="font-semibold">Rongta RPP300 (80mm Bluetooth)</span>.
            Native Bluetooth connectivity will be implemented in Phase 3B.
          </p>
        </div>
      </div>

      {/* Printer Configuration Card */}
      <div className="bg-white border border-slate-200 rounded-2xl shadow-xs overflow-hidden">
        <div className="p-4 border-b border-slate-100 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <Bluetooth className="text-sky-600" size={20} />
            <span className="text-sm font-bold text-slate-800">Bluetooth Status</span>
          </div>
          <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-amber-100 text-amber-800">
            Phase 3B Placeholder
          </span>
        </div>

        <div className="p-4 space-y-3 text-sm">
          <div className="flex items-center justify-between text-slate-600">
            <span>Model</span>
            <span className="font-medium text-slate-900">Rongta RPP300</span>
          </div>
          <div className="flex items-center justify-between text-slate-600">
            <span>Paper Format</span>
            <span className="font-medium text-slate-900">80mm Thermal Receipt</span>
          </div>
          <div className="flex items-center justify-between text-slate-600">
            <span>Resolution</span>
            <span className="font-medium text-slate-900">203 DPI / 576 dots per line</span>
          </div>
          <div className="flex items-center justify-between text-slate-600">
            <span>Character Encoding</span>
            <span className="font-medium text-slate-900">ESC/POS (Arabic & English)</span>
          </div>
        </div>

        <div className="p-4 bg-slate-50 border-t border-slate-100">
          <button
            type="button"
            onClick={handleTestPrint}
            disabled={testStatus === 'simulating'}
            className="w-full py-3 px-4 bg-emerald-600 hover:bg-emerald-700 active:bg-emerald-800 text-white font-semibold rounded-xl transition shadow-xs flex items-center justify-center gap-2"
          >
            <Printer size={18} />
            {testStatus === 'simulating' ? 'Simulating Printer Check...' : 'Test Printer Connectivity (Demo)'}
          </button>

          {testStatus === 'done' && (
            <div className="mt-3 p-3 bg-emerald-50 border border-emerald-200 rounded-xl text-xs text-emerald-800 flex items-center gap-2">
              <CheckCircle2 size={16} className="text-emerald-600 shrink-0" />
              <span>
                Mock connection check passed. All tax invoices remain viewable and downloadable on screen.
              </span>
            </div>
          )}
        </div>
      </div>

      {/* Safety & Audit Guarantee */}
      <div className="bg-slate-50 border border-slate-200 rounded-2xl p-4 space-y-2">
        <div className="flex items-center gap-2 text-slate-800 font-bold text-xs">
          <ShieldCheck className="text-emerald-600" size={18} />
          <span>Sales & Audit Guarantee</span>
        </div>
        <p className="text-xs text-slate-600 leading-relaxed">
          In Jadeed CRM, sales creation and stock deductions are executed atomically in Django via unique idempotency keys. Printer pairing, connection loss, or paper outages cannot cause duplicate sales orders or stock discrepancies.
        </p>
      </div>

      {/* Invoices View Tip */}
      <div className="flex items-start gap-2.5 p-3.5 bg-blue-50 border border-blue-200 rounded-2xl text-xs text-blue-900">
        <Info size={18} className="text-blue-600 shrink-0 mt-0.5" />
        <div>
          <span className="font-semibold">Viewing Saved Invoices:</span> While physical thermal printing is in placeholder mode, you can inspect and download all official UAE VAT Tax Invoices with QR codes directly from the <strong>Sales History & Invoices</strong> screen.
        </div>
      </div>
    </div>
  )
}
