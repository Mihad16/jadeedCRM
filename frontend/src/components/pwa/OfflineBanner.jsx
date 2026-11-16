/**
 * Offline Status Banner.
 *
 * Enforces Security & Integrity:
 * Displays a persistent, prominent warning whenever the network connection is lost.
 * Prevents submitting financial or inventory transactions while offline.
 */
import { WifiOff, AlertTriangle } from 'lucide-react'
import { usePWA } from '../../context/PWAContext'

export default function OfflineBanner() {
  const { isOnline } = usePWA()

  if (isOnline) return null

  return (
    <div
      role="alert"
      className="sticky top-0 z-50 bg-amber-600 text-white px-4 py-2.5 shadow-md flex items-center justify-between gap-3 text-xs sm:text-sm font-medium animate-in slide-in-from-top duration-200"
    >
      <div className="flex items-center gap-2.5 max-w-5xl mx-auto w-full">
        <div className="p-1 bg-amber-700 rounded-md shrink-0">
          <WifiOff className="w-4 h-4 text-amber-100" />
        </div>
        <div className="flex-1 leading-tight">
          <span className="font-bold">Offline Mode:</span> You are currently disconnected from the internet. Live financial records, inventory levels, and ERP transactions require an active network connection. Form submissions are temporarily paused.
        </div>
        <div className="hidden sm:flex items-center gap-1 text-[11px] bg-amber-700/80 px-2 py-1 rounded">
          <AlertTriangle className="w-3.5 h-3.5 text-amber-200" />
          <span>No offline submissions</span>
        </div>
      </div>
    </div>
  )
}
