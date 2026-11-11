/**
 * Compact Mobile Header for Salesmen — Jadeed Al Jazeera CRM.
 *
 * Designed for screen widths < 768px:
 *  - High visual density without clutter
 *  - Current page title indicator
 *  - 1-tap shortcut to salesman profile
 */
import { Link } from 'react-router-dom'
import { Egg, User } from 'lucide-react'
import { useAuth } from '../../context/AuthContext'

export default function SalesmanMobileHeader({ title = 'Salesman' }) {
  const { user } = useAuth()

  return (
    <header className="sticky top-0 z-30 flex items-center justify-between h-14 px-3.5 bg-white/95 backdrop-blur-md border-b border-slate-200 md:hidden">
      {/* Brand title */}
      <Link to="/" className="flex items-center gap-2">
        <div className="flex items-center justify-center w-8 h-8 rounded-lg bg-green-600 text-white shadow-xs">
          <Egg size={18} />
        </div>
        <div className="leading-tight">
          <p className="text-sm font-bold text-slate-900 leading-none">Jadeed</p>
          <span className="text-[10px] font-bold text-amber-600 uppercase tracking-wider">
            Van Route
          </span>
        </div>
      </Link>

      {/* Center: Current view title pill */}
      <div className="max-w-[150px] truncate">
        <span className="text-xs font-semibold text-slate-700 bg-slate-100 px-2.5 py-1 rounded-full">
          {title}
        </span>
      </div>

      {/* Right: Profile shortcut */}
      <Link
        to="/profile"
        className="flex items-center justify-center w-8 h-8 rounded-full bg-slate-100 hover:bg-slate-200 text-slate-700 transition"
        title="My Profile"
      >
        {user?.first_name ? (
          <span className="text-xs font-bold text-green-700">
            {user.first_name[0].toUpperCase()}
          </span>
        ) : (
          <User size={16} />
        )}
      </Link>
    </header>
  )
}
