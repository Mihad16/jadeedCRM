/**
 * Jadeed CRM — Secure Service Worker.
 *
 * Strict Security Rules:
 *  1. ZERO API CACHING: All requests to /api/* or non-GET requests are strictly bypassed to network.
 *     Financial records, customer balances, invoices, bills, payments, and JWT tokens are NEVER cached.
 *  2. Static assets only: Caches HTML app shell, CSS/JS bundles, fonts, and app icons.
 *  3. Safe offline fallback: Navigations serve the cached SPA shell index.html, where the app
 *     surfaces a prominent offline banner and prevents offline transactions.
 */

const CACHE_VERSION = 'jadeed-crm-static-v1.0.0'
const PRECACHE_ASSETS = [
  '/',
  '/index.html',
  '/manifest.webmanifest',
  '/manifest.json',
  '/favicon.ico',
  '/icons/icon.svg',
  '/icons/icon-192x192.png',
  '/icons/icon-512x512.png',
  '/icons/maskable-icon-192x192.png',
  '/icons/maskable-icon-512x512.png',
  '/icons/apple-touch-icon.png',
  '/icons/favicon-32x32.png',
  '/icons/favicon-16x16.png',
]

// ---------------------------------------------------------------------------
// 1. Install Event: Pre-cache App Shell & Static Assets
// ---------------------------------------------------------------------------
self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_VERSION).then((cache) => {
      return cache.addAll(PRECACHE_ASSETS)
    }).then(() => {
      // Don't wait for old service worker to stop, become active immediately if instructed
      return self.skipWaiting()
    })
  )
})

// ---------------------------------------------------------------------------
// 2. Activate Event: Clean up legacy caches
// ---------------------------------------------------------------------------
self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((cacheNames) => {
      return Promise.all(
        cacheNames.map((name) => {
          if (name !== CACHE_VERSION) {
            return caches.delete(name)
          }
        })
      )
    }).then(() => {
      return self.clients.claim()
    })
  )
})

// ---------------------------------------------------------------------------
// 3. Fetch Event: Strict Caching Rules
// ---------------------------------------------------------------------------
self.addEventListener('fetch', (event) => {
  const { request } = event
  const url = new URL(request.url)

  // RULE 1: Strictly ignore non-GET methods (POST, PUT, PATCH, DELETE are never cached)
  if (request.method !== 'GET') {
    return
  }

  // RULE 2: STRICT FINANCIAL SECURITY — NEVER CACHE ANY API ENDPOINTS
  // /api/*, /admin/*, or any cross-origin API calls must bypass the Service Worker completely!
  if (url.pathname.startsWith('/api') || url.pathname.startsWith('/admin') || url.pathname.includes('/auth/')) {
    // Network-only, completely untouched by cache
    return
  }

  // RULE 3: HTML Navigation Requests (Single Page Application Fallback)
  // Network first; if offline, return cached app shell index.html
  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request).catch(() => {
        return caches.match('/index.html')
      })
    )
    return
  }

  // RULE 4: Static Assets (JS, CSS, Images, Fonts, Icons)
  // Stale-While-Revalidate: Return cached copy immediately for speed, update cache in background
  if (
    url.pathname.startsWith('/assets/') ||
    url.pathname.startsWith('/icons/') ||
    url.pathname.endsWith('.js') ||
    url.pathname.endsWith('.css') ||
    url.pathname.endsWith('.png') ||
    url.pathname.endsWith('.svg') ||
    url.pathname.endsWith('.ico') ||
    url.pathname.endsWith('.woff2') ||
    url.hostname.includes('fonts.gstatic.com') ||
    url.hostname.includes('fonts.googleapis.com')
  ) {
    event.respondWith(
      caches.match(request).then((cachedResponse) => {
        const fetchPromise = fetch(request).then((networkResponse) => {
          if (networkResponse && networkResponse.status === 200 && networkResponse.type === 'basic') {
            const responseToCache = networkResponse.clone()
            caches.open(CACHE_VERSION).then((cache) => {
              cache.put(request, responseToCache)
            })
          }
          return networkResponse
        }).catch(() => {
          // Network failed, return cached response if available
          return cachedResponse
        })

        return cachedResponse || fetchPromise
      })
    )
    return
  }

  // Default: Network with Cache Fallback for any other local asset
  if (url.origin === self.location.origin) {
    event.respondWith(
      caches.match(request).then((cachedResponse) => {
        return cachedResponse || fetch(request)
      })
    )
  }
})

// ---------------------------------------------------------------------------
// 4. Message Event: Skip waiting on client request
// ---------------------------------------------------------------------------
self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'SKIP_WAITING') {
    self.skipWaiting()
  }
})
