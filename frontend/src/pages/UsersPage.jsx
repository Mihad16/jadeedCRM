/**
 * User Management Page for Owner and Manager roles.
 */
import { useState, useEffect, useCallback } from 'react'
import { useAuth } from '../context/AuthContext'
import { authApi } from '../api/auth'
import {
  Users,
  UserPlus,
  Search,
  Shield,
  Trash2,
  CheckCircle,
  XCircle,
  AlertCircle,
  Loader2,
  X,
  Eye,
  EyeOff,
} from 'lucide-react'

const ROLE_BADGES = {
  OWNER: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  MANAGER: 'bg-blue-50 text-blue-700 border-blue-200',
  SALESMAN: 'bg-amber-50 text-amber-700 border-amber-200',
  WAREHOUSE: 'bg-purple-50 text-purple-700 border-purple-200',
  ACCOUNTANT: 'bg-teal-50 text-teal-700 border-teal-200',
}

export default function UsersPage() {
  const { user: currentUser, isOwner, isManager } = useAuth()
  const [users, setUsers] = useState([])
  const [loading, setLoading] = useState(true)
  const [searchTerm, setSearchTerm] = useState('')
  const [roleFilter, setRoleFilter] = useState('ALL')
  const [errorMessage, setErrorMessage] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  // Modal state
  const [isModalOpen, setIsModalOpen] = useState(false)
  const [formData, setFormData] = useState({
    email: '',
    password: '',
    confirm_password: '',
    first_name: '',
    last_name: '',
    role: 'SALESMAN',
    phone_number: '',
  })
  const [showPassword, setShowPassword] = useState(false)
  const [showConfirmPassword, setShowConfirmPassword] = useState(false)
  const [formErrors, setFormErrors] = useState({})
  const [submitting, setSubmitting] = useState(false)

  const fetchUsers = useCallback(async () => {
    try {
      setLoading(true)
      const data = await authApi.listUsers()
      setUsers(data)
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to load user list.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchUsers()
  }, [fetchUsers])

  const handleOpenCreateModal = () => {
    setFormData({
      email: '',
      password: '',
      confirm_password: '',
      first_name: '',
      last_name: '',
      role: 'SALESMAN',
      phone_number: '',
    })
    setShowPassword(false)
    setShowConfirmPassword(false)
    setFormErrors({})
    setIsModalOpen(true)
    setErrorMessage('')
    setSuccessMessage('')
  }

  const handleCreateUser = async (e) => {
    e.preventDefault()
    setErrorMessage('')
    const errors = {}

    if (formData.password !== formData.confirm_password) {
      errors.confirm_password = 'Passwords do not match.'
    }
    if (formData.password.length < 8) {
      errors.password = 'Password must be at least 8 characters long.'
    }

    if (Object.keys(errors).length > 0) {
      setFormErrors(errors)
      setErrorMessage('Please fix the errors below.')
      return
    }

    setSubmitting(true)
    setFormErrors({})

    try {
      const payload = {
        email: formData.email.trim().toLowerCase(),
        password: formData.password, // Do NOT trim or modify password
        first_name: formData.first_name.trim(),
        last_name: formData.last_name.trim(),
        role: formData.role,
        phone_number: formData.phone_number.trim(),
      }
      await authApi.createUser(payload)
      setSuccessMessage(`User ${payload.email} created successfully!`)
      setIsModalOpen(false)
      fetchUsers()
    } catch (err) {
      const errData = err.response?.data
      let msg = 'Failed to create user.'
      if (errData) {
        if (typeof errData === 'string') msg = errData
        else if (errData.detail) msg = errData.detail
        else if (errData.role) msg = Array.isArray(errData.role) ? errData.role[0] : errData.role
        else if (errData.email) msg = Array.isArray(errData.email) ? errData.email[0] : errData.email
        else if (errData.password) msg = Array.isArray(errData.password) ? errData.password[0] : errData.password
      }
      setErrorMessage(msg)
    } finally {
      setSubmitting(false)
    }
  }

  const handleDeleteUser = async (userToDelete) => {
    if (userToDelete.id === currentUser.id) {
      alert('You cannot delete your own account.')
      return
    }

    if (!confirm(`Are you sure you want to delete user ${userToDelete.email}?`)) {
      return
    }

    try {
      await authApi.deleteUser(userToDelete.id)
      setSuccessMessage(`User ${userToDelete.email} deleted successfully.`)
      fetchUsers()
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to delete user.')
    }
  }

  const filteredUsers = users.filter((u) => {
    const matchesSearch =
      u.email.toLowerCase().includes(searchTerm.toLowerCase()) ||
      u.full_name?.toLowerCase().includes(searchTerm.toLowerCase()) ||
      u.phone_number?.includes(searchTerm)
    const matchesRole = roleFilter === 'ALL' || u.role === roleFilter
    return matchesSearch && matchesRole
  })

  // Role choices allowed to be assigned in modal:
  // Owner can assign all 5. Manager can only assign SALESMAN, WAREHOUSE, ACCOUNTANT.
  const allowedRolesToCreate = isOwner
    ? ['OWNER', 'MANAGER', 'SALESMAN', 'WAREHOUSE', 'ACCOUNTANT']
    : ['SALESMAN', 'WAREHOUSE', 'ACCOUNTANT']

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 flex items-center gap-2">
            <Users className="text-green-600" size={22} />
            User Management & Access Control
          </h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Manage employee accounts, assign CRM roles, and configure system permissions.
          </p>
        </div>
        <button
          onClick={handleOpenCreateModal}
          className="inline-flex items-center gap-2 px-4 py-2 bg-green-600 hover:bg-green-700 text-white text-sm font-semibold rounded-lg shadow-sm transition cursor-pointer"
        >
          <UserPlus size={16} /> Add Staff User
        </button>
      </div>

      {/* Notifications */}
      {errorMessage && (
        <div className="p-3.5 rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm flex items-center gap-2">
          <AlertCircle size={18} />
          <span>{errorMessage}</span>
        </div>
      )}
      {successMessage && (
        <div className="p-3.5 rounded-lg bg-green-50 border border-green-200 text-green-700 text-sm flex items-center gap-2">
          <CheckCircle size={18} />
          <span>{successMessage}</span>
        </div>
      )}

      {/* Filter and Search Bar */}
      <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search size={16} className="absolute left-3 top-3 text-slate-400" />
          <input
            type="text"
            placeholder="Search staff by name, email, or phone..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full pl-9 pr-3 py-2 border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-green-500"
          />
        </div>
        <div className="flex items-center gap-2">
          <label className="text-xs font-medium text-slate-500 shrink-0">Filter Role:</label>
          <select
            value={roleFilter}
            onChange={(e) => setRoleFilter(e.target.value)}
            className="border border-slate-200 rounded-lg text-sm px-3 py-2 bg-white focus:outline-none focus:ring-2 focus:ring-green-500"
          >
            <option value="ALL">All Roles</option>
            <option value="OWNER">Owner</option>
            <option value="MANAGER">Manager</option>
            <option value="SALESMAN">Salesman</option>
            <option value="WAREHOUSE">Warehouse</option>
            <option value="ACCOUNTANT">Accountant</option>
          </select>
        </div>
      </div>

      {/* Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        {loading ? (
          <div className="p-12 text-center text-slate-500">
            <Loader2 size={24} className="animate-spin mx-auto mb-2 text-green-600" />
            <p className="text-sm">Loading staff members...</p>
          </div>
        ) : filteredUsers.length === 0 ? (
          <div className="p-12 text-center text-slate-500">
            <Users size={32} className="mx-auto mb-2 text-slate-300" />
            <p className="text-sm">No users found matching your search.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-sm">
              <thead>
                <tr className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-500 uppercase tracking-wider">
                  <th className="px-5 py-3">User</th>
                  <th className="px-5 py-3">Role</th>
                  <th className="px-5 py-3">Contact</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredUsers.map((u) => {
                  const canDelete =
                    u.id !== currentUser.id &&
                    (isOwner || (isManager && !['OWNER', 'MANAGER'].includes(u.role)))

                  return (
                    <tr key={u.id} className="hover:bg-slate-50 transition-colors">
                      <td className="px-5 py-3.5">
                        <div className="font-semibold text-slate-900">{u.full_name}</div>
                        <div className="text-xs text-slate-500">{u.email}</div>
                      </td>
                      <td className="px-5 py-3.5">
                        <span
                          className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium border ${
                            ROLE_BADGES[u.role] || 'bg-slate-50 text-slate-700 border-slate-200'
                          }`}
                        >
                          <Shield size={11} /> {u.role_display || u.role}
                        </span>
                      </td>
                      <td className="px-5 py-3.5 text-xs text-slate-600">
                        {u.phone_number || <span className="text-slate-400">—</span>}
                      </td>
                      <td className="px-5 py-3.5">
                        {u.is_active ? (
                          <span className="inline-flex items-center gap-1 text-xs text-emerald-700 font-medium">
                            <CheckCircle size={13} className="text-emerald-500" /> Active
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-xs text-slate-400 font-medium">
                            <XCircle size={13} className="text-slate-400" /> Inactive
                          </span>
                        )}
                      </td>
                      <td className="px-5 py-3.5 text-right">
                        {canDelete ? (
                          <button
                            onClick={() => handleDeleteUser(u)}
                            title="Delete User"
                            className="text-red-500 hover:text-red-700 p-1.5 rounded-lg hover:bg-red-50 transition cursor-pointer"
                          >
                            <Trash2 size={16} />
                          </button>
                        ) : (
                          <span className="text-xs text-slate-400 italic">Protected</span>
                        )}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Create User Modal */}
      {isModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="bg-white rounded-2xl shadow-xl max-w-lg w-full p-6 relative">
            <button
              onClick={() => setIsModalOpen(false)}
              className="absolute top-4 right-4 text-slate-400 hover:text-slate-600"
            >
              <X size={20} />
            </button>
            <h2 className="text-lg font-bold text-slate-900 mb-1">Create Staff User</h2>
            <p className="text-xs text-slate-500 mb-4">
              Add a new staff member with operational access credentials.
            </p>

            <form onSubmit={handleCreateUser} className="space-y-4" autoComplete="off">
              {errorMessage && (
                <div className="p-3 rounded-xl bg-red-500/10 border border-red-500/20 text-red-600 flex items-start gap-2.5 text-xs animate-in fade-in">
                  <AlertCircle size={16} className="shrink-0 mt-0.5" />
                  <span>{errorMessage}</span>
                </div>
              )}

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    First Name
                  </label>
                  <input
                    type="text"
                    required
                    value={formData.first_name}
                    onChange={(e) => setFormData({ ...formData, first_name: e.target.value })}
                    placeholder="e.g. Tariq"
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-green-500"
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
                    placeholder="e.g. Mansoor"
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-green-500"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Email Address
                </label>
                <input
                  type="email"
                  required
                  value={formData.email}
                  onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                  placeholder="staff@jadeed.ae"
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-green-500"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Initial Password
                  </label>
                  <div className="relative">
                    <input
                      type={showPassword ? 'text' : 'password'}
                      autoComplete="new-password"
                      required
                      value={formData.password}
                      onChange={(e) => {
                        setFormData({ ...formData, password: e.target.value })
                        if (formErrors.password) setFormErrors({ ...formErrors, password: null })
                      }}
                      placeholder="At least 8 characters"
                      className={`w-full pl-3 pr-10 py-2 border rounded-lg text-sm focus:outline-none focus:ring-2 ${
                        formErrors.password ? 'border-red-400 focus:ring-red-400' : 'border-slate-300 focus:ring-green-500'
                      }`}
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword(!showPassword)}
                      className="absolute inset-y-0 right-0 pr-3 flex items-center text-slate-400 hover:text-slate-600 focus:outline-none cursor-pointer"
                      aria-label={showPassword ? 'Hide password' : 'Show password'}
                    >
                      {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                    </button>
                  </div>
                  {formErrors.password && (
                    <p className="text-xs text-red-500 mt-1">{formErrors.password}</p>
                  )}
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Confirm Password
                  </label>
                  <div className="relative">
                    <input
                      type={showConfirmPassword ? 'text' : 'password'}
                      autoComplete="new-password"
                      required
                      value={formData.confirm_password}
                      onChange={(e) => {
                        setFormData({ ...formData, confirm_password: e.target.value })
                        if (formErrors.confirm_password) setFormErrors({ ...formErrors, confirm_password: null })
                      }}
                      placeholder="Re-type password"
                      className={`w-full pl-3 pr-10 py-2 border rounded-lg text-sm focus:outline-none focus:ring-2 ${
                        formErrors.confirm_password ? 'border-red-400 focus:ring-red-400' : 'border-slate-300 focus:ring-green-500'
                      }`}
                    />
                    <button
                      type="button"
                      onClick={() => setShowConfirmPassword(!showConfirmPassword)}
                      className="absolute inset-y-0 right-0 pr-3 flex items-center text-slate-400 hover:text-slate-600 focus:outline-none cursor-pointer"
                      aria-label={showConfirmPassword ? 'Hide password' : 'Show password'}
                    >
                      {showConfirmPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                    </button>
                  </div>
                  {formErrors.confirm_password && (
                    <p className="text-xs text-red-500 mt-1">{formErrors.confirm_password}</p>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Operational Role
                  </label>
                  <select
                    value={formData.role}
                    onChange={(e) => setFormData({ ...formData, role: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-green-500"
                  >
                    {allowedRolesToCreate.map((r) => (
                      <option key={r} value={r}>
                        {r.charAt(0) + r.slice(1).toLowerCase()}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Phone (UAE)
                  </label>
                  <input
                    type="text"
                    value={formData.phone_number}
                    onChange={(e) => setFormData({ ...formData, phone_number: e.target.value })}
                    placeholder="+971 50 ..."
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-green-500"
                  />
                </div>
              </div>

              <div className="flex items-center justify-end gap-3 pt-3">
                <button
                  type="button"
                  onClick={() => setIsModalOpen(false)}
                  className="px-4 py-2 border border-slate-300 text-slate-700 rounded-lg text-sm hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="px-4 py-2 bg-green-600 hover:bg-green-700 text-white rounded-lg text-sm font-semibold flex items-center gap-2 disabled:opacity-50 cursor-pointer"
                >
                  {submitting && <Loader2 size={16} className="animate-spin" />}
                  Create Account
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
