/**
 * Reusable searchable selection dropdowns for Jadeed Al Jazeera CRM.
 *
 * Exports:
 *  - SearchableSelect: Generic searchable dropdown with loading, empty, and error states.
 *  - SupplierSelect: Centralized Supplier selector (defaults to active suppliers only).
 *  - CustomerSelect: Centralized Customer selector (defaults to active customers only).
 */
import { useState, useEffect, useRef, useMemo, useCallback } from 'react'
import { Search, ChevronDown, X, Loader2, AlertCircle, RefreshCw, Check } from 'lucide-react'
import { supplierApi } from '../../api/suppliers'
import { customerApi } from '../../api/customers'

export function SearchableSelect({
  value = '',
  onChange,
  options = [],
  fetchOptions = null,
  getOptionValue = (item) => item?.id ?? '',
  getOptionLabel = (item) => item?.name ?? '',
  getOptionSubtext = () => '',
  getSearchText = (item) => `${item?.name || ''} ${item?.phone || ''}`,
  placeholder = 'Select an option...',
  searchPlaceholder = 'Search by name, code, or phone...',
  emptyText = 'No matching records found.',
  allowClear = false,
  clearLabel = 'All',
  disabled = false,
  loading: externalLoading = false,
  error: externalError = '',
  className = '',
  triggerClassName = '',
  ariaLabel,
}) {
  const [isOpen, setIsOpen] = useState(false)
  const [searchTerm, setSearchTerm] = useState('')
  const [internalOptions, setInternalOptions] = useState([])
  const [internalLoading, setInternalLoading] = useState(false)
  const [internalError, setInternalError] = useState('')
  const containerRef = useRef(null)
  const inputRef = useRef(null)

  const usesAsync = typeof fetchOptions === 'function'
  const activeOptions = usesAsync ? internalOptions : options
  const isLoading = externalLoading || internalLoading
  const errorMsg = externalError || internalError

  const loadAsyncOptions = useCallback(
    async (query = '') => {
      if (!usesAsync) return
      try {
        setInternalLoading(true)
        setInternalError('')
        const data = await fetchOptions(query)
        setInternalOptions(Array.isArray(data) ? data : data?.results || [])
      } catch (err) {
        setInternalError(err?.response?.data?.detail || 'Failed to load options.')
      } finally {
        setInternalLoading(false)
      }
    },
    [usesAsync, fetchOptions]
  )

  // Initial load for async mode (so selected label is resolved even before opening)
  useEffect(() => {
    if (usesAsync) {
      loadAsyncOptions('')
    }
  }, [usesAsync, loadAsyncOptions])

  // Debounced server search when dropdown is open in async mode
  useEffect(() => {
    if (!usesAsync || !isOpen) return
    const timer = setTimeout(() => {
      loadAsyncOptions(searchTerm.trim())
    }, 200)
    return () => clearTimeout(timer)
  }, [usesAsync, isOpen, searchTerm, loadAsyncOptions])

  // Close on click outside or Escape
  useEffect(() => {
    if (!isOpen) return
    const handleClickOutside = (e) => {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setIsOpen(false)
      }
    }
    const handleKeyDown = (e) => {
      if (e.key === 'Escape') {
        setIsOpen(false)
      }
    }
    document.addEventListener('mousedown', handleClickOutside)
    document.addEventListener('keydown', handleKeyDown)
    return () => {
      document.removeEventListener('mousedown', handleClickOutside)
      document.removeEventListener('keydown', handleKeyDown)
    }
  }, [isOpen])

  // Focus search input when opening
  useEffect(() => {
    if (isOpen && inputRef.current) {
      setTimeout(() => inputRef.current?.focus(), 10)
    } else if (!isOpen) {
      setSearchTerm('')
    }
  }, [isOpen])

  const selectedOption = useMemo(() => {
    if (value === '' || value === null || value === undefined) return null
    return activeOptions.find((item) => String(getOptionValue(item)) === String(value)) || null
  }, [activeOptions, value, getOptionValue])

  const filteredOptions = useMemo(() => {
    if (usesAsync) return activeOptions
    const term = searchTerm.trim().toLowerCase()
    if (!term) return activeOptions
    return activeOptions.filter((item) =>
      String(getSearchText(item) || '').toLowerCase().includes(term)
    )
  }, [usesAsync, activeOptions, searchTerm, getSearchText])

  const handleSelect = (item) => {
    const val = item ? getOptionValue(item) : ''
    onChange?.(val, item || null)
    setIsOpen(false)
  }

  return (
    <div ref={containerRef} className={`relative ${className}`}>
      <button
        type="button"
        disabled={disabled}
        aria-label={ariaLabel || placeholder}
        aria-expanded={isOpen}
        onClick={() => !disabled && setIsOpen((prev) => !prev)}
        className={`w-full flex items-center justify-between gap-2 px-3 py-2.5 text-left text-sm bg-white border rounded-lg transition focus:outline-none focus:ring-2 focus:ring-blue-500 ${
          disabled
            ? 'bg-slate-100 text-slate-500 border-slate-200 cursor-not-allowed'
            : 'border-slate-300 hover:border-slate-400 cursor-pointer text-slate-900'
        } ${triggerClassName}`}
      >
        <span className="truncate flex-1">
          {selectedOption ? (
            <span className="font-medium text-slate-900">{getOptionLabel(selectedOption)}</span>
          ) : (
            <span className="text-slate-400">{placeholder}</span>
          )}
        </span>
        <span className="flex items-center gap-1 shrink-0">
          {allowClear && value && !disabled && (
            <span
              role="button"
              tabIndex={0}
              aria-label="Clear selection"
              onClick={(e) => {
                e.stopPropagation()
                handleSelect(null)
              }}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.stopPropagation()
                  handleSelect(null)
                }
              }}
              className="p-0.5 rounded hover:bg-slate-100 text-slate-400 hover:text-slate-600"
            >
              <X size={14} />
            </span>
          )}
          <ChevronDown
            size={16}
            className={`text-slate-400 transition-transform ${isOpen ? 'rotate-180' : ''}`}
          />
        </span>
      </button>

      {isOpen && (
        <div className="absolute z-50 mt-1 w-full bg-white border border-slate-200 rounded-xl shadow-xl overflow-hidden">
          {/* Search Input */}
          <div className="p-2 border-b border-slate-100 bg-slate-50">
            <div className="relative">
              <Search size={15} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                ref={inputRef}
                type="text"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder={searchPlaceholder}
                className="w-full pl-8 pr-7 py-2 text-sm bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 text-slate-900"
              />
              {searchTerm && (
                <button
                  type="button"
                  onClick={() => setSearchTerm('')}
                  className="absolute right-2 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                  aria-label="Clear search"
                >
                  <X size={14} />
                </button>
              )}
            </div>
          </div>

          {/* Options List */}
          <div className="max-h-64 overflow-y-auto divide-y divide-slate-50">
            {allowClear && (
              <button
                type="button"
                onClick={() => handleSelect(null)}
                className={`w-full px-3 py-2 text-left text-sm flex items-center justify-between hover:bg-slate-50 ${
                  !value ? 'bg-blue-50 text-blue-700 font-medium' : 'text-slate-600'
                }`}
              >
                <span>{clearLabel}</span>
                {!value && <Check size={14} className="text-blue-600" />}
              </button>
            )}

            {isLoading ? (
              <div className="flex items-center justify-center gap-2 py-6 text-sm text-slate-500">
                <Loader2 size={16} className="animate-spin text-blue-600" />
                <span>Searching...</span>
              </div>
            ) : errorMsg ? (
              <div className="p-4 text-center space-y-2">
                <div className="flex items-center justify-center gap-1.5 text-sm text-red-600">
                  <AlertCircle size={15} />
                  <span>{errorMsg}</span>
                </div>
                {usesAsync && (
                  <button
                    type="button"
                    onClick={() => loadAsyncOptions(searchTerm.trim())}
                    className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-medium text-blue-700 bg-blue-50 rounded-md hover:bg-blue-100"
                  >
                    <RefreshCw size={12} /> Retry
                  </button>
                )}
              </div>
            ) : filteredOptions.length === 0 ? (
              <div className="py-6 px-3 text-center text-sm text-slate-400">{emptyText}</div>
            ) : (
              filteredOptions.map((item) => {
                const optVal = getOptionValue(item)
                const isSelected = String(optVal) === String(value)
                const subtext = getOptionSubtext(item)
                return (
                  <button
                    key={optVal}
                    type="button"
                    onClick={() => handleSelect(item)}
                    className={`w-full px-3 py-2.5 text-left transition flex items-start justify-between gap-2 hover:bg-blue-50/70 ${
                      isSelected ? 'bg-blue-50' : ''
                    }`}
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2">
                        <span
                          className={`text-sm truncate ${
                            isSelected ? 'font-semibold text-blue-800' : 'font-medium text-slate-900'
                          }`}
                        >
                          {getOptionLabel(item)}
                        </span>
                        {item?.is_active === false && (
                          <span className="shrink-0 px-1.5 py-0.5 text-[10px] font-semibold uppercase rounded bg-slate-200 text-slate-600">
                            Inactive
                          </span>
                        )}
                      </div>
                      {subtext && (
                        <p className="text-xs text-slate-500 truncate mt-0.5">{subtext}</p>
                      )}
                    </div>
                    {isSelected && <Check size={15} className="text-blue-600 shrink-0 mt-0.5" />}
                  </button>
                )
              })
            )}
          </div>
        </div>
      )}
    </div>
  )
}

