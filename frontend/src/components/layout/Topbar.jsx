/**
 * Top navigation / header bar.
 *
 * Shows:
 *  - Hamburger menu (mobile)
 *  - Current page title
 *  - UAE local time (live clock)
 *  - Logged-in user's name & role badge
 *  - Logout button
 */
import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { Menu, Bell, User, Clock, LogOut, Shield, Download } from 'lucide-react'
import { useAuth } from '../../context/AuthContext'
import { usePWA } from '../../context/PWAContext'

/** Format a Date to UAE local time (Asia/Dubai = UTC+4). */
function formatUAETime(date) {
  return date.toLocaleTimeString('en-AE', {
    timeZone: 'Asia/Dubai',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  })
}

function formatUAEDate(date) {
  return date.toLocaleDateString('en-AE', {
    timeZone: 'Asia/Dubai',
    weekday: 'short',
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  })
}

const ROLE_BADGES = {
  OWNER: 'bg-emerald-100 text-emerald-800 border-emerald-300',
  MANAGER: 'bg-blue-100 text-blue-800 border-blue-300',
  SALESMAN: 'bg-amber-100 text-amber-800 border-amber-300',
  WAREHOUSE: 'bg-purple-100 text-purple-800 border-purple-300',
  ACCOUNTANT: 'bg-teal-100 text-teal-800 border-teal-300',
}

export default function Topbar({ onMenuClick, title = 'Dashboard' }) {
  const { user, logout } = useAuth()
  const { installApp, isInstalled } = usePWA()
  const navigate = useNavigate()
  const [now, setNow] = useState(new Date())
  const [showUserMenu, setShowUserMenu] = useState(false)

  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 1000)
    return () => clearInterval(timer)
  }, [])

  const handleLogout = async () => {
    await logout()
    navigate('/login', { replace: true })
  }

  const roleBadgeClass = user?.role
    ? ROLE_BADGES[user.role] || 'bg-slate-100 text-slate-800 border-slate-300'
    : 'bg-slate-100 text-slate-800 border-slate-300'

  return (
    <header className="sticky top-0 z-10 flex items-center gap-4 h-14 px-4 lg:px-6 bg-white border-b border-slate-200">
      {/* Hamburger — mobile only */}
      <button
        className="lg:hidden p-1.5 rounded-md text-slate-500 hover:bg-slate-100 cursor-pointer"
        onClick={onMenuClick}
        aria-label="Open menu"
      >
        <Menu size={20} />
      </button>

      {/* Page title */}
      <h1 className="text-sm font-semibold text-slate-800 tracking-tight">
        {title}
      </h1>

      <div className="ml-auto flex items-center gap-3 sm:gap-4">
        {/* UAE Clock */}
        <div className="hidden md:flex items-center gap-1.5 text-xs text-slate-500 bg-slate-50 px-2.5 py-1 rounded-md border border-slate-200">
          <Clock size={13} className="text-slate-400" />
          <span>
            {formatUAEDate(now)} · {formatUAETime(now)} GST
          </span>
        </div>

        {/* Notifications placeholder */}
        <button
          className="relative p-1.5 rounded-md text-slate-500 hover:bg-slate-100 cursor-pointer"
          aria-label="Notifications"
        >
          <Bell size={18} />
          <span className="absolute top-1 right-1 w-1.5 h-1.5 rounded-full bg-green-500" />
        </button>

        {/* Install PWA Button (when not installed) */}
        {!isInstalled && (
          <>
            <button
              onClick={installApp}
              className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 text-xs font-semibold text-emerald-800 bg-emerald-50 hover:bg-emerald-100 border border-emerald-200 rounded-lg transition shadow-2xs"
              title="Install Jadeed CRM app"
            >
              <Download size={13} className="text-emerald-700" />
              <span>Install App</span>
            </button>
            <button
              onClick={installApp}
              className="sm:hidden p-1.5 rounded-md text-emerald-800 bg-emerald-50 hover:bg-emerald-100 border border-emerald-200"
              title="Install Jadeed CRM app"
              aria-label="Install App"
            >
              <Download size={16} />
            </button>
          </>
        )}

        {/* User profile dropdown / pill */}
        <div className="relative">
          <button
            onClick={() => setShowUserMenu(!showUserMenu)}
            className="flex items-center gap-2 p-1.5 sm:px-2.5 sm:py-1 rounded-lg border border-slate-200 hover:border-slate-300 bg-slate-50/50 hover:bg-slate-100 text-sm text-slate-700 transition cursor-pointer"
          >
            <div className="flex items-center justify-center w-7 h-7 rounded-full bg-green-600 text-white font-bold text-xs shrink-0">
              {user?.first_name ? user.first_name[0].toUpperCase() : <User size={14} />}
            </div>
            <div className="hidden sm:flex flex-col text-left">
              <span className="font-semibold text-xs text-slate-900 leading-tight">
                {user?.full_name || 'Staff User'}
              </span>
              <span className="text-[10px] text-slate-500 truncate max-w-[120px]">
                {user?.email}
              </span>
            </div>
            <span
              className={`hidden sm:inline-flex items-center gap-0.5 text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full border ${roleBadgeClass}`}
            >
              <Shield size={9} />
              {user?.role_display || user?.role || 'Staff'}
            </span>
          </button>

          {/* User dropdown popup */}
          {showUserMenu && (
            <>
              <div
                className="fixed inset-0 z-20"
                onClick={() => setShowUserMenu(false)}
              />
              <div className="absolute right-0 mt-2 w-56 bg-white rounded-xl shadow-lg border border-slate-200 py-1 z-30 animate-in fade-in">
                <div className="px-4 py-3 border-b border-slate-100">
                  <p className="text-xs text-slate-400">Signed in as</p>
                  <p className="text-sm font-semibold text-slate-800 truncate">
                    {user?.full_name}
                  </p>
                  <div className="mt-1">
                    <span
                      className={`inline-flex items-center gap-1 text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full border ${roleBadgeClass}`}
                    >
                      {user?.role_display || user?.role}
                    </span>
                  </div>
                </div>

                <div className="py-1">
                  <button
                    onClick={handleLogout}
                    className="w-full flex items-center gap-2 px-4 py-2 text-xs font-semibold text-red-600 hover:bg-red-50 transition cursor-pointer"
                  >
                    <LogOut size={14} />
                    <span>Log Out</span>
                  </button>
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </header>
  )
}
