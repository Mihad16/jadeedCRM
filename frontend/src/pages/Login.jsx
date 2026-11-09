/**
 * Professional responsive login page for Jadeed Al Jazeera Egg Trading LLC.
 */
import { useState } from 'react'
import { useNavigate, useLocation } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import {
  Egg,
  Mail,
  Lock,
  Eye,
  EyeOff,
  AlertCircle,
  Loader2,
  ShieldCheck,
  CheckCircle2,
} from 'lucide-react'

// Demo account shortcuts for quick testing across all 5 roles
const DEMO_PRESETS = [
  { label: 'Owner', role: 'OWNER', email: 'owner@jadeed.ae', pass: 'OwnerPassword123!', color: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  { label: 'Manager', role: 'MANAGER', email: 'manager@jadeed.ae', pass: 'ManagerPassword123!', color: 'bg-blue-50 text-blue-700 border-blue-200' },
  { label: 'Salesman', role: 'SALESMAN', email: 'salesman@jadeed.ae', pass: 'SalesmanPassword123!', color: 'bg-amber-50 text-amber-700 border-amber-200' },
  { label: 'Warehouse', role: 'WAREHOUSE', email: 'warehouse@jadeed.ae', pass: 'WarehousePassword123!', color: 'bg-purple-50 text-purple-700 border-purple-200' },
  { label: 'Accountant', role: 'ACCOUNTANT', email: 'accountant@jadeed.ae', pass: 'AccountantPassword123!', color: 'bg-teal-50 text-teal-700 border-teal-200' },
]

export default function Login() {
  const navigate = useNavigate()
  const location = useLocation()
  const { login } = useAuth()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [isLoading, setIsLoading] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')

  const from = location.state?.from?.pathname || '/'

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!email || !password) {
      setErrorMessage('Please enter both your email address and password.')
      return
    }

    setIsLoading(true)
    setErrorMessage('')

    const result = await login(email, password)
    setIsLoading(false)

    if (result.success) {
      navigate(from, { replace: true })
    } else {
      setErrorMessage(result.error)
    }
  }

  const handleSelectDemo = (preset) => {
    setEmail(preset.email)
    setPassword(preset.pass)
    setErrorMessage('')
  }

  return (
    <div className="min-h-screen flex flex-col justify-center bg-slate-900 py-12 sm:px-6 lg:px-8 relative overflow-hidden">
      {/* Background ambient accents */}
      <div className="absolute -top-40 -right-40 w-96 h-96 bg-green-600/10 rounded-full blur-3xl pointer-events-none" />
      <div className="absolute -bottom-40 -left-40 w-96 h-96 bg-emerald-600/10 rounded-full blur-3xl pointer-events-none" />

      <div className="sm:mx-auto sm:w-full sm:max-w-md relative z-10 px-4">
        {/* Company Branding */}
        <div className="text-center mb-6">
          <div className="inline-flex items-center justify-center w-14 h-14 rounded-2xl bg-green-600 shadow-lg shadow-green-600/30 text-white mb-3">
            <Egg size={32} />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-white">
            Jadeed Al Jazeera
          </h1>
          <p className="text-xs uppercase tracking-wider font-semibold text-green-400 mt-1">
            Egg Trading LLC · CRM Portal
          </p>
          <p className="text-sm text-slate-400 mt-2">
            Secure Role-Based Staff Sign-in
          </p>
        </div>

        {/* Card */}
        <div className="bg-slate-800/90 border border-slate-700/80 shadow-2xl rounded-2xl p-6 sm:p-8 backdrop-blur-sm">
          {/* Error Banner */}
          {errorMessage && (
            <div className="mb-5 p-3.5 rounded-xl bg-red-500/10 border border-red-500/20 text-red-400 flex items-start gap-3 text-sm animate-in fade-in">
              <AlertCircle size={18} className="shrink-0 mt-0.5" />
              <span>{errorMessage}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-5">
            {/* Email Field */}
            <div>
              <label
                htmlFor="email"
                className="block text-xs font-semibold uppercase tracking-wider text-slate-300 mb-2"
              >
                Work Email
              </label>
              <div className="relative rounded-xl shadow-sm">
                <div className="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none text-slate-400">
                  <Mail size={18} />
                </div>
                <input
                  id="email"
                  type="email"
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@jadeed.ae"
                  className="block w-full pl-10 pr-3.5 py-2.5 rounded-xl border border-slate-700 bg-slate-900/80 text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-green-500 focus:border-green-500 text-sm transition-colors"
                />
              </div>
            </div>

            {/* Password Field */}
            <div>
              <label
                htmlFor="password"
                className="block text-xs font-semibold uppercase tracking-wider text-slate-300 mb-2"
              >
                Password
              </label>
              <div className="relative rounded-xl shadow-sm">
                <div className="absolute inset-y-0 left-0 pl-3.5 flex items-center pointer-events-none text-slate-400">
                  <Lock size={18} />
                </div>
                <input
                  id="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••••••"
                  className="block w-full pl-10 pr-11 py-2.5 rounded-xl border border-slate-700 bg-slate-900/80 text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-green-500 focus:border-green-500 text-sm transition-colors"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute inset-y-0 right-0 pr-3.5 flex items-center text-slate-400 hover:text-slate-200 focus:outline-none"
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </div>
            </div>

            {/* Submit Button */}
            <button
              type="submit"
              disabled={isLoading}
              className="w-full flex items-center justify-center gap-2 py-3 px-4 rounded-xl text-sm font-semibold text-white bg-green-600 hover:bg-green-500 active:bg-green-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-offset-slate-900 focus:ring-green-500 shadow-lg shadow-green-600/30 transition-all disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
            >
              {isLoading ? (
                <>
                  <Loader2 size={18} className="animate-spin" />
                  <span>Signing In...</span>
                </>
              ) : (
                <>
                  <ShieldCheck size={18} />
                  <span>Sign In</span>
                </>
              )}
            </button>
          </form>

          {/* Quick Demo Switcher */}
          <div className="mt-6 pt-5 border-t border-slate-700/80">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2.5 text-center">
              Quick Sign-in (Demo Accounts)
            </p>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
              {DEMO_PRESETS.map((preset) => (
                <button
                  key={preset.role}
                  type="button"
                  onClick={() => handleSelectDemo(preset)}
                  className={`text-xs px-2.5 py-1.5 rounded-lg border font-medium flex items-center justify-center gap-1 transition hover:opacity-90 active:scale-95 cursor-pointer ${
                    email === preset.email
                      ? 'ring-2 ring-green-500 bg-green-950 text-green-300 border-green-600'
                      : 'bg-slate-900/60 border-slate-700 text-slate-300 hover:bg-slate-700/60'
                  }`}
                >
                  {email === preset.email && <CheckCircle2 size={12} className="text-green-400" />}
                  <span>{preset.label}</span>
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Security Notice Footer */}
        <div className="text-center mt-6 text-xs text-slate-500">
          <p>Protected by Django JWT Role-Based Access Control</p>
          <p className="mt-1">Public registration is strictly disabled.</p>
        </div>
      </div>
    </div>
  )
}