export function SupplierSelect({
  value,
  onChange,
  suppliers: providedSuppliers = null,
  includeInactive = false,
  placeholder = 'Select supplier...',
  allowClear = false,
  clearLabel = 'All Suppliers',
  disabled = false,
  className = '',
  triggerClassName = '',
}) {
  const fetchSuppliers = useCallback(
    async (search) => {
      const params = {}
      if (!includeInactive) params.is_active = true
      if (search) params.search = search
      return supplierApi.getSuppliers(params)
    },
    [includeInactive]
  )

  const filteredProvided = useMemo(() => {
    if (!Array.isArray(providedSuppliers)) return null
    if (includeInactive) return providedSuppliers
    return providedSuppliers.filter((s) => s.is_active !== false || String(s.id) === String(value))
  }, [providedSuppliers, includeInactive, value])

  return (
    <SearchableSelect
      value={value}
      onChange={onChange}
      options={filteredProvided || []}
      fetchOptions={filteredProvided ? null : fetchSuppliers}
      getOptionValue={(s) => s.id}
      getOptionLabel={(s) => `${s.name} (${s.supplier_code || 'SUP'})`}
      getOptionSubtext={(s) =>
        [s.phone, s.country || s.city, s.trn ? `TRN: ${s.trn}` : ''].filter(Boolean).join(' • ')
      }
      getSearchText={(s) =>
        `${s.name || ''} ${s.supplier_code || ''} ${s.phone || ''} ${s.contact_person || ''} ${s.country || ''} ${s.city || ''} ${s.trn || ''}`
      }
      placeholder={placeholder}
      searchPlaceholder="Search supplier by name, code, or phone..."
      emptyText="No matching active suppliers found."
      allowClear={allowClear}
      clearLabel={clearLabel}
      disabled={disabled}
      className={className}
      triggerClassName={triggerClassName}
    />
  )
}

