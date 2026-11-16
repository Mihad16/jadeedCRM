/**
 * PWA Installation Guide Modal.
 *
 * Provides tailored installation instructions for:
 *  - Android (Chrome)
 *  - MacBook / macOS (Chrome, Edge, Safari "Add to Dock")
 *  - Windows PC (Chrome, Edge)
 *  - iOS / iPadOS (Safari "Add to Home Screen")
 */
import { useState, useMemo } from 'react'
import {
  Download,
  Smartphone,
  Laptop,
  Monitor,
  Share,
  PlusSquare,
  X,
  CheckCircle2,
  ShieldCheck,
  Zap,
} from 'lucide-react'
import { usePWA } from '../../context/PWAContext'

export default function PWAInstallModal() {
  const { isInstallModalOpen, setIsInstallModalOpen, installApp, isInstallable, isInstalled } = usePWA()

  // Detect user operating system / browser
  const detectedPlatform = useMemo(() => {
    if (typeof window === 'undefined') return 'other'
    const ua = navigator.userAgent || ''
    if (/android/i.test(ua)) return 'android'
    if (/iPad|iPhone|iPod/.test(ua) && !window.MSStream) return 'ios'
    if (/Macintosh|MacIntel|MacPPC|Mac68K/.test(ua)) return 'mac'
    if (/Win32|Win64|Windows|WinCE/.test(ua)) return 'windows'
    return 'other'
  }, [])

  const [activeTab, setActiveTab] = useState(detectedPlatform === 'ios' ? 'ios' : detectedPlatform === 'mac' ? 'mac' : detectedPlatform === 'windows' ? 'windows' : 'android')

  if (!isInstallModalOpen) return null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-xs animate-in fade-in duration-200">
      <div
        className="fixed inset-0"
        onClick={() => setIsInstallModalOpen(false)}
        aria-hidden="true"
      />

      <div className="relative w-full max-w-lg bg-white rounded-2xl shadow-2xl border border-slate-200 overflow-hidden z-10 animate-in zoom-in-95 duration-200 max-h-[90vh] flex flex-col">
        {/* Header */}
        <div className="bg-gradient-to-r from-emerald-800 via-emerald-700 to-slate-900 text-white p-5 flex items-start justify-between">
          <div className="flex items-center gap-3">
            <div className="w-12 h-12 rounded-xl bg-white/10 backdrop-blur-md p-1.5 flex items-center justify-center border border-white/20 shrink-0">
              <img
                src="/icons/icon-192x192.png"
                alt="Jadeed CRM"
                className="w-full h-full object-contain rounded-lg"
              />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-lg font-bold text-white">Install Jadeed CRM</h3>
                <span className="text-[10px] uppercase font-bold tracking-wider px-2 py-0.5 rounded-full bg-emerald-400/20 text-emerald-200 border border-emerald-400/30">
                  PWA
                </span>
              </div>
              <p className="text-xs text-emerald-100/90 mt-0.5">
                Fast, responsive desktop & mobile app experience
              </p>
            </div>
          </div>
          <button
            onClick={() => setIsInstallModalOpen(false)}
            className="text-white/70 hover:text-white p-1 rounded-lg hover:bg-white/10 transition"
            aria-label="Close"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Benefits bar */}
        <div className="bg-slate-50 border-b border-slate-200 px-5 py-2.5 flex items-center justify-around text-[11px] font-medium text-slate-600">
          <span className="flex items-center gap-1.5">
            <Zap className="w-3.5 h-3.5 text-amber-500" /> Instant launch
          </span>
          <span className="flex items-center gap-1.5">
            <Monitor className="w-3.5 h-3.5 text-emerald-600" /> Fullscreen standalone
          </span>
          <span className="flex items-center gap-1.5">
            <ShieldCheck className="w-3.5 h-3.5 text-blue-600" /> Secure live ERP data
          </span>
        </div>

        {/* Platform selection tabs */}
        <div className="flex border-b border-slate-200 bg-slate-100/70 p-1 gap-1 text-xs font-semibold">
          <button
            onClick={() => setActiveTab('android')}
            className={`flex-1 py-2 px-2 rounded-lg flex items-center justify-center gap-1.5 transition ${
              activeTab === 'android'
                ? 'bg-white text-emerald-800 shadow-xs border border-slate-200 font-bold'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Smartphone className="w-4 h-4" />
            <span>Android</span>
          </button>
          <button
            onClick={() => setActiveTab('mac')}
            className={`flex-1 py-2 px-2 rounded-lg flex items-center justify-center gap-1.5 transition ${
              activeTab === 'mac'
                ? 'bg-white text-emerald-800 shadow-xs border border-slate-200 font-bold'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Laptop className="w-4 h-4" />
            <span>MacBook</span>
          </button>
          <button
            onClick={() => setActiveTab('windows')}
            className={`flex-1 py-2 px-2 rounded-lg flex items-center justify-center gap-1.5 transition ${
              activeTab === 'windows'
                ? 'bg-white text-emerald-800 shadow-xs border border-slate-200 font-bold'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Monitor className="w-4 h-4" />
            <span>Windows</span>
          </button>
          <button
            onClick={() => setActiveTab('ios')}
            className={`flex-1 py-2 px-2 rounded-lg flex items-center justify-center gap-1.5 transition ${
              activeTab === 'ios'
                ? 'bg-white text-emerald-800 shadow-xs border border-slate-200 font-bold'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Smartphone className="w-4 h-4" />
            <span>iPhone/iPad</span>
          </button>
        </div>

        {/* Content body */}
        <div className="p-5 overflow-y-auto flex-1 space-y-4 text-xs sm:text-sm text-slate-700">
          {isInstalled && (
            <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-xl flex items-center gap-2.5 text-emerald-800 text-xs font-medium">
              <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
              <span>Jadeed CRM is already installed on this device and ready to launch from your app launcher or dock!</span>
            </div>
          )}

          {/* Android instructions */}
          {activeTab === 'android' && (
            <div className="space-y-3">
              <p className="font-semibold text-slate-900">Follow these steps on Android Chrome:</p>
              {isInstallable && (
                <div className="p-3.5 bg-emerald-50 border border-emerald-200 rounded-xl text-center space-y-2">
                  <p className="text-xs text-emerald-900 font-medium">Direct installation is ready on your browser:</p>
                  <button
                    onClick={installApp}
                    className="inline-flex items-center justify-center gap-2 px-5 py-2.5 bg-emerald-700 hover:bg-emerald-800 text-white font-bold text-xs rounded-xl shadow-md transition"
                  >
                    <Download className="w-4 h-4" />
                    Install App on Android
                  </button>
                </div>
              )}
              <ol className="space-y-2.5 list-decimal list-inside text-slate-600 bg-slate-50 p-4 rounded-xl border border-slate-100">
                <li className="leading-snug">
                  Open <strong>Google Chrome</strong> on your Android phone or tablet.
                </li>
                <li className="leading-snug">
                  Tap the <strong>three dots menu (⋮)</strong> in the top-right corner.
                </li>
                <li className="leading-snug">
                  Select <strong>&quot;Install app&quot;</strong> or <strong>&quot;Add to Home screen&quot;</strong>.
                </li>
                <li className="leading-snug">
                  Tap <strong>Install</strong> when prompted. Jadeed CRM will appear on your Home Screen as an app icon.
                </li>
              </ol>
            </div>
          )}

          {/* Mac instructions */}
          {activeTab === 'mac' && (
            <div className="space-y-3">
              <p className="font-semibold text-slate-900">Install on macOS (MacBook / iMac):</p>
              
              <div className="bg-slate-50 p-4 rounded-xl border border-slate-200 space-y-3">
                <div className="border-b border-slate-200 pb-2">
                  <p className="font-bold text-slate-800 text-xs">Method A: Google Chrome / Microsoft Edge</p>
                  <ol className="mt-1.5 space-y-1.5 list-decimal list-inside text-slate-600 text-xs">
                    <li>Look at the right side of the address bar for the <strong>Install icon (⊕ or computer icon)</strong>.</li>
                    <li>Click <strong>Install Jadeed CRM</strong>.</li>
                    <li>Or click Chrome menu <strong>(⋮) &gt; Save and Share &gt; Install Jadeed CRM...</strong></li>
                  </ol>
                </div>

                <div>
                  <p className="font-bold text-slate-800 text-xs">Method B: Apple Safari (macOS Sonoma 14+)</p>
                  <ol className="mt-1.5 space-y-1.5 list-decimal list-inside text-slate-600 text-xs">
                    <li>Click the <strong>File</strong> menu in the top macOS menu bar.</li>
                    <li>Click <strong>Add to Dock...</strong></li>
                    <li>Confirm <strong>Jadeed CRM</strong> name and click <strong>Add</strong>. The app will launch in its own standalone window from your Mac Dock.</li>
                  </ol>
                </div>
              </div>
            </div>
          )}

          {/* Windows instructions */}
          {activeTab === 'windows' && (
            <div className="space-y-3">
              <p className="font-semibold text-slate-900">Install on Windows 10 / 11 (Chrome or Edge):</p>
              <div className="bg-slate-50 p-4 rounded-xl border border-slate-200 space-y-3">
                <ol className="space-y-2 list-decimal list-inside text-slate-600 text-xs">
                  <li className="leading-snug">
                    In <strong>Google Chrome</strong> or <strong>Microsoft Edge</strong>, check the address bar (URL bar).
                  </li>
                  <li className="leading-snug">
                    Click the <strong>App available / Install Jadeed CRM icon</strong> (⊕ / box with down arrow) on the right edge of the address bar.
                  </li>
                  <li className="leading-snug">
                    Or click the browser menu <strong>(...) &gt; Apps &gt; Install Jadeed CRM</strong>.
                  </li>
                  <li className="leading-snug">
                    Click <strong>Install</strong>. You can pin it to your Windows Taskbar and Start Menu for instant 1-click access.
                  </li>
                </ol>
              </div>
            </div>
          )}

          {/* iOS instructions */}
          {activeTab === 'ios' && (
            <div className="space-y-3">
              <p className="font-semibold text-slate-900">Install on iPhone / iPad (Safari):</p>
              <ol className="space-y-2.5 list-decimal list-inside text-slate-600 bg-slate-50 p-4 rounded-xl border border-slate-100">
                <li className="leading-snug">
                  Open this link in <strong>Apple Safari</strong>.
                </li>
                <li className="leading-snug flex items-center gap-1.5">
                  Tap the <Share className="w-4 h-4 text-blue-600 inline" /> <strong>Share</strong> button at the bottom of the screen.
                </li>
                <li className="leading-snug flex items-center gap-1.5">
                  Scroll down the share sheet and tap <PlusSquare className="w-4 h-4 text-slate-700 inline" /> <strong>Add to Home Screen</strong>.
                </li>
                <li className="leading-snug">
                  Tap <strong>Add</strong> in the top-right corner.
                </li>
              </ol>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="bg-slate-50 border-t border-slate-200 p-4 flex items-center justify-between">
          <span className="text-[11px] text-slate-500">
            Version 2.0 · Jadeed Al Jazeera Egg Trading LLC
          </span>
          <button
            onClick={() => setIsInstallModalOpen(false)}
            className="px-4 py-2 bg-slate-200 hover:bg-slate-300 text-slate-800 text-xs font-semibold rounded-lg transition"
          >
            Got It
          </button>
        </div>
      </div>
    </div>
  )
}
