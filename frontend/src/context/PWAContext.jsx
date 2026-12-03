/* eslint-disable react-refresh/only-export-components */
/**
 * Progressive Web App (PWA) Context & Hook.
 *
 * Handles:
 *  - Service Worker registration & updates
 *  - Network connectivity state (online/offline tracking)
 *  - Browser install prompt (beforeinstallprompt)
 *  - Standalone PWA detection (Mac, Windows, Android, iOS)
 *  - Device-specific installation instructions
 */

import { createContext, useContext, useState, useEffect, useCallback } from 'react'

const PWAContext = createContext(null)

export function PWAProvider({ children }) {
  const [isOnline, setIsOnline] = useState(() => (typeof navigator !== 'undefined' ? navigator.onLine : true))
  const [deferredPrompt, setDeferredPrompt] = useState(null)
  const [isInstallable, setIsInstallable] = useState(false)
  const [isInstalled, setIsInstalled] = useState(false)
  const [isInstallModalOpen, setIsInstallModalOpen] = useState(false)
  const [updateAvailable, setUpdateAvailable] = useState(false)
  const [registration, setRegistration] = useState(null)

  // 1. Detect if already running in standalone / installed PWA mode
  useEffect(() => {
    const isStandalone =
      window.matchMedia('(display-mode: standalone)').matches ||
      window.navigator.standalone === true ||
      document.referrer.includes('android-app://')

    setIsInstalled(isStandalone)

    const mediaQuery = window.matchMedia('(display-mode: standalone)')
    const handleChange = (e) => setIsInstalled(e.matches)
    mediaQuery.addEventListener('change', handleChange)
    return () => mediaQuery.removeEventListener('change', handleChange)
  }, [])

  // 2. Track online / offline network status
  useEffect(() => {
    const handleOnline = () => setIsOnline(true)
    const handleOffline = () => setIsOnline(false)

    window.addEventListener('online', handleOnline)
    window.addEventListener('offline', handleOffline)

    return () => {
      window.removeEventListener('online', handleOnline)
      window.removeEventListener('offline', handleOffline)
    }
  }, [])

  // 3. Register Service Worker & handle updates
  useEffect(() => {
    if ('serviceWorker' in navigator) {
      window.addEventListener('load', () => {
        navigator.serviceWorker
          .register('/sw.js')
          .then((reg) => {
            setRegistration(reg)

            // Check if there is already a waiting service worker
            if (reg.waiting) {
              setUpdateAvailable(true)
            }

            // Listen for newly installed service workers
            reg.addEventListener('updatefound', () => {
              const newWorker = reg.installing
              if (newWorker) {
                newWorker.addEventListener('statechange', () => {
                  if (newWorker.state === 'installed' && navigator.serviceWorker.controller) {
                    setUpdateAvailable(true)
                  }
                })
              }
            })
          })
          .catch((err) => {
            console.warn('[PWA] ServiceWorker registration skipped or failed:', err)
          })
      })

      // When the controller changes (e.g. after skipWaiting), reload page to activate new version
      let refreshing = false
      navigator.serviceWorker.addEventListener('controllerchange', () => {
        if (!refreshing) {
          refreshing = true
          window.location.reload()
        }
      })
    }
  }, [])

  // 4. Capture native browser PWA install prompt
  useEffect(() => {
    const handleBeforeInstallPrompt = (e) => {
      // Prevent automatic mini-infobar on mobile Chrome
      e.preventDefault()
      setDeferredPrompt(e)
      setIsInstallable(true)
    }

    const handleAppInstalled = () => {
      setIsInstalled(true)
      setIsInstallable(false)
      setDeferredPrompt(null)
      setIsInstallModalOpen(false)
    }

    window.addEventListener('beforeinstallprompt', handleBeforeInstallPrompt)
    window.addEventListener('appinstalled', handleAppInstalled)

    return () => {
      window.removeEventListener('beforeinstallprompt', handleBeforeInstallPrompt)
      window.removeEventListener('appinstalled', handleAppInstalled)
    }
  }, [])

  // Trigger browser installation
  const installApp = useCallback(async () => {
    if (deferredPrompt) {
      deferredPrompt.prompt()
      const choice = await deferredPrompt.userChoice
      if (choice.outcome === 'accepted') {
        setIsInstalled(true)
        setIsInstallable(false)
      }
      setDeferredPrompt(null)
    } else {
      // If no native prompt is available (e.g. Safari on Mac/iOS, or already installed/blocked), show guide modal
      setIsInstallModalOpen(true)
    }
  }, [deferredPrompt])

  // Apply PWA update
  const applyUpdate = useCallback(() => {
    if (registration && registration.waiting) {
      registration.waiting.postMessage({ type: 'SKIP_WAITING' })
    } else {
      window.location.reload()
    }
  }, [registration])

  return (
    <PWAContext.Provider
      value={{
        isOnline,
        isInstallable,
        isInstalled,
        installApp,
        isInstallModalOpen,
        setIsInstallModalOpen,
        updateAvailable,
        applyUpdate,
      }}
    >
      {children}
    </PWAContext.Provider>
  )
}

const DEFAULT_PWA_CONTEXT = {
  isOnline: typeof navigator !== 'undefined' ? navigator.onLine : true,
  isInstallable: false,
  isInstalled: false,
  installApp: async () => {},
  isInstallModalOpen: false,
  setIsInstallModalOpen: () => {},
  updateAvailable: false,
  applyUpdate: () => {},
}

export function usePWA() {
  const context = useContext(PWAContext)
  if (!context) {
    return DEFAULT_PWA_CONTEXT
  }
  return context
}