export function CustomerSelect({
  value,
  onChange,
  customers: providedCustomers = null,
  includeInactive = false,
  placeholder = 'Select customer...',
  allowClear = false,
  clearLabel = 'All Customers',
  disabled = false,
  className = '',
  triggerClassName = '',
}) {
  const fetchCustomers = useCallback(
    async (search) => {
      const params = {}
      if (!includeInactive) params.is_active = true
      if (search) params.search = search
      return customerApi.getCustomers(params)
    },
    [includeInactive]
  )

  const filteredProvided = useMemo(() => {
    if (!Array.isArray(providedCustomers)) return null
    if (includeInactive) return providedCustomers
    return providedCustomers.filter((c) => c.is_active !== false || String(c.id) === String(value))
  }, [providedCustomers, includeInactive, value])

  return (
    <SearchableSelect
      value={value}
      onChange={onChange}
      options={filteredProvided || []}
      fetchOptions={filteredProvided ? null : fetchCustomers}
      getOptionValue={(c) => c.id}
      getOptionLabel={(c) => `${c.name} (${c.customer_code || 'CUS'})`}
      getOptionSubtext={(c) =>
        [c.phone, c.area, c.trn ? `TRN: ${c.trn}` : ''].filter(Boolean).join(' • ')
      }
      getSearchText={(c) =>
        `${c.name || ''} ${c.customer_code || ''} ${c.phone || ''} ${c.contact_person || ''} ${c.area || ''} ${c.trn || ''}`
      }
      placeholder={placeholder}
      searchPlaceholder="Search customer by name, code, or phone..."
      emptyText="No matching active customers found."
      allowClear={allowClear}
      clearLabel={clearLabel}
      disabled={disabled}
      className={className}
      triggerClassName={triggerClassName}
    />
  )
}

export default SearchableSelect
