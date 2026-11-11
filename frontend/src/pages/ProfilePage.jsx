/**
 * User Profile & Account Settings Page.
 *
 * Available to all authenticated roles (OWNER, MANAGER, SALESMAN, WAREHOUSE, ACCOUNTANT).
 * Supports viewing account metadata and updating editable profile fields
 * (first_name, last_name, phone_number) via PATCH /api/v1/auth/me/.
 */
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import {
  User,
  Mail,
  Phone,
  Shield,
  Calendar,
  Save,
  CheckCircle2,
  AlertCircle,
  LogOut,
  ArrowLeft,
  Loader2,
} from 'lucide-react'

const ROLE_STYLES = {
  OWNER: { bg: 'bg-emerald-50', text: 'text-emerald-800', border: 'border-emerald-300' },
  MANAGER: { bg: 'bg-blue-50', text: 'text-blue-800', border: 'border-blue-300' },
  SALESMAN: { bg: 'bg-amber-50', text: 'text-amber-800', border: 'border-amber-300' },
  WAREHOUSE: { bg: 'bg-purple-50', text: 'text-purple-800', border: 'border-purple-300' },
  ACCOUNTANT: { bg: 'bg-teal-50', text: 'text-teal-800', border: 'border-teal-300' },
}

export default function ProfilePage() {
  const { user, updateProfile, logout } = useAuth()
  const navigate = useNavigate()

  const [formData, setFormData] = useState({
    first_name: user?.first_name || '',
    last_name: user?.last_name || '',
    phone_number: user?.phone_number || '',
  })
  const [submitting, setSubmitting] = useState(false)
  const [successMsg, setSuccessMsg] = useState('')
  const [errorMsg, setErrorMsg] = useState('')

  const roleStyle = ROLE_STYLES[user?.role] || {
    bg: 'bg-slate-50',
    text: 'text-slate-800',
    border: 'border-slate-300',
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setSubmitting(true)
    setSuccessMsg('')
    setErrorMsg('')
    try {
      await updateProfile(formData)
      setSuccessMsg('Profile details updated successfully.')
    } catch (err) {
      setErrorMsg(
        err.response?.data?.detail ||
          (err.response?.data?.phone_number && err.response.data.phone_number[0]) ||
          'Failed to update profile.'
      )
    } finally {
      setSubmitting(false)
    }
  }

  const handleLogout = async () => {
    await logout()
    navigate('/login', { replace: true })
  }

  return (
    <div className="max-w-3xl mx-auto space-y-5 pb-12">
      {/* Back button & page title */}
      <div className="flex items-center justify-between">
        <button
          onClick={() => navigate(-1)}
          className="inline-flex items-center gap-1.5 text-xs sm:text-sm font-medium text-slate-600 hover:text-slate-900 transition-colors"
        >
          <ArrowLeft size={16} /> Back
        </button>
        <span
          className={`inline-flex items-center gap-1 text-xs font-bold uppercase tracking-wider px-3 py-1 rounded-full border ${roleStyle.bg} ${roleStyle.text} ${roleStyle.border}`}
        >
          <Shield size={12} />
          {user?.role_display || user?.role}
        </span>
      </div>

      {/* Main card */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
        {/* Header banner */}
        <div className="bg-gradient-to-r from-slate-900 to-slate-800 px-6 py-8 text-white">
          <div className="flex flex-col sm:flex-row items-center sm:items-start gap-4 text-center sm:text-left">
            <div className="flex items-center justify-center w-20 h-20 rounded-full bg-green-600 text-white font-bold text-2xl shadow-lg ring-4 ring-white/10 shrink-0">
              {user?.first_name ? user.first_name[0].toUpperCase() : <User size={32} />}
            </div>
            <div className="min-w-0">
              <h2 className="text-xl sm:text-2xl font-bold truncate">
                {user?.full_name || 'My Profile'}
              </h2>
              <p className="text-sm text-slate-300 mt-0.5 truncate">{user?.email}</p>
              <div className="mt-3 flex flex-wrap items-center justify-center sm:justify-start gap-2 text-xs text-slate-300">
                <span className="inline-flex items-center gap-1 bg-white/10 px-2.5 py-1 rounded-md">
                  <Mail size={12} /> {user?.email}
                </span>
                {user?.phone_number && (
                  <span className="inline-flex items-center gap-1 bg-white/10 px-2.5 py-1 rounded-md">
                    <Phone size={12} /> {user.phone_number}
                  </span>
                )}
                <span className="inline-flex items-center gap-1 bg-white/10 px-2.5 py-1 rounded-md">
                  <Calendar size={12} /> Member since{' '}
                  {user?.date_joined
                    ? new Date(user.date_joined).toLocaleDateString('en-AE', {
                        year: 'numeric',
                        month: 'short',
                        day: 'numeric',
                      })
                    : '2026'}
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* Form Body */}
        <div className="p-6">
          {successMsg && (
            <div className="mb-5 flex items-center gap-2 p-3 bg-green-50 border border-green-200 text-green-800 rounded-xl text-xs sm:text-sm">
              <CheckCircle2 size={16} className="shrink-0 text-green-600" />
              <span>{successMsg}</span>
            </div>
          )}

          {errorMsg && (
            <div className="mb-5 flex items-center gap-2 p-3 bg-red-50 border border-red-200 text-red-800 rounded-xl text-xs sm:text-sm">
              <AlertCircle size={16} className="shrink-0 text-red-600" />
              <span>{errorMsg}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <h3 className="text-sm font-semibold text-slate-900 border-b border-slate-100 pb-2">
              Personal Information
            </h3>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  First Name
                </label>
                <input
                  type="text"
                  required
                  value={formData.first_name}
                  onChange={(e) => setFormData({ ...formData, first_name: e.target.value })}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-green-500 focus:border-transparent"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Last Name
                </label>
                <input
                  type="text"
                  required
                  value={formData.last_name}
                  onChange={(e) => setFormData({ ...formData, last_name: e.target.value })}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-green-500 focus:border-transparent"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Phone Number
                </label>
                <input
                  type="tel"
                  placeholder="+971 50 123 4567"
                  value={formData.phone_number}
                  onChange={(e) => setFormData({ ...formData, phone_number: e.target.value })}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-green-500 focus:border-transparent"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Email Address (Read-only)
                </label>
                <input
                  type="email"
                  disabled
                  value={user?.email || ''}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 bg-slate-50 text-slate-500 text-sm cursor-not-allowed"
                />
              </div>
            </div>

            <div className="pt-2 flex flex-col sm:flex-row items-center justify-between gap-3 border-t border-slate-100 mt-6">
              <button
                type="submit"
                disabled={submitting}
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-green-600 hover:bg-green-700 text-white font-semibold text-sm shadow-sm transition-colors cursor-pointer"
              >
                {submitting ? (
                  <>
                    <Loader2 size={16} className="animate-spin" />
                    Saving...
                  </>
                ) : (
                  <>
                    <Save size={16} />
                    Save Changes
                  </>
                )}
              </button>

              <button
                type="button"
                onClick={handleLogout}
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl border border-red-200 bg-red-50 hover:bg-red-100 text-red-700 font-medium text-sm transition-colors cursor-pointer"
              >
                <LogOut size={16} />
                Log Out of Account
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  )
}
