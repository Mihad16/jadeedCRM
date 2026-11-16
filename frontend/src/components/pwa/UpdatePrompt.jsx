/**
 * PWA Service Worker Update Prompt.
 *
 * Informs the user when a new version of Jadeed CRM static bundle is ready,
 * allowing safe one-click update without clearing state.
 */
import { RefreshCw, Sparkles, X } from 'lucide-react'
import { useState } from 'react'
import { usePWA } from '../../context/PWAContext'

export default function UpdatePrompt() {
  const { updateAvailable, applyUpdate } = usePWA()
  const [dismissed, setDismissed] = useState(false)

  if (!updateAvailable || dismissed) return null

  return (
    <div className="fixed bottom-4 right-4 z-50 max-w-sm w-full bg-slate-900 text-white rounded-xl shadow-2xl border border-slate-700 p-4 animate-in slide-in-from-bottom-5">
      <div className="flex items-start gap-3">
        <div className="p-2 bg-emerald-600 rounded-lg shrink-0 mt-0.5">
          <Sparkles className="w-4 h-4 text-white" />
        </div>
        <div className="flex-1 text-xs">
          <p className="font-bold text-sm text-white mb-0.5">App Update Ready</p>
          <p className="text-slate-300">
            A new version of Jadeed CRM is ready with performance improvements.
          </p>
          <div className="mt-3 flex items-center gap-2">
            <button
              onClick={applyUpdate}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-emerald-600 hover:bg-emerald-500 text-white font-semibold rounded-lg text-xs transition-colors shadow-sm"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              Update Now
            </button>
            <button
              onClick={() => setDismissed(true)}
              className="px-2.5 py-1.5 text-slate-400 hover:text-white text-xs transition-colors"
            >
              Later
            </button>
          </div>
        </div>
        <button
          onClick={() => setDismissed(true)}
          className="text-slate-400 hover:text-white p-1"
          aria-label="Dismiss"
        >
          <X className="w-4 h-4" />
        </button>
      </div>
    </div>
  )
}
