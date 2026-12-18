/**
 * Integrated Origin Stock Workspace Panel for WarehouseStockPage.
 *
 * Implements inside Warehouse Stock:
 *  - Receive New Stock (12-field form with default Jadeed Al Jazeera warehouse)
 *  - Stock Balances (independent origin ledger, filtered by warehouse/country/supplier/brand/size/batch/expiry)
 *  - Stock History (immutable shipments + OWNER/MANAGER audited edit & reversal)
 *  - Country of Origin management
 *  - Origin Supplier management
 *  - Egg Brand / Product configuration
 *  - Egg Sizes / Grades configuration
 *  - Packaging Units configuration
 *  - Stock Adjustments (audit trail + shortcut to sales depot audit adjust)
 */
import { useState, useEffect, useCallback, useMemo } from 'react'
import { originStockApi } from '../../api/originStock'
import { supplierApi } from '../../api/suppliers'
import { SearchableSelect, SupplierSelect } from '../common/SearchableSelect'
import { useAuth } from '../../context/AuthContext'
import {
  Globe,
  Building2,
  Egg,
  PackagePlus,
  Search,
  Loader2,
  AlertCircle,
  CheckCircle,
  X,
  Edit2,
  Power,
  PowerOff,
  Plus,
  Layers,
  History,
  Filter,
  Tag,
  RotateCcw,
  ClipboardList,
  SlidersHorizontal,
  Factory,
} from 'lucide-react'

function extractErrorMessage(err, fallback = 'An unexpected error occurred.') {
  const data = err?.response?.data
  if (!data) return fallback
  if (typeof data === 'string') return data
  if (data.detail) return data.detail
  if (Array.isArray(data.non_field_errors) && data.non_field_errors.length > 0) {
    return data.non_field_errors[0]
  }
  const firstKey = Object.keys(data)[0]
  if (!firstKey) return fallback
  const val = data[firstKey]
  if (Array.isArray(val)) return val[0]
  if (typeof val === 'string') return val
  return fallback
}

function generateIdempotencyKey() {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID()
  }
  return `origin-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`
}

export default function OriginStockPanel({
  activeTab,
  setActiveTab,
  warehouses = [],
  onOpenSalesAdjust,
  onSummaryLoaded,
  onStartProductionFromBatch,
  onOriginDataChanged,
}) {
  const { isOwner, isManager, isWarehouse } = useAuth()
  const canManageCountries = isOwner || isManager
  const canManageSuppliers = isOwner
  const canManageBrands = isOwner || isManager
  const canManageGrades = isOwner || isManager
  const canManageUnits = isOwner || isManager
  const canReceiveStock = isOwner || isManager || isWarehouse
  const canEditShipments = isOwner || isManager
  const canAdjustSales = isOwner || isManager

  const [countries, setCountries] = useState([])
  const [suppliers, setSuppliers] = useState([])
  const [apSuppliers, setApSuppliers] = useState([])
  const [brandProducts, setBrandProducts] = useState([])
  const [eggGrades, setEggGrades] = useState([])
  const [packagingUnits, setPackagingUnits] = useState([])
  const [receipts, setReceipts] = useState([])
  const [adjustments, setAdjustments] = useState([])
  const [balanceData, setBalanceData] = useState({
    summary: {
      total_received_eggs: 0,
      total_adjusted_eggs: 0,
      total_consumed_eggs: 0,
      total_current_eggs: 0,
      total_eggs: 0,
      total_trays: 0,
      total_receipts: 0,
      countries_with_stock: 0,
      suppliers_with_stock: 0,
    },
    raw_batches: [],
    balances: [],
    by_country: [],
  })

  const [loading, setLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  // Balance Filters
  const [balFilterWarehouse, setBalFilterWarehouse] = useState('')
  const [balFilterCountry, setBalFilterCountry] = useState('')
  const [balFilterSupplier, setBalFilterSupplier] = useState('')
  const [balFilterBrand, setBalFilterBrand] = useState('')
  const [balFilterGrade, setBalFilterGrade] = useState('')
  const [balFilterBatch, setBalFilterBatch] = useState('')
  const [balFilterExpiry, setBalFilterExpiry] = useState('')
  const [balStatusFilter, setBalStatusFilter] = useState('all')

  // History Filters
  const [recSearch, setRecSearch] = useState('')
  const [recFilterWarehouse, setRecFilterWarehouse] = useState('')
  const [recFilterCountry, setRecFilterCountry] = useState('')
  const [recFilterSupplier, setRecFilterSupplier] = useState('')
  const [recFilterBrand, setRecFilterBrand] = useState('')
  const [recFilterGrade, setRecFilterGrade] = useState('')
  const [recFilterBatch, setRecFilterBatch] = useState('')
  const [recFilterExpiry, setRecFilterExpiry] = useState('')

  // Config Search
  const [countrySearch, setCountrySearch] = useState('')
  const [supplierSearch, setSupplierSearch] = useState('')
  const [supplierFilterCountry, setSupplierFilterCountry] = useState('')
  const [brandSearch, setBrandSearch] = useState('')

  // Modals: Country, Supplier, Brand, Grade, Packaging Unit
  const [isCountryModalOpen, setIsCountryModalOpen] = useState(false)
  const [editingCountry, setEditingCountry] = useState(null)
  const [countryForm, setCountryForm] = useState({ name: '', code: '', notes: '', is_active: true })
  const [countrySubmitting, setCountrySubmitting] = useState(false)
  const [countryModalError, setCountryModalError] = useState('')

  const [isSupplierModalOpen, setIsSupplierModalOpen] = useState(false)
  const [editingSupplier, setEditingSupplier] = useState(null)
  const [supplierForm, setSupplierForm] = useState({
    country: '',
    linked_supplier: '',
    supplier_code: '',
    name: '',
    contact_person: '',
    phone: '',
    email: '',
    address: '',
    notes: '',
    is_active: true,
  })
  const [supplierSubmitting, setSupplierSubmitting] = useState(false)
  const [supplierModalError, setSupplierModalError] = useState('')

  const [isBrandModalOpen, setIsBrandModalOpen] = useState(false)
  const [editingBrand, setEditingBrand] = useState(null)
  const [brandForm, setBrandForm] = useState({
    name: '',
    code: '',
    brand: '',
    description: '',
    is_active: true,
  })
  const [brandSubmitting, setBrandSubmitting] = useState(false)
  const [brandModalError, setBrandModalError] = useState('')

  const [isGradeModalOpen, setIsGradeModalOpen] = useState(false)
  const [editingGrade, setEditingGrade] = useState(null)
  const [gradeForm, setGradeForm] = useState({
    name: '',
    code: '',
    description: '',
    sort_order: 0,
    is_active: true,
  })
  const [gradeSubmitting, setGradeSubmitting] = useState(false)
  const [gradeModalError, setGradeModalError] = useState('')

  const [isUnitModalOpen, setIsUnitModalOpen] = useState(false)
  const [editingUnit, setEditingUnit] = useState(null)
  const [unitForm, setUnitForm] = useState({
    name: '',
    eggs_per_unit: '',
    description: '',
    sort_order: 0,
    is_active: true,
  })
  const [unitSubmitting, setUnitSubmitting] = useState(false)
  const [unitModalError, setUnitModalError] = useState('')

  // Receive New Stock Form (12 fields + idempotency_key)
  const [receiveForm, setReceiveForm] = useState({
    warehouse_id: '',
    country_id: '',
    supplier_id: '',
    brand_product_id: '',
    egg_grade_id: '',
    batch_reference: '',
    packaging_unit_id: '',
    eggs_per_unit: '',
    quantity: '',
    receipt_date: new Date().toISOString().split('T')[0],
    expiry_date: '',
    po_invoice_reference: '',
    notes: '',
    idempotency_key: generateIdempotencyKey(),
  })
  const [receiveSubmitting, setReceiveSubmitting] = useState(false)
  const [receiveFormError, setReceiveFormError] = useState('')

  // Edit Shipment Modal (OWNER/MANAGER)
  const [isEditShipmentOpen, setIsEditShipmentOpen] = useState(false)
  const [editingShipment, setEditingShipment] = useState(null)
  const [editShipmentForm, setEditShipmentForm] = useState({
    warehouse_id: '',
    country_id: '',
    supplier_id: '',
    brand_product_id: '',
    egg_grade_id: '',
    batch_reference: '',
    packaging_unit_id: '',
    quantity: '',
    receipt_date: '',
    expiry_date: '',
    po_invoice_reference: '',
    notes: '',
    reason: '',
  })
  const [editShipmentSubmitting, setEditShipmentSubmitting] = useState(false)
  const [editShipmentError, setEditShipmentError] = useState('')

  // Reverse Shipment Modal (OWNER/MANAGER)
  const [reversingShipment, setReversingShipment] = useState(null)
  const [reverseReason, setReverseReason] = useState('')
  const [reverseSubmitting, setReverseSubmitting] = useState(false)
  const [reverseError, setReverseError] = useState('')

  // Audit Drawer
  const [auditShipment, setAuditShipment] = useState(null)

  const loadOriginData = useCallback(async () => {
    setLoading(true)
    setErrorMessage('')
    try {
      const balanceParams = {
        include_inactive: balStatusFilter === 'active' ? 'false' : 'true',
      }
      if (balFilterWarehouse) balanceParams.warehouse_id = balFilterWarehouse
      if (balFilterCountry) balanceParams.country_id = balFilterCountry
      if (balFilterSupplier) balanceParams.supplier_id = balFilterSupplier
      if (balFilterBrand) balanceParams.brand_product_id = balFilterBrand
      if (balFilterGrade) balanceParams.egg_grade_id = balFilterGrade
      if (balFilterBatch.trim()) balanceParams.batch_reference = balFilterBatch.trim()
      if (balFilterExpiry) balanceParams.expiry_date = balFilterExpiry

      const receiptParams = {}
      if (recFilterWarehouse) receiptParams.warehouse_id = recFilterWarehouse
      if (recFilterCountry) receiptParams.country_id = recFilterCountry
      if (recFilterSupplier) receiptParams.supplier_id = recFilterSupplier
      if (recFilterBrand) receiptParams.brand_product_id = recFilterBrand
      if (recFilterGrade) receiptParams.egg_grade_id = recFilterGrade
      if (recFilterBatch.trim()) receiptParams.batch_reference = recFilterBatch.trim()
      if (recFilterExpiry) receiptParams.expiry_date = recFilterExpiry
      if (recSearch.trim()) receiptParams.search = recSearch.trim()

      const [countryList, supplierList, apSupList, brandList, gradeList, unitList, receiptList, adjList, balancesRes] =
        await Promise.all([
          originStockApi.getCountries(),
          originStockApi.getSuppliers(),
          supplierApi.getSuppliers().catch(() => []),
          originStockApi.getBrandProducts(),
          originStockApi.getEggGrades(),
          originStockApi.getPackagingUnits(),
          originStockApi.getReceipts(receiptParams),
          originStockApi.getAdjustments(),
          originStockApi.getBalances(balanceParams),
        ])

      setCountries(countryList)
      setSuppliers(supplierList)
      setApSuppliers(apSupList || [])
      setBrandProducts(brandList)
      setEggGrades(gradeList)
      setPackagingUnits(unitList)
      setReceipts(receiptList)
      setAdjustments(adjList)
      setBalanceData(balancesRes)
      onSummaryLoaded?.({
        summary: balancesRes.summary,
        activeCountries: countryList.filter((c) => c.is_active).length,
        activeSuppliers: supplierList.filter((s) => s.is_active).length,
        adjustmentCount: adjList.length,
      })
    } catch (err) {
      setErrorMessage(extractErrorMessage(err, 'Failed to load Origin Stock data.'))
    } finally {
      setLoading(false)
    }
  }, [
    balFilterWarehouse,
    balFilterCountry,
    balFilterSupplier,
    balFilterBrand,
    balFilterGrade,
    balFilterBatch,
    balFilterExpiry,
    balStatusFilter,
    recFilterWarehouse,
    recFilterCountry,
    recFilterSupplier,
    recFilterBrand,
    recFilterGrade,
    recFilterBatch,
    recFilterExpiry,
    recSearch,
    onSummaryLoaded,
  ])

  useEffect(() => {
    const timer = setTimeout(() => {
      loadOriginData()
    }, 150)
    return () => clearTimeout(timer)
  }, [loadOriginData])

  const activeWarehouses = useMemo(() => warehouses.filter((w) => w.is_active), [warehouses])
  const activeCountries = useMemo(() => countries.filter((c) => c.is_active), [countries])
  const activeBrands = useMemo(() => brandProducts.filter((b) => b.is_active), [brandProducts])
  const activeGrades = useMemo(() => eggGrades.filter((g) => g.is_active), [eggGrades])
  const activeUnits = useMemo(() => packagingUnits.filter((u) => u.is_active), [packagingUnits])

  const defaultWarehouseId = useMemo(() => {
    const jadeed = activeWarehouses.find((w) =>
      w.name.toLowerCase().includes('jadeed al jazeera')
    )
    return jadeed?.id || activeWarehouses[0]?.id || ''
  }, [activeWarehouses])

  // Populate initial defaults on Receive form once reference data arrives
  useEffect(() => {
    setReceiveForm((prev) => {
      const next = { ...prev }
      let changed = false
      if (!next.warehouse_id && defaultWarehouseId) {
        next.warehouse_id = defaultWarehouseId
        changed = true
      }
      if (!next.country_id && activeCountries[0]?.id) {
        next.country_id = activeCountries[0].id
        changed = true
      }
      if (!next.packaging_unit_id && activeUnits.length > 0) {
        const defUnit =
          activeUnits.find((u) => u.name === 'CARTON') ||
          activeUnits.find((u) => u.name === 'TRAY') ||
          activeUnits[0]
        next.packaging_unit_id = defUnit.id
        if (!next.eggs_per_unit) {
          next.eggs_per_unit = String(defUnit.eggs_per_unit)
        }
        changed = true
      }
      return changed ? next : prev
    })
  }, [defaultWarehouseId, activeCountries, suppliers, activeUnits])

  const editCountrySuppliers = useMemo(
    () =>
      suppliers.filter(
        (s) =>
          (s.is_active || (editingShipment && editingShipment.supplier === s.id)) &&
          (!editShipmentForm.country_id || s.country === editShipmentForm.country_id)
      ),
    [suppliers, editShipmentForm.country_id, editingShipment]
  )

  const filteredCountries = useMemo(() => {
    if (!countrySearch.trim()) return countries
    const term = countrySearch.trim().toLowerCase()
    return countries.filter(
      (c) => c.name.toLowerCase().includes(term) || (c.code && c.code.toLowerCase().includes(term))
    )
  }, [countries, countrySearch])

  const filteredSuppliers = useMemo(() => {
    return suppliers.filter((s) => {
      if (supplierFilterCountry && s.country !== supplierFilterCountry) return false
      if (!supplierSearch.trim()) return true
      const term = supplierSearch.trim().toLowerCase()
      return (
        s.name.toLowerCase().includes(term) ||
        s.supplier_code.toLowerCase().includes(term) ||
        s.country_name.toLowerCase().includes(term) ||
        (s.contact_person && s.contact_person.toLowerCase().includes(term))
      )
    })
  }, [suppliers, supplierFilterCountry, supplierSearch])

  const filteredBrands = useMemo(() => {
    if (!brandSearch.trim()) return brandProducts
    const term = brandSearch.trim().toLowerCase()
    return brandProducts.filter(
      (b) =>
        b.name.toLowerCase().includes(term) ||
        (b.code && b.code.toLowerCase().includes(term)) ||
        (b.brand && b.brand.toLowerCase().includes(term))
    )
  }, [brandProducts, brandSearch])

  // Country CRUD
  const openAddCountry = () => {
    setEditingCountry(null)
    setCountryForm({ name: '', code: '', notes: '', is_active: true })
    setCountryModalError('')
    setIsCountryModalOpen(true)
  }

  const openEditCountry = (country) => {
    setEditingCountry(country)
    setCountryForm({
      name: country.name,
      code: country.code || '',
      notes: country.notes || '',
      is_active: country.is_active,
    })
    setCountryModalError('')
    setIsCountryModalOpen(true)
  }

  const handleCountrySubmit = async (e) => {
    e.preventDefault()
    setCountrySubmitting(true)
    setCountryModalError('')
    setSuccessMessage('')
    try {
      if (editingCountry) {
        await originStockApi.updateCountry(editingCountry.id, countryForm)
        setSuccessMessage(`Country "${countryForm.name}" updated. Historical records remain intact.`)
      } else {
        const created = await originStockApi.createCountry(countryForm)
        setSuccessMessage(`Country "${created.name}" added successfully.`)
        setReceiveForm((prev) => ({ ...prev, country_id: created.id, supplier_id: '' }))
      }
      setIsCountryModalOpen(false)
      await loadOriginData()
    } catch (err) {
      setCountryModalError(extractErrorMessage(err, 'Failed to save country.'))
    } finally {
      setCountrySubmitting(false)
    }
  }

  const handleToggleCountryStatus = async (country) => {
    setErrorMessage('')
    setSuccessMessage('')
    try {
      if (country.is_active) {
        await originStockApi.deactivateCountry(country.id)
        setSuccessMessage(`Country "${country.name}" deactivated. Historical shipments remain intact.`)
      } else {
        await originStockApi.activateCountry(country.id)
        setSuccessMessage(`Country "${country.name}" activated.`)
      }
      await loadOriginData()
    } catch (err) {
      setErrorMessage(extractErrorMessage(err, 'Failed to update country status.'))
    }
  }

  // Supplier CRUD
  const openAddSupplier = (preselectedCountryId = '') => {
    setEditingSupplier(null)
    setSupplierForm({
      country: preselectedCountryId || receiveForm.country_id || activeCountries[0]?.id || '',
      linked_supplier: '',
      supplier_code: '',
      name: '',
      contact_person: '',
      phone: '',
      email: '',
      address: '',
      notes: '',
      is_active: true,
    })
    setSupplierModalError('')
    setIsSupplierModalOpen(true)
  }

  const openEditSupplier = (sup) => {
    setEditingSupplier(sup)
    setSupplierForm({
      country: sup.country,
      linked_supplier: sup.linked_supplier || '',
      supplier_code: sup.supplier_code || '',
      name: sup.name,
      contact_person: sup.contact_person || '',
      phone: sup.phone || '',
      email: sup.email || '',
      address: sup.address || '',
      notes: sup.notes || '',
      is_active: sup.is_active,
    })
    setSupplierModalError('')
    setIsSupplierModalOpen(true)
  }

  const handleSupplierSubmit = async (e) => {
    e.preventDefault()
    setSupplierSubmitting(true)
    setSupplierModalError('')
    setSuccessMessage('')
    try {
      const payload = { ...supplierForm }
      if (!payload.supplier_code) delete payload.supplier_code
      payload.linked_supplier = payload.linked_supplier || null

      if (editingSupplier) {
        await originStockApi.updateSupplier(editingSupplier.id, payload)
        setSuccessMessage(`Supplier "${supplierForm.name}" updated. Historical shipments remain intact.`)
      } else {
        const created = await originStockApi.createSupplier(payload)
        setSuccessMessage(`Supplier "${created.name}" added successfully.`)
        if (created.country === receiveForm.country_id) {
          setReceiveForm((prev) => ({ ...prev, supplier_id: created.id }))
        }
      }
      setIsSupplierModalOpen(false)
      await loadOriginData()
    } catch (err) {
      setSupplierModalError(extractErrorMessage(err, 'Failed to save supplier.'))
    } finally {
      setSupplierSubmitting(false)
    }
  }

  const handleToggleSupplierStatus = async (sup) => {
    setErrorMessage('')
    setSuccessMessage('')
    try {
      if (sup.is_active) {
        await originStockApi.deactivateSupplier(sup.id)
        setSuccessMessage(`Supplier "${sup.name}" deactivated. Historical shipments remain intact.`)
      } else {
        await originStockApi.activateSupplier(sup.id)
        setSuccessMessage(`Supplier "${sup.name}" activated.`)
      }
      await loadOriginData()
    } catch (err) {
      setErrorMessage(extractErrorMessage(err, 'Failed to update supplier status.'))
    }
  }

  // Brand / Product CRUD
  const openAddBrand = () => {
    setEditingBrand(null)
    setBrandForm({ name: '', code: '', brand: '', description: '', is_active: true })
    setBrandModalError('')
    setIsBrandModalOpen(true)
  }

  const openEditBrand = (b) => {
    setEditingBrand(b)
    setBrandForm({
      name: b.name,
      code: b.code || '',
      brand: b.brand || '',
      description: b.description || '',
      is_active: b.is_active,
    })
    setBrandModalError('')
    setIsBrandModalOpen(true)
  }

  const handleBrandSubmit = async (e) => {
    e.preventDefault()
    setBrandSubmitting(true)
    setBrandModalError('')
    setSuccessMessage('')
    try {
      if (editingBrand) {
        await originStockApi.updateBrandProduct(editingBrand.id, brandForm)
        setSuccessMessage(`Egg brand / product "${brandForm.name}" updated.`)
      } else {
        const created = await originStockApi.createBrandProduct(brandForm)
        setSuccessMessage(`Egg brand / product "${created.name}" added.`)
        setReceiveForm((prev) => ({ ...prev, brand_product_id: created.id }))
      }
      setIsBrandModalOpen(false)
      await loadOriginData()
    } catch (err) {
      setBrandModalError(extractErrorMessage(err, 'Failed to save egg brand / product.'))
    } finally {
      setBrandSubmitting(false)
    }
  }

  const handleToggleBrandStatus = async (b) => {
    setErrorMessage('')
    setSuccessMessage('')
    try {
      if (b.is_active) {
        await originStockApi.deactivateBrandProduct(b.id)
        setSuccessMessage(`Egg brand / product "${b.name}" deactivated. Historical shipments remain intact.`)
      } else {
        await originStockApi.activateBrandProduct(b.id)
        setSuccessMessage(`Egg brand / product "${b.name}" activated.`)
      }
      await loadOriginData()
    } catch (err) {
      setErrorMessage(extractErrorMessage(err, 'Failed to update brand / product status.'))
    }
  }

  // Egg Grade CRUD
  const openAddGrade = () => {
    setEditingGrade(null)
    setGradeForm({
      name: '',
      code: '',
      description: '',
      sort_order: eggGrades.length + 1,
      is_active: true,
    })
    setGradeModalError('')
    setIsGradeModalOpen(true)
  }

  const openEditGrade = (grade) => {
    setEditingGrade(grade)
    setGradeForm({
      name: grade.name,
      code: grade.code || '',
      description: grade.description || '',
      sort_order: grade.sort_order ?? 0,
      is_active: grade.is_active,
    })
    setGradeModalError('')
    setIsGradeModalOpen(true)
  }

  const handleGradeSubmit = async (e) => {
    e.preventDefault()
    setGradeSubmitting(true)
    setGradeModalError('')
    setSuccessMessage('')
    try {
      const payload = { ...gradeForm, sort_order: Number(gradeForm.sort_order) || 0 }
      if (editingGrade) {
        await originStockApi.updateEggGrade(editingGrade.id, payload)
        setSuccessMessage(`Egg size / grade "${gradeForm.name}" updated.`)
      } else {
        const created = await originStockApi.createEggGrade(payload)
        setSuccessMessage(`Egg size / grade "${created.name}" added.`)
        setReceiveForm((prev) => ({ ...prev, egg_grade_id: created.id }))
      }
      setIsGradeModalOpen(false)
      await loadOriginData()
    } catch (err) {
      setGradeModalError(extractErrorMessage(err, 'Failed to save egg size / grade.'))
    } finally {
      setGradeSubmitting(false)
    }
  }

  const handleToggleGradeStatus = async (grade) => {
    setErrorMessage('')
    setSuccessMessage('')
    try {
      if (grade.is_active) {
        await originStockApi.deactivateEggGrade(grade.id)
        setSuccessMessage(`Egg size / grade "${grade.name}" deactivated.`)
      } else {
        await originStockApi.activateEggGrade(grade.id)
        setSuccessMessage(`Egg size / grade "${grade.name}" activated.`)
      }
      await loadOriginData()
    } catch (err) {
      setErrorMessage(extractErrorMessage(err, 'Failed to update egg size / grade status.'))
    }
  }

  // Packaging Unit CRUD
  const openAddUnit = () => {
    setEditingUnit(null)
    setUnitForm({
      name: '',
      eggs_per_unit: '',
      description: '',
      sort_order: packagingUnits.length + 1,
      is_active: true,
    })
    setUnitModalError('')
    setIsUnitModalOpen(true)
  }

  const openEditUnit = (unit) => {
    setEditingUnit(unit)
    setUnitForm({
      name: unit.name,
      eggs_per_unit: String(unit.eggs_per_unit),
      description: unit.description || '',
      sort_order: unit.sort_order ?? 0,
      is_active: unit.is_active,
    })
    setUnitModalError('')
    setIsUnitModalOpen(true)
  }

  const handleUnitSubmit = async (e) => {
    e.preventDefault()
    setUnitSubmitting(true)
    setUnitModalError('')
    setSuccessMessage('')
    try {
      const payload = {
        ...unitForm,
        eggs_per_unit: Number(unitForm.eggs_per_unit),
        sort_order: Number(unitForm.sort_order) || 0,
      }
      if (editingUnit) {
        await originStockApi.updatePackagingUnit(editingUnit.id, payload)
        setSuccessMessage(`Packaging unit "${unitForm.name}" updated.`)
      } else {
        const created = await originStockApi.createPackagingUnit(payload)
        setSuccessMessage(`Packaging unit "${created.name}" added.`)
        setReceiveForm((prev) => ({ ...prev, packaging_unit_id: created.id }))
      }
      setIsUnitModalOpen(false)
      await loadOriginData()
    } catch (err) {
      setUnitModalError(extractErrorMessage(err, 'Failed to save packaging unit.'))
    } finally {
      setUnitSubmitting(false)
    }
  }

  const handleToggleUnitStatus = async (unit) => {
    setErrorMessage('')
    setSuccessMessage('')
    try {
      if (unit.is_active) {
        await originStockApi.deactivatePackagingUnit(unit.id)
        setSuccessMessage(`Packaging unit "${unit.name}" deactivated. Historical shipments remain intact.`)
      } else {
        await originStockApi.activatePackagingUnit(unit.id)
        setSuccessMessage(`Packaging unit "${unit.name}" activated.`)
      }
      await loadOriginData()
    } catch (err) {
      setErrorMessage(extractErrorMessage(err, 'Failed to update packaging unit status.'))
    }
  }

  // Receive New Stock handlers
  const handleReceiveCountryChange = (newCountryId) => {
    const firstMatchingSupplier = suppliers.find(
      (s) => s.is_active && s.country === newCountryId
    )
    setReceiveForm((prev) => ({
      ...prev,
      country_id: newCountryId,
      supplier_id: firstMatchingSupplier?.id || '',
    }))
  }

  const selectedReceiveUnit = useMemo(
    () => packagingUnits.find((u) => u.id === receiveForm.packaging_unit_id),
    [packagingUnits, receiveForm.packaging_unit_id]
  )

  const resolvedReceiveEggsPerUnit = useMemo(() => {
    if (receiveForm.eggs_per_unit && Number(receiveForm.eggs_per_unit) > 0) {
      return Number(receiveForm.eggs_per_unit)
    }
    return selectedReceiveUnit ? Number(selectedReceiveUnit.eggs_per_unit) : 1
  }, [receiveForm.eggs_per_unit, selectedReceiveUnit])

  const receivePreviewTotalEggs =
    receiveForm.quantity && Number(receiveForm.quantity) > 0
      ? Number(receiveForm.quantity) * resolvedReceiveEggsPerUnit
      : 0

  const handleReceiveSubmit = async (e) => {
    e.preventDefault()
    if (!receiveForm.warehouse_id) {
      setReceiveFormError('Please select a target warehouse.')
      return
    }
    if (!receiveForm.country_id) {
      setReceiveFormError('Please select a country of origin.')
      return
    }
    if (!receiveForm.supplier_id) {
      setReceiveFormError('Please select a supplier.')
      return
    }
    if (!receiveForm.batch_reference.trim()) {
      setReceiveFormError('Please enter a batch reference.')
      return
    }
    if (!receiveForm.quantity || Number(receiveForm.quantity) <= 0) {
      setReceiveFormError('Please enter a valid quantity greater than 0.')
      return
    }
    setReceiveSubmitting(true)
    setReceiveFormError('')
    setSuccessMessage('')
    try {
      const payload = {
        ...receiveForm,
        brand_product_id: receiveForm.brand_product_id || null,
        egg_grade_id: receiveForm.egg_grade_id || null,
        quantity: Number(receiveForm.quantity),
        eggs_per_unit: resolvedReceiveEggsPerUnit,
        expiry_date: receiveForm.expiry_date || null,
      }
      const created = await originStockApi.receiveStock(payload)
      setSuccessMessage(
        `Raw egg receipt ${created.receipt_number} recorded: ${created.base_quantity.toLocaleString()} eggs (${created.quantity} x ${created.eggs_per_unit} ${created.unit_label}) from ${created.supplier_name} (${created.country_name}) into ${created.warehouse_name}.`
      )
      setReceiveForm((prev) => ({
        ...prev,
        batch_reference: '',
        quantity: '',
        expiry_date: '',
        po_invoice_reference: '',
        notes: '',
        idempotency_key: generateIdempotencyKey(),
      }))
      await loadOriginData()
      onOriginDataChanged?.()
      setActiveTab('balances')
    } catch (err) {
      setReceiveFormError(extractErrorMessage(err, 'Failed to record origin shipment.'))
    } finally {
      setReceiveSubmitting(false)
    }
  }

  // Edit Shipment (OWNER/MANAGER)
  const openEditShipmentModal = (rec) => {
    setEditingShipment(rec)
    setEditShipmentForm({
      warehouse_id: rec.warehouse || defaultWarehouseId,
      country_id: rec.country,
      supplier_id: rec.supplier,
      brand_product_id: rec.brand_product || activeBrands[0]?.id || '',
      egg_grade_id: rec.egg_grade,
      batch_reference: rec.batch_reference,
      packaging_unit_id: rec.packaging_unit || '',
      quantity: String(rec.current_unit_quantity || rec.quantity),
      receipt_date: rec.receipt_date,
      expiry_date: rec.expiry_date || '',
      po_invoice_reference: rec.po_invoice_reference || '',
      notes: rec.notes || '',
      reason: '',
    })
    setEditShipmentError('')
    setIsEditShipmentOpen(true)
  }

  const handleEditShipmentCountryChange = (newCountryId) => {
    const firstMatchingSupplier = suppliers.find(
      (s) => s.is_active && s.country === newCountryId
    )
    setEditShipmentForm((prev) => ({
      ...prev,
      country_id: newCountryId,
      supplier_id: firstMatchingSupplier?.id || '',
    }))
  }

  const selectedEditUnit = useMemo(
    () => packagingUnits.find((u) => u.id === editShipmentForm.packaging_unit_id),
    [packagingUnits, editShipmentForm.packaging_unit_id]
  )

  const editPreviewTotalEggs = useMemo(() => {
    if (!editingShipment || !editShipmentForm.quantity || Number(editShipmentForm.quantity) <= 0) {
      return 0
    }
    const epu = selectedEditUnit
      ? selectedEditUnit.eggs_per_unit
      : editingShipment.current_eggs_per_unit || editingShipment.eggs_per_unit || 1
    return Number(editShipmentForm.quantity) * epu
  }, [editingShipment, editShipmentForm.quantity, selectedEditUnit])

  const handleEditShipmentSubmit = async (e) => {
    e.preventDefault()
    if (!editingShipment) return
    setEditShipmentSubmitting(true)
    setEditShipmentError('')
    setSuccessMessage('')
    try {
      const payload = {
        warehouse_id: editShipmentForm.warehouse_id,
        country_id: editShipmentForm.country_id,
        supplier_id: editShipmentForm.supplier_id,
        brand_product_id: editShipmentForm.brand_product_id,
        egg_grade_id: editShipmentForm.egg_grade_id,
        batch_reference: editShipmentForm.batch_reference,
        quantity: Number(editShipmentForm.quantity),
        receipt_date: editShipmentForm.receipt_date,
        expiry_date: editShipmentForm.expiry_date || null,
        po_invoice_reference: editShipmentForm.po_invoice_reference,
        notes: editShipmentForm.notes,
        reason: editShipmentForm.reason,
      }
      if (editShipmentForm.packaging_unit_id) {
        payload.packaging_unit_id = editShipmentForm.packaging_unit_id
      }
      const updated = await originStockApi.editShipment(editingShipment.id, payload)
      setSuccessMessage(
        `Shipment ${updated.receipt_number} edited with auditable adjustment. Current balance: ${updated.current_eggs.toLocaleString()} eggs.`
      )
      setIsEditShipmentOpen(false)
      setEditingShipment(null)
      await loadOriginData()
      onOriginDataChanged?.()
    } catch (err) {
      setEditShipmentError(extractErrorMessage(err, 'Failed to save shipment edit.'))
    } finally {
      setEditShipmentSubmitting(false)
    }
  }

  // Reverse Shipment (OWNER/MANAGER)
  const openReverseModal = (rec) => {
    setReversingShipment(rec)
    setReverseReason('')
    setReverseError('')
  }

  const handleReverseSubmit = async (e) => {
    e.preventDefault()
    if (!reversingShipment) return
    setReverseSubmitting(true)
    setReverseError('')
    setSuccessMessage('')
    try {
      const updated = await originStockApi.reverseShipment(reversingShipment.id, {
        reason: reverseReason,
      })
      setSuccessMessage(
        `Shipment ${updated.receipt_number} reversed via audit entry. Historical record preserved.`
      )
      setReversingShipment(null)
      await loadOriginData()
      onOriginDataChanged?.()
    } catch (err) {
      setReverseError(extractErrorMessage(err, 'Failed to reverse shipment.'))
    } finally {
      setReverseSubmitting(false)
    }
  }

  return (
    <div className="space-y-5">
      {/* Feedback Banners */}
      {errorMessage && (
        <div className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm flex items-center gap-2">
          <AlertCircle size={18} className="shrink-0" />
          <span className="flex-1">{errorMessage}</span>
          <button onClick={() => setErrorMessage('')} className="text-red-500 hover:text-red-700 cursor-pointer">
            <X size={16} />
          </button>
        </div>
      )}
      {successMessage && (
        <div className="p-3.5 rounded-xl bg-green-50 border border-green-200 text-green-700 text-sm flex items-center gap-2">
          <CheckCircle size={18} className="shrink-0" />
          <span className="flex-1">{successMessage}</span>
          <button onClick={() => setSuccessMessage('')} className="text-green-600 hover:text-green-800 cursor-pointer">
            <X size={16} />
          </button>
        </div>
      )}

      {loading && (
        <div className="bg-white rounded-xl border border-slate-200 p-10 text-center text-slate-500">
          <Loader2 size={24} className="animate-spin mx-auto mb-2 text-green-600" />
          <p className="text-sm">Loading origin stock data...</p>
        </div>
      )}

      {/* TAB: RECEIVE NEW STOCK (12 FIELDS) */}
      {!loading && activeTab === 'receive' && (
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
          <div className="px-6 py-4 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-2 bg-slate-50/70">
            <div>
              <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
                <PackagePlus size={18} className="text-green-600" />
                Receive Raw Eggs Shipment
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Record raw eggs received by supplier and country. Stock stays separated by batch for full traceability.
              </p>
            </div>
            <button
              type="button"
              onClick={() => setActiveTab('balances')}
              className="text-xs font-semibold text-green-700 hover:underline self-start sm:self-auto cursor-pointer"
            >
              View Raw Egg Stock &rarr;
            </button>
          </div>

          {!canReceiveStock ? (
            <div className="p-8 text-center text-slate-600">
              <AlertCircle size={28} className="mx-auto mb-2 text-amber-500" />
              <p className="text-sm font-semibold">Read-only access</p>
              <p className="text-xs text-slate-500 mt-1">
                Receiving new stock shipments is restricted to OWNER, MANAGER, and WAREHOUSE roles.
              </p>
            </div>
          ) : (
            <form onSubmit={handleReceiveSubmit} className="p-6 space-y-6">
              {receiveFormError && (
                <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-xs flex items-center gap-2">
                  <AlertCircle size={16} className="shrink-0" />
                  <span>{receiveFormError}</span>
                </div>
              )}

              {/* Section 1: Where & From Whom */}
              <div className="space-y-3">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500 border-b border-slate-100 pb-1.5">
                  1. Warehouse, Country &amp; Supplier
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                  {/* 1. Target Warehouse */}
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      Target Warehouse *
                    </label>
                    <select
                      required
                      value={receiveForm.warehouse_id}
                      onChange={(e) => setReceiveForm({ ...receiveForm, warehouse_id: e.target.value })}
                      className="w-full px-3 py-2.5 border border-slate-300 rounded-lg text-sm bg-white"
                    >
                      <option value="">Select Warehouse...</option>
                      {activeWarehouses.map((w) => (
                        <option key={w.id} value={w.id}>
                          {w.name}
                        </option>
                      ))}
                    </select>
                  </div>

                  {/* 2. Country of Origin */}
                  <div>
                    <div className="flex items-center justify-between mb-1">
                      <label className="text-xs font-semibold text-slate-700">Country of Origin *</label>
                      {canManageCountries && (
                        <button
                          type="button"
                          onClick={openAddCountry}
                          className="text-[11px] font-semibold text-green-700 hover:underline cursor-pointer"
                        >
                          + Add Country
                        </button>
                      )}
                    </div>
                    <SearchableSelect
                      value={receiveForm.country_id}
                      onChange={(val) => handleReceiveCountryChange(val)}
                      options={activeCountries}
                      getOptionValue={(c) => c.id}
                      getOptionLabel={(c) => `${c.name}${c.code ? ` (${c.code})` : ''}`}
                      getSearchText={(c) => `${c.name || ''} ${c.code || ''}`}
                      placeholder="Search & select country..."
                      searchPlaceholder="Search country name or code..."
                    />
                  </div>

                  {/* 3. Centralized Supplier */}
                  <div>
                    <div className="flex items-center justify-between mb-1">
                      <label className="text-xs font-semibold text-slate-700">Supplier *</label>
                      {canManageSuppliers && (
                        <button
                          type="button"
                          onClick={() => openAddSupplier(receiveForm.country_id)}
                          className="text-[11px] font-semibold text-green-700 hover:underline cursor-pointer"
                        >
                          + Add Origin Supplier
                        </button>
                      )}
                    </div>
                    <SupplierSelect
                      suppliers={apSuppliers}
                      value={receiveForm.supplier_id}
                      onChange={(val) => setReceiveForm({ ...receiveForm, supplier_id: val })}
                      placeholder="Search & select supplier..."
                    />
                  </div>

                  {/* 4. Optional Brand Note */}
                  <div>
                    <div className="flex items-center justify-between mb-1">
                      <label className="text-xs font-semibold text-slate-700">Farm Brand / Label (Optional)</label>
                      {canManageBrands && (
                        <button
                          type="button"
                          onClick={openAddBrand}
                          className="text-[11px] font-semibold text-green-700 hover:underline cursor-pointer"
                        >
                          + Add Label
                        </button>
                      )}
                    </div>
                    <select
                      value={receiveForm.brand_product_id}
                      onChange={(e) => setReceiveForm({ ...receiveForm, brand_product_id: e.target.value })}
                      className="w-full px-3 py-2.5 border border-slate-300 rounded-lg text-sm bg-white"
                    >
                      <option value="">-- Optional --</option>
                      {activeBrands.map((b) => (
                        <option key={b.id} value={b.id}>
                          {b.name} {b.code ? `(${b.code})` : ''}
                        </option>
                      ))}
                    </select>
                  </div>

                  {/* 5. Optional Egg Size / Grade */}
                  <div>
                    <div className="flex items-center justify-between mb-1">
                      <label className="text-xs font-semibold text-slate-700">Raw Egg Grade (Optional)</label>
                      {canManageGrades && (
                        <button
                          type="button"
                          onClick={openAddGrade}
                          className="text-[11px] font-semibold text-green-700 hover:underline cursor-pointer"
                        >
                          + Add Grade
                        </button>
                      )}
                    </div>
                    <select
                      value={receiveForm.egg_grade_id}
                      onChange={(e) => setReceiveForm({ ...receiveForm, egg_grade_id: e.target.value })}
                      className="w-full px-3 py-2.5 border border-slate-300 rounded-lg text-sm bg-white"
                    >
                      <option value="">-- Raw Bulk / Unsorted --</option>
                      {activeGrades.map((g) => (
                        <option key={g.id} value={g.id}>
                          {g.name} {g.code ? `(${g.code})` : ''}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
              </div>

              {/* Section 2: Batch & Quantity */}
              <div className="space-y-3">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500 border-b border-slate-100 pb-1.5">
                  2. Batch &amp; Quantity
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
                  {/* 6. Batch Number */}
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">Batch Reference *</label>
                    <input
                      type="text"
                      required
                      placeholder="e.g. BATCH-TR-2026-01"
                      value={receiveForm.batch_reference}
                      onChange={(e) => setReceiveForm({ ...receiveForm, batch_reference: e.target.value })}
                      className="w-full px-3 py-2.5 border border-slate-300 rounded-lg text-sm font-mono"
                    />
                  </div>

                  {/* 7. Packaging Unit */}
                  <div>
                    <div className="flex items-center justify-between mb-1">
                      <label className="text-xs font-semibold text-slate-700">Packaging Unit *</label>
                      {canManageUnits && (
                        <button
                          type="button"
                          onClick={openAddUnit}
                          className="text-[11px] font-semibold text-green-700 hover:underline cursor-pointer"
                        >
                          + Add Unit
                        </button>
                      )}
                    </div>
                    <select
                      required
                      value={receiveForm.packaging_unit_id}
                      onChange={(e) => {
                        const uid = e.target.value
                        const u = packagingUnits.find((item) => item.id === uid)
                        setReceiveForm({
                          ...receiveForm,
                          packaging_unit_id: uid,
                          eggs_per_unit: u ? String(u.eggs_per_unit) : receiveForm.eggs_per_unit,
                        })
                      }}
                      className="w-full px-3 py-2.5 border border-slate-300 rounded-lg text-sm bg-white"
                    >
                      <option value="">Select Packaging Unit...</option>
                      {activeUnits.map((u) => (
                        <option key={u.id} value={u.id}>
                          {u.name} ({u.eggs_per_unit} {u.eggs_per_unit === 1 ? 'egg' : 'eggs'})
                        </option>
                      ))}
                    </select>
                  </div>

                  {/* 8. Carton / Unit Quantity */}
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">Carton / Unit Quantity *</label>
                    <input
                      type="number"
                      required
                      min={1}
                      placeholder="e.g. 50"
                      value={receiveForm.quantity}
                      onChange={(e) => setReceiveForm({ ...receiveForm, quantity: e.target.value })}
                      className="w-full px-3 py-2.5 border border-slate-300 rounded-lg text-sm font-semibold"
                    />
                  </div>

                  {/* 8b. Eggs per Carton / Unit */}
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">Eggs Per Carton / Unit *</label>
                    <input
                      type="number"
                      required
                      min={1}
                      placeholder="e.g. 360"
                      value={receiveForm.eggs_per_unit}
                      onChange={(e) => setReceiveForm({ ...receiveForm, eggs_per_unit: e.target.value })}
                      className="w-full px-3 py-2.5 border border-slate-300 rounded-lg text-sm font-semibold"
                    />
                  </div>
                </div>

                {receivePreviewTotalEggs > 0 && (
                  <div className="p-3.5 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 font-semibold flex flex-col sm:flex-row sm:items-center justify-between gap-1">
                    <span>Total Raw Eggs to Record:</span>
                    <span className="text-sm font-bold">
                      {receivePreviewTotalEggs.toLocaleString()} eggs (
                      {Math.floor(receivePreviewTotalEggs / 30).toLocaleString()} trays &middot;{' '}
                      {(receivePreviewTotalEggs / 360).toFixed(2).replace(/\.00$/, '')} cartons)
                    </span>
                  </div>
                )}
              </div>

              {/* Section 3: Dates & Reference */}
              <div className="space-y-3">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500 border-b border-slate-100 pb-1.5">
                  3. Dates &amp; Reference
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  {/* 9. Received Date */}
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">Received Date *</label>
                    <input
                      type="date"
                      required
                      value={receiveForm.receipt_date}
                      onChange={(e) => setReceiveForm({ ...receiveForm, receipt_date: e.target.value })}
                      className="w-full px-3 py-2.5 border border-slate-300 rounded-lg text-sm"
                    />
                  </div>

                  {/* 10. Expiry Date */}
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">Expiry Date (Optional)</label>
                    <input
                      type="date"
                      value={receiveForm.expiry_date}
                      onChange={(e) => setReceiveForm({ ...receiveForm, expiry_date: e.target.value })}
                      className="w-full px-3 py-2.5 border border-slate-300 rounded-lg text-sm"
                    />
                  </div>

                  {/* 11. Supplier PO / Invoice Reference */}
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      Supplier PO / Invoice Reference (Optional)
                    </label>
                    <input
                      type="text"
                      placeholder="e.g. PO-2026-089 / INV-441"
                      value={receiveForm.po_invoice_reference}
                      onChange={(e) => setReceiveForm({ ...receiveForm, po_invoice_reference: e.target.value })}
                      className="w-full px-3 py-2.5 border border-slate-300 rounded-lg text-sm"
                    />
                  </div>
                </div>

                {/* 12. Notes */}
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Notes (Optional)</label>
                  <textarea
                    rows={2}
                    placeholder="Inspection notes, cold chain verification, delivery details..."
                    value={receiveForm.notes}
                    onChange={(e) => setReceiveForm({ ...receiveForm, notes: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                  />
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-3 border-t border-slate-100">
                <button
                  type="submit"
                  disabled={receiveSubmitting}
                  className="inline-flex items-center gap-2 px-5 py-2.5 text-xs font-semibold bg-green-600 hover:bg-green-700 text-white rounded-lg shadow-sm disabled:opacity-50 cursor-pointer"
                >
                  {receiveSubmitting ? <Loader2 size={14} className="animate-spin" /> : <PackagePlus size={14} />}
                  {receiveSubmitting ? 'Recording...' : 'Confirm Origin Stock Receipt'}
                </button>
              </div>
            </form>
          )}
        </div>
      )}

      {/* TAB: STOCK BALANCES */}
      {!loading && activeTab === 'balances' && (
        <div className="space-y-5">
          {balanceData.by_country?.length > 0 && (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {balanceData.by_country.map((c) => (
                <div
                  key={c.country_id}
                  className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-col justify-between"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-slate-900">{c.country_name}</span>
                        {c.country_code && (
                          <span className="px-1.5 py-0.5 rounded bg-slate-100 text-[10px] font-mono text-slate-600">
                            {c.country_code}
                          </span>
                        )}
                      </div>
                      <p className="text-xs text-slate-500 mt-1">
                        {c.supplier_count} supplier(s) &middot; {c.grade_count} size(s) &middot; {c.receipt_count} shipment(s)
                      </p>
                    </div>
                    <span
                      className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                        c.country_is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-700'
                      }`}
                    >
                      {c.country_is_active ? 'Active' : 'Inactive'}
                    </span>
                  </div>
                  <div className="mt-3 pt-3 border-t border-slate-100 flex items-baseline justify-between">
                    <div>
                      <span className="text-lg font-bold text-slate-900">
                        {c.current_eggs.toLocaleString()} eggs
                      </span>
                      <div className="text-[11px] text-slate-400">
                        Received: {c.received_eggs.toLocaleString()} &middot; Adj:{' '}
                        {c.adjusted_eggs >= 0 ? '+' : ''}
                        {c.adjusted_eggs.toLocaleString()}
                      </div>
                    </div>
                    <span className="text-xs text-slate-500">{c.total_trays.toLocaleString()} trays</span>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Filters */}
          <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <div>
              <label className="block text-[11px] font-semibold text-slate-500 mb-1">Warehouse</label>
              <select
                value={balFilterWarehouse}
                onChange={(e) => setBalFilterWarehouse(e.target.value)}
                className="w-full px-3 py-2 border border-slate-200 rounded-lg text-xs bg-white"
              >
                <option value="">All Warehouses</option>
                {warehouses.map((w) => (
                  <option key={w.id} value={w.id}>
                    {w.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-slate-500 mb-1">Country of Origin</label>
              <select
                value={balFilterCountry}
                onChange={(e) => {
                  setBalFilterCountry(e.target.value)
                  setBalFilterSupplier('')
                }}
                className="w-full px-3 py-2 border border-slate-200 rounded-lg text-xs bg-white"
              >
                <option value="">All Countries</option>
                {countries.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} {!c.is_active ? '(Inactive)' : ''}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-slate-500 mb-1">Supplier</label>
              <select
                value={balFilterSupplier}
                onChange={(e) => setBalFilterSupplier(e.target.value)}
                className="w-full px-3 py-2 border border-slate-200 rounded-lg text-xs bg-white"
              >
                <option value="">All Suppliers</option>
                {suppliers
                  .filter((s) => !balFilterCountry || s.country === balFilterCountry)
                  .map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name} ({s.country_name}) {!s.is_active ? '[Inactive]' : ''}
                    </option>
                  ))}
              </select>
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-slate-500 mb-1">Egg Brand / Product</label>
              <select
                value={balFilterBrand}
                onChange={(e) => setBalFilterBrand(e.target.value)}
                className="w-full px-3 py-2 border border-slate-200 rounded-lg text-xs bg-white"
              >
                <option value="">All Brands / Products</option>
                {brandProducts.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name} {!b.is_active ? '(Inactive)' : ''}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-slate-500 mb-1">Egg Size / Grade</label>
              <select
                value={balFilterGrade}
                onChange={(e) => setBalFilterGrade(e.target.value)}
                className="w-full px-3 py-2 border border-slate-200 rounded-lg text-xs bg-white"
              >
                <option value="">All Sizes / Grades</option>
                {eggGrades.map((g) => (
                  <option key={g.id} value={g.id}>
                    {g.name} {!g.is_active ? '(Inactive)' : ''}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-slate-500 mb-1">Batch Number</label>
              <input
                type="text"
                placeholder="Filter by batch..."
                value={balFilterBatch}
                onChange={(e) => setBalFilterBatch(e.target.value)}
                className="w-full px-3 py-2 border border-slate-200 rounded-lg text-xs"
              />
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-slate-500 mb-1">Expiry Date</label>
              <input
                type="date"
                value={balFilterExpiry}
                onChange={(e) => setBalFilterExpiry(e.target.value)}
                className="w-full px-3 py-2 border border-slate-200 rounded-lg text-xs"
              />
            </div>
            <div>
              <label className="block text-[11px] font-semibold text-slate-500 mb-1">Historical Visibility</label>
              <select
                value={balStatusFilter}
                onChange={(e) => setBalStatusFilter(e.target.value)}
                className="w-full px-3 py-2 border border-slate-200 rounded-lg text-xs bg-white"
              >
                <option value="all">Include Deactivated (All Historical)</option>
                <option value="active">Active Configuration Only</option>
              </select>
            </div>
          </div>

          {/* Raw Egg Stock — Batch-Wise Supplier Table */}
          <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
            <div className="px-5 py-3.5 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div>
                <h2 className="text-sm font-bold text-slate-900">
                  Raw Egg Stock (Separated by Supplier, Country &amp; Batch)
                </h2>
                <p className="text-[11px] text-slate-500 mt-0.5">
                  Tracks Original Purchased, Consumed in Production, Adjustments, and Eggs Remaining per individual shipment.
                </p>
              </div>
              <div className="flex items-center gap-3">
                <span className="text-xs text-slate-500">
                  {balanceData.raw_batches?.length || 0} raw batch(es)
                </span>
                {canReceiveStock && (
                  <button
                    type="button"
                    onClick={() => setActiveTab('receive')}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold bg-green-600 hover:bg-green-700 text-white rounded-lg shadow-xs cursor-pointer"
                  >
                    <PackagePlus size={14} />
                    Receive Raw Stock
                  </button>
                )}
              </div>
            </div>
            {!balanceData.raw_batches || balanceData.raw_batches.length === 0 ? (
              <div className="p-8 text-center text-slate-500 text-xs">
                No raw egg batches match the current filters.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-xs">
                  <thead>
                    <tr className="bg-slate-50 border-b border-slate-200 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                      <th className="px-4 py-3">Supplier</th>
                      <th className="px-4 py-3">Country of Origin</th>
                      <th className="px-4 py-3">Batch Reference</th>
                      <th className="px-4 py-3 text-right">Original Purchased</th>
                      <th className="px-4 py-3 text-right">Consumed in Production</th>
                      <th className="px-4 py-3 text-right">Adjustments</th>
                      <th className="px-4 py-3 text-right">Eggs Remaining</th>
                      <th className="px-4 py-3 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {balanceData.raw_batches.map((rb) => (
                      <tr key={rb.receipt_id || rb.id} className="hover:bg-slate-50 transition-colors">
                        <td className="px-4 py-3">
                          <div className="font-semibold text-slate-900">{rb.supplier_name}</div>
                          <div className="text-[11px] text-slate-400">{rb.warehouse_name} &middot; {rb.receipt_date}</div>
                        </td>
                        <td className="px-4 py-3">
                          <span className="font-medium text-slate-800">{rb.country_name}</span>
                          {rb.country_code && (
                            <span className="ml-1.5 text-[10px] font-mono px-1.5 py-0.5 rounded bg-slate-100 text-slate-600">
                              {rb.country_code}
                            </span>
                          )}
                        </td>
                        <td className="px-4 py-3">
                          <div className="font-mono font-bold text-slate-800">{rb.batch_reference}</div>
                          <div className="text-[11px] text-slate-400">{rb.receipt_number}</div>
                        </td>
                        <td className="px-4 py-3 text-right font-medium text-slate-700">
                          <div>{Number(rb.received_eggs).toLocaleString()} eggs</div>
                          <div className="text-[10px] text-slate-400">
                            {rb.quantity} {rb.unit_label} &times; {rb.eggs_per_unit}
                          </div>
                        </td>
                        <td className="px-4 py-3 text-right font-semibold text-blue-700">
                          {Number(rb.consumed_eggs || 0).toLocaleString()} eggs
                        </td>
                        <td className="px-4 py-3 text-right font-semibold">
                          <span className={rb.adjusted_eggs < 0 ? 'text-amber-700' : rb.adjusted_eggs > 0 ? 'text-blue-700' : 'text-slate-400'}>
                            {rb.adjusted_eggs > 0 ? '+' : ''}
                            {Number(rb.adjusted_eggs || 0).toLocaleString()}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-right">
                          <div className={`font-bold text-sm ${rb.remaining_eggs > 0 ? 'text-emerald-700' : 'text-slate-400'}`}>
                            {Number(rb.remaining_eggs || 0).toLocaleString()} eggs
                          </div>
                          <div className="text-[10px] text-slate-400">
                            {Math.floor(Number(rb.remaining_eggs || 0) / 30).toLocaleString()} trays
                          </div>
                        </td>
                        <td className="px-4 py-3 text-right">
                          {canReceiveStock && Number(rb.remaining_eggs || 0) > 0 && (
                            <button
                              type="button"
                              onClick={() => onStartProductionFromBatch?.(rb)}
                              className="inline-flex items-center gap-1 px-2.5 py-1 text-[11px] font-semibold text-green-700 bg-green-50 hover:bg-green-100 border border-green-200 rounded-lg cursor-pointer"
                            >
                              <Factory size={12} />
                              Produce
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
            <div className="px-5 py-3.5 border-b border-slate-200 flex items-center justify-between">
              <h2 className="text-sm font-bold text-slate-900">
                Origin Stock Balances (Rollup Summary)
              </h2>
              <span className="text-xs text-slate-500">
                {balanceData.balances?.length || 0} balance group(s)
              </span>
            </div>
            {!balanceData.balances || balanceData.balances.length === 0 ? (
              <div className="p-10 text-center text-slate-500">
                <Layers size={32} className="mx-auto mb-2 text-slate-300" />
                <p className="text-sm font-medium">No origin stock balances match the current filters.</p>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-sm">
                  <thead>
                    <tr className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-500 uppercase tracking-wider">
                      <th className="px-4 py-3">Warehouse</th>
                      <th className="px-4 py-3">Country &amp; Supplier</th>
                      <th className="px-4 py-3">Brand / Product &amp; Size</th>
                      <th className="px-4 py-3">Batches &amp; Expiry</th>
                      <th className="px-4 py-3 text-right">Received</th>
                      <th className="px-4 py-3 text-right">Adjusted</th>
                      <th className="px-4 py-3 text-right">Current Balance</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {balanceData.balances.map((row) => (
                      <tr
                        key={`${row.warehouse_id}-${row.country_id}-${row.supplier_id}-${row.brand_product_id}-${row.egg_grade_id}`}
                        className="hover:bg-slate-50 transition-colors"
                      >
                        <td className="px-4 py-3.5 text-xs font-semibold text-slate-800">
                          {row.warehouse_name}
                        </td>
                        <td className="px-4 py-3.5">
                          <div className="flex items-center gap-1.5">
                            <span className="font-semibold text-slate-900">{row.country_name}</span>
                            {row.country_code && (
                              <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-slate-100 text-slate-600">
                                {row.country_code}
                              </span>
                            )}
                            {!row.country_is_active && (
                              <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded bg-amber-100 text-amber-800">
                                Inactive
                              </span>
                            )}
                          </div>
                          <div className="text-xs text-slate-600 mt-0.5 flex items-center gap-1.5">
                            <span>{row.supplier_name}</span>
                            {!row.supplier_is_active && (
                              <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded bg-amber-100 text-amber-800">
                                Inactive
                              </span>
                            )}
                          </div>
                        </td>
                        <td className="px-4 py-3.5">
                          <div className="font-medium text-slate-900 text-xs">{row.brand_product_name}</div>
                          <span className="inline-flex items-center mt-1 px-2 py-0.5 rounded bg-slate-100 text-slate-700 text-[11px] font-semibold">
                            {row.egg_grade_name}
                            {row.egg_grade_code ? ` (${row.egg_grade_code})` : ''}
                          </span>
                        </td>
                        <td className="px-4 py-3.5 text-xs text-slate-600">
                          {row.batches?.slice(0, 3).map((bt, idx) => (
                            <div key={`${bt.batch_reference}-${idx}`} className="flex items-center gap-1.5">
                              <span className="font-mono text-[11px] bg-slate-100 px-1.5 py-0.5 rounded">
                                {bt.batch_reference}
                              </span>
                              {bt.expiry_date && (
                                <span className="text-[11px] text-slate-500">exp {bt.expiry_date}</span>
                              )}
                            </div>
                          ))}
                          {row.batches?.length > 3 && (
                            <span className="text-[11px] text-slate-400">
                              +{row.batches.length - 3} more
                            </span>
                          )}
                        </td>
                        <td className="px-4 py-3.5 text-right text-xs font-medium text-slate-700">
                          {row.received_eggs.toLocaleString()} eggs
                        </td>
                        <td className="px-4 py-3.5 text-right text-xs font-semibold">
                          <span
                            className={
                              row.adjusted_eggs < 0
                                ? 'text-amber-700'
                                : row.adjusted_eggs > 0
                                ? 'text-blue-700'
                                : 'text-slate-400'
                            }
                          >
                            {row.adjusted_eggs > 0 ? '+' : ''}
                            {row.adjusted_eggs.toLocaleString()}
                          </span>
                        </td>
                        <td className="px-4 py-3.5 text-right">
                          <div className="font-bold text-slate-900">
                            {row.current_eggs.toLocaleString()} eggs
                          </div>
                          <div className="text-[11px] text-slate-500">
                            {row.total_trays.toLocaleString()} trays
                            {row.remainder_eggs > 0 ? ` + ${row.remainder_eggs}` : ''}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB: STOCK HISTORY (SHIPMENTS + EDIT/REVERSAL) */}
      {!loading && activeTab === 'history' && (
        <div className="space-y-4">
          <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <div className="relative">
              <Search size={15} className="absolute left-3 top-2.5 text-slate-400" />
              <input
                type="text"
                placeholder="Search shipment #, batch, PO ref..."
                value={recSearch}
                onChange={(e) => setRecSearch(e.target.value)}
                className="w-full pl-9 pr-3 py-2 border border-slate-200 rounded-lg text-xs"
              />
            </div>
            <select
              value={recFilterWarehouse}
              onChange={(e) => setRecFilterWarehouse(e.target.value)}
              className="w-full px-3 py-2 border border-slate-200 rounded-lg text-xs bg-white"
            >
              <option value="">All Warehouses</option>
              {warehouses.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.name}
                </option>
              ))}
            </select>
            <select
              value={recFilterCountry}
              onChange={(e) => {
                setRecFilterCountry(e.target.value)
                setRecFilterSupplier('')
              }}
              className="w-full px-3 py-2 border border-slate-200 rounded-lg text-xs bg-white"
            >
              <option value="">All Countries</option>
              {countries.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} {!c.is_active ? '(Inactive)' : ''}
                </option>
              ))}
            </select>
            <select
              value={recFilterSupplier}
              onChange={(e) => setRecFilterSupplier(e.target.value)}
              className="w-full px-3 py-2 border border-slate-200 rounded-lg text-xs bg-white"
            >
              <option value="">All Suppliers</option>
              {suppliers
                .filter((s) => !recFilterCountry || s.country === recFilterCountry)
                .map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name} ({s.country_name})
                  </option>
                ))}
            </select>
            <select
              value={recFilterBrand}
              onChange={(e) => setRecFilterBrand(e.target.value)}
              className="w-full px-3 py-2 border border-slate-200 rounded-lg text-xs bg-white"
            >
              <option value="">All Brands / Products</option>
              {brandProducts.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </select>
            <select
              value={recFilterGrade}
              onChange={(e) => setRecFilterGrade(e.target.value)}
              className="w-full px-3 py-2 border border-slate-200 rounded-lg text-xs bg-white"
            >
              <option value="">All Egg Sizes / Grades</option>
              {eggGrades.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.name}
                </option>
              ))}
            </select>
            <input
              type="text"
              placeholder="Filter batch number..."
              value={recFilterBatch}
              onChange={(e) => setRecFilterBatch(e.target.value)}
              className="w-full px-3 py-2 border border-slate-200 rounded-lg text-xs"
            />
            <input
              type="date"
              value={recFilterExpiry}
              onChange={(e) => setRecFilterExpiry(e.target.value)}
              title="Filter by Expiry Date"
              className="w-full px-3 py-2 border border-slate-200 rounded-lg text-xs"
            />
          </div>

          <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
            {receipts.length === 0 ? (
              <div className="p-10 text-center text-slate-500">
                <History size={32} className="mx-auto mb-2 text-slate-300" />
                <p className="text-sm font-medium">No origin shipments found.</p>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-sm">
                  <thead>
                    <tr className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-500 uppercase tracking-wider">
                      <th className="px-4 py-3">Shipment # &amp; Dates</th>
                      <th className="px-4 py-3">Warehouse / Country / Supplier</th>
                      <th className="px-4 py-3">Brand &amp; Size</th>
                      <th className="px-4 py-3">Batch &amp; PO Ref</th>
                      <th className="px-4 py-3 text-right">Received</th>
                      <th className="px-4 py-3 text-right">Adjusted</th>
                      <th className="px-4 py-3 text-right">Current Balance</th>
                      <th className="px-4 py-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {receipts.map((r) => (
                      <tr key={r.id} className={`hover:bg-slate-50 ${r.is_reversed ? 'bg-red-50/30' : ''}`}>
                        <td className="px-4 py-3.5">
                          <div className="flex items-center gap-1.5">
                            <span className="font-mono text-xs font-semibold text-slate-900">
                              {r.receipt_number}
                            </span>
                            {r.is_reversed && (
                              <span className="px-1.5 py-0.5 rounded bg-red-100 text-red-700 text-[10px] font-bold">
                                REVERSED
                              </span>
                            )}
                          </div>
                          <div className="text-xs text-slate-500">Rcvd: {r.receipt_date}</div>
                          {r.expiry_date && (
                            <div className="text-[11px] text-amber-700">Exp: {r.expiry_date}</div>
                          )}
                        </td>
                        <td className="px-4 py-3.5 text-xs">
                          <div className="font-semibold text-slate-800">{r.warehouse_name || '—'}</div>
                          <div className="text-slate-700 mt-0.5">
                            {r.country_name}
                            {!r.country_is_active && (
                              <span className="ml-1 text-[10px] px-1 rounded bg-amber-100 text-amber-800">
                                Inactive
                              </span>
                            )}{' '}
                            &rarr; {r.supplier_name}
                            {!r.supplier_is_active && (
                              <span className="ml-1 text-[10px] px-1 rounded bg-amber-100 text-amber-800">
                                Inactive
                              </span>
                            )}
                          </div>
                        </td>
                        <td className="px-4 py-3.5 text-xs">
                          <div className="font-medium text-slate-900">{r.brand_product_name || '—'}</div>
                          <div className="text-slate-600">{r.egg_grade_name}</div>
                        </td>
                        <td className="px-4 py-3.5 text-xs">
                          <span className="font-mono px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                            {r.batch_reference}
                          </span>
                          {r.po_invoice_reference && (
                            <div className="text-[11px] text-slate-500 mt-1">
                              PO/Inv: {r.po_invoice_reference}
                            </div>
                          )}
                        </td>
                        <td className="px-4 py-3.5 text-right text-xs">
                          <div className="font-medium text-slate-800">
                            {r.base_quantity.toLocaleString()} eggs
                          </div>
                          <div className="text-slate-500">
                            {r.quantity.toLocaleString()} {r.unit_label}
                          </div>
                        </td>
                        <td className="px-4 py-3.5 text-right text-xs font-semibold">
                          <span
                            className={
                              r.adjusted_eggs < 0
                                ? 'text-amber-700'
                                : r.adjusted_eggs > 0
                                ? 'text-blue-700'
                                : 'text-slate-400'
                            }
                          >
                            {r.adjusted_eggs > 0 ? '+' : ''}
                            {r.adjusted_eggs.toLocaleString()}
                          </span>
                        </td>
                        <td className="px-4 py-3.5 text-right text-xs">
                          <div className="font-bold text-slate-900">
                            {r.current_eggs.toLocaleString()} eggs
                          </div>
                          {!r.is_reversed && r.current_unit_quantity > 0 && (
                            <div className="text-slate-500">
                              {r.current_unit_quantity} {r.current_unit_label || r.unit_label}
                            </div>
                          )}
                        </td>
                        <td className="px-4 py-3.5 text-right">
                          <div className="inline-flex items-center gap-1.5">
                            <button
                              onClick={() => setAuditShipment(r)}
                              title="View Audit Trail"
                              className="px-2 py-1 text-[11px] font-semibold bg-slate-100 hover:bg-slate-200 text-slate-700 rounded cursor-pointer"
                            >
                              Audit ({r.adjustments?.length || 0})
                            </button>
                            {canEditShipments && !r.is_reversed && (
                              <>
                                <button
                                  onClick={() => openEditShipmentModal(r)}
                                  title="Edit Shipment (Audited)"
                                  className="p-1.5 text-slate-600 hover:text-slate-900 hover:bg-slate-100 rounded cursor-pointer"
                                >
                                  <Edit2 size={14} />
                                </button>
                                <button
                                  onClick={() => openReverseModal(r)}
                                  title="Reverse Shipment"
                                  className="p-1.5 text-red-600 hover:bg-red-50 rounded cursor-pointer"
                                >
                                  <RotateCcw size={14} />
                                </button>
                              </>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB: COUNTRY OF ORIGIN MANAGEMENT */}
      {!loading && activeTab === 'countries' && (
        <div className="space-y-4">
          <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm flex flex-col sm:flex-row gap-3 items-center justify-between">
            <div className="relative w-full sm:max-w-sm">
              <Search size={15} className="absolute left-3 top-2.5 text-slate-400" />
              <input
                type="text"
                placeholder="Search countries by name or code..."
                value={countrySearch}
                onChange={(e) => setCountrySearch(e.target.value)}
                className="w-full pl-9 pr-3 py-2 border border-slate-200 rounded-lg text-xs"
              />
            </div>
            {canManageCountries && (
              <button
                onClick={openAddCountry}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-green-600 hover:bg-green-700 text-white text-xs font-semibold rounded-lg transition cursor-pointer"
              >
                <Plus size={15} /> Add Country of Origin
              </button>
            )}
          </div>

          <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
            {filteredCountries.length === 0 ? (
              <div className="p-10 text-center text-slate-500">
                <Globe size={32} className="mx-auto mb-2 text-slate-300" />
                <p className="text-sm font-medium">No countries configured yet.</p>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-sm">
                  <thead>
                    <tr className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-500 uppercase tracking-wider">
                      <th className="px-5 py-3">Country Name &amp; Code</th>
                      <th className="px-5 py-3 text-right">Suppliers</th>
                      <th className="px-5 py-3 text-right">Shipments</th>
                      <th className="px-5 py-3 text-right">Received (Eggs)</th>
                      <th className="px-5 py-3">Status</th>
                      <th className="px-5 py-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {filteredCountries.map((c) => (
                      <tr key={c.id} className="hover:bg-slate-50">
                        <td className="px-5 py-3.5">
                          <div className="flex items-center gap-2">
                            <span className="font-semibold text-slate-900">{c.name}</span>
                            {c.code && (
                              <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-slate-100 text-slate-600">
                                {c.code}
                              </span>
                            )}
                          </div>
                          {c.notes && <div className="text-xs text-slate-400 mt-0.5">{c.notes}</div>}
                        </td>
                        <td className="px-5 py-3.5 text-right text-xs text-slate-700">
                          {c.active_supplier_count} active / {c.supplier_count} total
                        </td>
                        <td className="px-5 py-3.5 text-right text-xs text-slate-700">{c.receipt_count}</td>
                        <td className="px-5 py-3.5 text-right font-semibold text-slate-900">
                          {(c.total_eggs_received || 0).toLocaleString()}
                        </td>
                        <td className="px-5 py-3.5">
                          <span
                            className={`px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                              c.is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-700'
                            }`}
                          >
                            {c.is_active ? 'Active' : 'Inactive'}
                          </span>
                        </td>
                        <td className="px-5 py-3.5 text-right">
                          <div className="inline-flex items-center gap-2">
                            {canManageSuppliers && c.is_active && (
                              <button
                                onClick={() => openAddSupplier(c.id)}
                                className="px-2.5 py-1 text-xs font-medium text-green-700 bg-green-50 hover:bg-green-100 rounded-md transition cursor-pointer"
                              >
                                + Supplier
                              </button>
                            )}
                            {canManageCountries && (
                              <>
                                <button
                                  onClick={() => openEditCountry(c)}
                                  title="Edit Country"
                                  className="p-1.5 text-slate-500 hover:text-slate-900 hover:bg-slate-100 rounded-md cursor-pointer"
                                >
                                  <Edit2 size={14} />
                                </button>
                                <button
                                  onClick={() => handleToggleCountryStatus(c)}
                                  title={c.is_active ? 'Deactivate Country' : 'Activate Country'}
                                  className={`p-1.5 rounded-md cursor-pointer ${
                                    c.is_active
                                      ? 'text-amber-600 hover:bg-amber-50'
                                      : 'text-emerald-600 hover:bg-emerald-50'
                                  }`}
                                >
                                  {c.is_active ? <PowerOff size={14} /> : <Power size={14} />}
                                </button>
                              </>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB: ORIGIN SUPPLIER MANAGEMENT */}
      {!loading && activeTab === 'suppliers' && (
        <div className="space-y-4">
          <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm flex flex-col md:flex-row gap-3 items-center justify-between">
            <div className="flex flex-col sm:flex-row gap-3 flex-1 w-full">
              <div className="relative flex-1">
                <Search size={15} className="absolute left-3 top-2.5 text-slate-400" />
                <input
                  type="text"
                  placeholder="Search origin suppliers..."
                  value={supplierSearch}
                  onChange={(e) => setSupplierSearch(e.target.value)}
                  className="w-full pl-9 pr-3 py-2 border border-slate-200 rounded-lg text-xs"
                />
              </div>
              <div className="flex items-center gap-2">
                <Filter size={14} className="text-slate-400" />
                <select
                  value={supplierFilterCountry}
                  onChange={(e) => setSupplierFilterCountry(e.target.value)}
                  className="px-3 py-2 border border-slate-200 rounded-lg text-xs bg-white"
                >
                  <option value="">All Countries</option>
                  {countries.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} {!c.is_active ? '(Inactive)' : ''}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            {canManageSuppliers && (
              <button
                onClick={() => openAddSupplier(supplierFilterCountry)}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-green-600 hover:bg-green-700 text-white text-xs font-semibold rounded-lg transition cursor-pointer"
              >
                <Plus size={15} /> Add Origin Supplier
              </button>
            )}
          </div>

          <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
            {filteredSuppliers.length === 0 ? (
              <div className="p-10 text-center text-slate-500">
                <Building2 size={32} className="mx-auto mb-2 text-slate-300" />
                <p className="text-sm font-medium">No origin suppliers found.</p>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-sm">
                  <thead>
                    <tr className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-500 uppercase tracking-wider">
                      <th className="px-5 py-3">Supplier Name &amp; Code</th>
                      <th className="px-5 py-3">Country of Origin</th>
                      <th className="px-5 py-3">Contact</th>
                      <th className="px-5 py-3 text-right">Shipments</th>
                      <th className="px-5 py-3 text-right">Received (Eggs)</th>
                      <th className="px-5 py-3">Status</th>
                      <th className="px-5 py-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {filteredSuppliers.map((s) => (
                      <tr key={s.id} className="hover:bg-slate-50">
                        <td className="px-5 py-3.5">
                          <div className="font-semibold text-slate-900">{s.name}</div>
                          <div className="text-xs font-mono text-slate-400">{s.supplier_code}</div>
                        </td>
                        <td className="px-5 py-3.5">
                          <span className="font-medium text-slate-800">{s.country_name}</span>
                          {!s.country_is_active && (
                            <span className="ml-1.5 text-[10px] font-semibold px-1.5 py-0.5 rounded bg-amber-100 text-amber-800">
                              Country Inactive
                            </span>
                          )}
                        </td>
                        <td className="px-5 py-3.5 text-xs text-slate-600">
                          <div>{s.contact_person || '—'}</div>
                          {s.phone && <div className="text-slate-400">{s.phone}</div>}
                        </td>
                        <td className="px-5 py-3.5 text-right text-xs text-slate-700">{s.receipt_count}</td>
                        <td className="px-5 py-3.5 text-right font-semibold text-slate-900">
                          {(s.total_eggs_received || 0).toLocaleString()}
                        </td>
                        <td className="px-5 py-3.5">
                          <span
                            className={`px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                              s.is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-700'
                            }`}
                          >
                            {s.is_active ? 'Active' : 'Inactive'}
                          </span>
                        </td>
                        <td className="px-5 py-3.5 text-right">
                          {canManageSuppliers && (
                            <div className="inline-flex items-center gap-2">
                              <button
                                onClick={() => openEditSupplier(s)}
                                title="Edit Supplier"
                                className="p-1.5 text-slate-500 hover:text-slate-900 hover:bg-slate-100 rounded-md cursor-pointer"
                              >
                                <Edit2 size={14} />
                              </button>
                              <button
                                onClick={() => handleToggleSupplierStatus(s)}
                                title={s.is_active ? 'Deactivate Supplier' : 'Activate Supplier'}
                                className={`p-1.5 rounded-md cursor-pointer ${
                                  s.is_active
                                    ? 'text-amber-600 hover:bg-amber-50'
                                    : 'text-emerald-600 hover:bg-emerald-50'
                                }`}
                              >
                                {s.is_active ? <PowerOff size={14} /> : <Power size={14} />}
                              </button>
                            </div>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB: EGG BRAND / PRODUCT SELECTION & CONFIGURATION */}
      {!loading && activeTab === 'brands' && (
        <div className="space-y-4">
          <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm flex flex-col sm:flex-row gap-3 items-center justify-between">
            <div className="relative w-full sm:max-w-sm">
              <Search size={15} className="absolute left-3 top-2.5 text-slate-400" />
              <input
                type="text"
                placeholder="Search brands / products..."
                value={brandSearch}
                onChange={(e) => setBrandSearch(e.target.value)}
                className="w-full pl-9 pr-3 py-2 border border-slate-200 rounded-lg text-xs"
              />
            </div>
            {canManageBrands && (
              <button
                onClick={openAddBrand}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-green-600 hover:bg-green-700 text-white text-xs font-semibold rounded-lg transition cursor-pointer"
              >
                <Plus size={15} /> Add Brand / Product
              </button>
            )}
          </div>

          <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
            {filteredBrands.length === 0 ? (
              <div className="p-10 text-center text-slate-500">
                <Tag size={32} className="mx-auto mb-2 text-slate-300" />
                <p className="text-sm font-medium">No egg brands / products configured yet.</p>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-sm">
                  <thead>
                    <tr className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-500 uppercase tracking-wider">
                      <th className="px-5 py-3">Brand / Product Name</th>
                      <th className="px-5 py-3">Code</th>
                      <th className="px-5 py-3">Brand</th>
                      <th className="px-5 py-3 text-right">Shipments</th>
                      <th className="px-5 py-3 text-right">Received (Eggs)</th>
                      <th className="px-5 py-3">Status</th>
                      <th className="px-5 py-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {filteredBrands.map((b) => (
                      <tr key={b.id} className="hover:bg-slate-50">
                        <td className="px-5 py-3.5">
                          <div className="font-semibold text-slate-900">{b.name}</div>
                          {b.catalog_product_name && (
                            <div className="text-[11px] text-slate-400">
                              Catalogue Ref: {b.catalog_product_name}
                            </div>
                          )}
                        </td>
                        <td className="px-5 py-3.5 font-mono text-xs text-slate-600">{b.code || '—'}</td>
                        <td className="px-5 py-3.5 text-xs text-slate-700">{b.brand || '—'}</td>
                        <td className="px-5 py-3.5 text-right text-xs text-slate-700">{b.receipt_count}</td>
                        <td className="px-5 py-3.5 text-right font-semibold text-slate-900">
                          {(b.total_eggs_received || 0).toLocaleString()}
                        </td>
                        <td className="px-5 py-3.5">
                          <span
                            className={`px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                              b.is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-700'
                            }`}
                          >
                            {b.is_active ? 'Active' : 'Inactive'}
                          </span>
                        </td>
                        <td className="px-5 py-3.5 text-right">
                          {canManageBrands && (
                            <div className="inline-flex items-center gap-2">
                              <button
                                onClick={() => openEditBrand(b)}
                                title="Edit Brand / Product"
                                className="p-1.5 text-slate-500 hover:text-slate-900 hover:bg-slate-100 rounded-md cursor-pointer"
                              >
                                <Edit2 size={14} />
                              </button>
                              <button
                                onClick={() => handleToggleBrandStatus(b)}
                                title={b.is_active ? 'Deactivate' : 'Activate'}
                                className={`p-1.5 rounded-md cursor-pointer ${
                                  b.is_active
                                    ? 'text-amber-600 hover:bg-amber-50'
                                    : 'text-emerald-600 hover:bg-emerald-50'
                                }`}
                              >
                                {b.is_active ? <PowerOff size={14} /> : <Power size={14} />}
                              </button>
                            </div>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB: EGG SIZES / GRADES */}
      {!loading && activeTab === 'grades' && (
        <div className="space-y-4">
          <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm flex flex-col sm:flex-row items-center justify-between gap-3">
            <p className="text-xs text-slate-600">
              Configure egg sizes and grades dynamically without hardcoding.
            </p>
            {canManageGrades && (
              <button
                onClick={openAddGrade}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-green-600 hover:bg-green-700 text-white text-xs font-semibold rounded-lg transition cursor-pointer"
              >
                <Plus size={15} /> Add Egg Size / Grade
              </button>
            )}
          </div>

          <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
            {eggGrades.length === 0 ? (
              <div className="p-10 text-center text-slate-500">
                <Egg size={32} className="mx-auto mb-2 text-slate-300" />
                <p className="text-sm font-medium">No egg sizes or grades configured yet.</p>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-sm">
                  <thead>
                    <tr className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-500 uppercase tracking-wider">
                      <th className="px-5 py-3">Size / Grade Name</th>
                      <th className="px-5 py-3">Code</th>
                      <th className="px-5 py-3">Description</th>
                      <th className="px-5 py-3 text-right">Shipments</th>
                      <th className="px-5 py-3 text-right">Received (Eggs)</th>
                      <th className="px-5 py-3">Status</th>
                      <th className="px-5 py-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {eggGrades.map((g) => (
                      <tr key={g.id} className="hover:bg-slate-50">
                        <td className="px-5 py-3.5 font-semibold text-slate-900">{g.name}</td>
                        <td className="px-5 py-3.5 font-mono text-xs text-slate-600">{g.code || '—'}</td>
                        <td className="px-5 py-3.5 text-xs text-slate-600">{g.description || '—'}</td>
                        <td className="px-5 py-3.5 text-right text-xs text-slate-700">{g.receipt_count}</td>
                        <td className="px-5 py-3.5 text-right font-semibold text-slate-900">
                          {(g.total_eggs_received || 0).toLocaleString()}
                        </td>
                        <td className="px-5 py-3.5">
                          <span
                            className={`px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                              g.is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-700'
                            }`}
                          >
                            {g.is_active ? 'Active' : 'Inactive'}
                          </span>
                        </td>
                        <td className="px-5 py-3.5 text-right">
                          {canManageGrades && (
                            <div className="inline-flex items-center gap-2">
                              <button
                                onClick={() => openEditGrade(g)}
                                title="Edit Size / Grade"
                                className="p-1.5 text-slate-500 hover:text-slate-900 hover:bg-slate-100 rounded-md cursor-pointer"
                              >
                                <Edit2 size={14} />
                              </button>
                              <button
                                onClick={() => handleToggleGradeStatus(g)}
                                title={g.is_active ? 'Deactivate' : 'Activate'}
                                className={`p-1.5 rounded-md cursor-pointer ${
                                  g.is_active
                                    ? 'text-amber-600 hover:bg-amber-50'
                                    : 'text-emerald-600 hover:bg-emerald-50'
                                }`}
                              >
                                {g.is_active ? <PowerOff size={14} /> : <Power size={14} />}
                              </button>
                            </div>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB: PACKAGING UNITS */}
      {!loading && activeTab === 'units' && (
        <div className="space-y-4">
          <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm flex flex-col sm:flex-row items-center justify-between gap-3">
            <p className="text-xs text-slate-600">
              Configurable packaging units for origin stock intake (initially PIECE=1, BOX=12, TRAY=30, CARTON=360).
            </p>
            {canManageUnits && (
              <button
                onClick={openAddUnit}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-green-600 hover:bg-green-700 text-white text-xs font-semibold rounded-lg transition cursor-pointer"
              >
                <Plus size={15} /> Add Packaging Unit
              </button>
            )}
          </div>

          <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-sm">
                <thead>
                  <tr className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-500 uppercase tracking-wider">
                    <th className="px-5 py-3">Unit Name</th>
                    <th className="px-5 py-3 text-right">Eggs Per Unit</th>
                    <th className="px-5 py-3">Description</th>
                    <th className="px-5 py-3 text-right">Shipments</th>
                    <th className="px-5 py-3">Status</th>
                    <th className="px-5 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {packagingUnits.map((u) => (
                    <tr key={u.id} className="hover:bg-slate-50">
                      <td className="px-5 py-3.5 font-semibold text-slate-900">{u.name}</td>
                      <td className="px-5 py-3.5 text-right font-mono text-xs text-slate-800">
                        {u.eggs_per_unit.toLocaleString()}
                      </td>
                      <td className="px-5 py-3.5 text-xs text-slate-600">{u.description || '—'}</td>
                      <td className="px-5 py-3.5 text-right text-xs text-slate-700">{u.receipt_count}</td>
                      <td className="px-5 py-3.5">
                        <span
                          className={`px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                            u.is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-700'
                          }`}
                        >
                          {u.is_active ? 'Active' : 'Inactive'}
                        </span>
                      </td>
                      <td className="px-5 py-3.5 text-right">
                        {canManageUnits && (
                          <div className="inline-flex items-center gap-2">
                            <button
                              onClick={() => openEditUnit(u)}
                              title="Edit Packaging Unit"
                              className="p-1.5 text-slate-500 hover:text-slate-900 hover:bg-slate-100 rounded-md cursor-pointer"
                            >
                              <Edit2 size={14} />
                            </button>
                            <button
                              onClick={() => handleToggleUnitStatus(u)}
                              title={u.is_active ? 'Deactivate' : 'Activate'}
                              className={`p-1.5 rounded-md cursor-pointer ${
                                u.is_active
                                  ? 'text-amber-600 hover:bg-amber-50'
                                  : 'text-emerald-600 hover:bg-emerald-50'
                              }`}
                            >
                              {u.is_active ? <PowerOff size={14} /> : <Power size={14} />}
                            </button>
                          </div>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* TAB: STOCK ADJUSTMENTS (AUDIT TRAIL + SALES ADJUST SHORTCUT) */}
      {!loading && activeTab === 'adjustments' && (
        <div className="space-y-4">
          <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm flex flex-col sm:flex-row items-center justify-between gap-3">
            <div>
              <h2 className="text-sm font-bold text-slate-900">
                Origin Stock Adjustments &amp; Shipment Audit Trail
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Every shipment edit, quantity correction, or reversal is logged with previous/new quantities, reason, user, and timestamp.
              </p>
            </div>
            {canAdjustSales && onOpenSalesAdjust && (
              <button
                onClick={onOpenSalesAdjust}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-slate-800 hover:bg-slate-900 text-white text-xs font-semibold rounded-lg transition cursor-pointer shrink-0"
              >
                <SlidersHorizontal size={14} /> Sales Depot Audit Adjust
              </button>
            )}
          </div>

          <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
            {adjustments.length === 0 ? (
              <div className="p-10 text-center text-slate-500">
                <ClipboardList size={32} className="mx-auto mb-2 text-slate-300" />
                <p className="text-sm">No origin shipment edits or adjustments recorded yet.</p>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-xs">
                  <thead>
                    <tr className="bg-slate-50 border-b border-slate-200 font-semibold text-slate-500 uppercase tracking-wider">
                      <th className="px-4 py-3">Date &amp; Time</th>
                      <th className="px-4 py-3">Shipment #</th>
                      <th className="px-4 py-3">Type</th>
                      <th className="px-4 py-3">Previous &rarr; New Qty</th>
                      <th className="px-4 py-3">Reason &amp; Field Changes</th>
                      <th className="px-4 py-3">User</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {adjustments.map((adj) => (
                      <tr key={adj.id} className="hover:bg-slate-50">
                        <td className="px-4 py-3 text-slate-600">
                          {new Date(adj.created_at).toLocaleString()}
                        </td>
                        <td className="px-4 py-3 font-mono font-semibold text-slate-900">
                          {adj.receipt_number}
                        </td>
                        <td className="px-4 py-3">
                          <span
                            className={`px-2 py-0.5 rounded-full font-semibold ${
                              adj.adjustment_type === 'REVERSAL'
                                ? 'bg-red-100 text-red-700'
                                : adj.adjustment_type === 'CORRECTION'
                                ? 'bg-amber-100 text-amber-800'
                                : 'bg-blue-100 text-blue-800'
                            }`}
                          >
                            {adj.adjustment_type_display}
                          </span>
                        </td>
                        <td className="px-4 py-3">
                          <div className="font-medium text-slate-800">
                            {adj.previous_display} &rarr; {adj.new_display}
                          </div>
                          <div className="text-slate-500">
                            Delta: {adj.delta_quantity >= 0 ? '+' : ''}
                            {adj.delta_quantity.toLocaleString()} eggs
                          </div>
                        </td>
                        <td className="px-4 py-3">
                          <div className="font-medium text-slate-800">{adj.reason}</div>
                          {adj.changes_summary && Object.keys(adj.changes_summary).length > 0 && (
                            <div className="text-[11px] text-slate-500 mt-1 space-y-0.5">
                              {Object.entries(adj.changes_summary).map(([field, diff]) => (
                                <div key={field}>
                                  <span className="font-semibold">{field}:</span> {String(diff.old ?? '—')} &rarr;{' '}
                                  {String(diff.new ?? '—')}
                                </div>
                              ))}
                            </div>
                          )}
                        </td>
                        <td className="px-4 py-3 text-slate-700">{adj.adjusted_by_name}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* MODAL: EDIT SHIPMENT (AUDITED - OWNER/MANAGER ONLY) */}
      {isEditShipmentOpen && editingShipment && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="bg-white rounded-2xl shadow-xl w-full max-w-2xl overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-slate-900">
                  Edit Shipment {editingShipment.receipt_number}
                </h3>
                <p className="text-xs text-slate-500">
                  Original received: {editingShipment.base_quantity.toLocaleString()} eggs &middot;
                  Current balance: {editingShipment.current_eggs.toLocaleString()} eggs
                </p>
              </div>
              <button
                onClick={() => setIsEditShipmentOpen(false)}
                className="text-slate-400 hover:text-slate-600 cursor-pointer"
              >
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleEditShipmentSubmit} className="p-6 space-y-4 max-h-[85vh] overflow-y-auto">
              {editShipmentError && (
                <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-xs">
                  {editShipmentError}
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Target Warehouse *</label>
                  <select
                    required
                    value={editShipmentForm.warehouse_id}
                    onChange={(e) => setEditShipmentForm({ ...editShipmentForm, warehouse_id: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white"
                  >
                    {warehouses
                      .filter((w) => w.is_active || w.id === editingShipment.warehouse)
                      .map((w) => (
                        <option key={w.id} value={w.id}>
                          {w.name}
                        </option>
                      ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Country of Origin *</label>
                  <select
                    required
                    value={editShipmentForm.country_id}
                    onChange={(e) => handleEditShipmentCountryChange(e.target.value)}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white"
                  >
                    {countries
                      .filter((c) => c.is_active || c.id === editingShipment.country)
                      .map((c) => (
                        <option key={c.id} value={c.id}>
                          {c.name} {!c.is_active ? '(Inactive)' : ''}
                        </option>
                      ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Origin Supplier *</label>
                  <select
                    required
                    value={editShipmentForm.supplier_id}
                    onChange={(e) => setEditShipmentForm({ ...editShipmentForm, supplier_id: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white"
                  >
                    <option value="">Select Supplier...</option>
                    {editCountrySuppliers.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name} ({s.supplier_code})
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Egg Brand / Product *</label>
                  <select
                    required
                    value={editShipmentForm.brand_product_id}
                    onChange={(e) =>
                      setEditShipmentForm({ ...editShipmentForm, brand_product_id: e.target.value })
                    }
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white"
                  >
                    {brandProducts
                      .filter((b) => b.is_active || b.id === editingShipment.brand_product)
                      .map((b) => (
                        <option key={b.id} value={b.id}>
                          {b.name}
                        </option>
                      ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Egg Size / Grade *</label>
                  <select
                    required
                    value={editShipmentForm.egg_grade_id}
                    onChange={(e) => setEditShipmentForm({ ...editShipmentForm, egg_grade_id: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white"
                  >
                    {eggGrades
                      .filter((g) => g.is_active || g.id === editingShipment.egg_grade)
                      .map((g) => (
                        <option key={g.id} value={g.id}>
                          {g.name}
                        </option>
                      ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Batch Number *</label>
                  <input
                    type="text"
                    required
                    value={editShipmentForm.batch_reference}
                    onChange={(e) =>
                      setEditShipmentForm({ ...editShipmentForm, batch_reference: e.target.value })
                    }
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Packaging Unit</label>
                  <select
                    value={editShipmentForm.packaging_unit_id}
                    onChange={(e) =>
                      setEditShipmentForm({ ...editShipmentForm, packaging_unit_id: e.target.value })
                    }
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white"
                  >
                    <option value="">
                      Keep Current ({editingShipment.current_unit_label || editingShipment.unit_label})
                    </option>
                    {packagingUnits
                      .filter((u) => u.is_active || u.id === editingShipment.packaging_unit)
                      .map((u) => (
                        <option key={u.id} value={u.id}>
                          {u.name} ({u.eggs_per_unit} eggs)
                        </option>
                      ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Corrected Unit Quantity *
                  </label>
                  <input
                    type="number"
                    required
                    min={1}
                    value={editShipmentForm.quantity}
                    onChange={(e) => setEditShipmentForm({ ...editShipmentForm, quantity: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Received Date *</label>
                  <input
                    type="date"
                    required
                    value={editShipmentForm.receipt_date}
                    onChange={(e) => setEditShipmentForm({ ...editShipmentForm, receipt_date: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Expiry Date</label>
                  <input
                    type="date"
                    value={editShipmentForm.expiry_date}
                    onChange={(e) => setEditShipmentForm({ ...editShipmentForm, expiry_date: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Supplier PO / Invoice Reference
                </label>
                <input
                  type="text"
                  value={editShipmentForm.po_invoice_reference}
                  onChange={(e) =>
                    setEditShipmentForm({ ...editShipmentForm, po_invoice_reference: e.target.value })
                  }
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Notes</label>
                <textarea
                  rows={2}
                  value={editShipmentForm.notes}
                  onChange={(e) => setEditShipmentForm({ ...editShipmentForm, notes: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Reason for Edit / Correction *
                </label>
                <textarea
                  rows={2}
                  required
                  placeholder="Required audit reason..."
                  value={editShipmentForm.reason}
                  onChange={(e) => setEditShipmentForm({ ...editShipmentForm, reason: e.target.value })}
                  className="w-full px-3 py-2 border border-amber-300 bg-amber-50/40 rounded-lg text-sm"
                />
              </div>

              {editPreviewTotalEggs > 0 && (
                <div className="p-3 rounded-lg bg-blue-50 border border-blue-200 text-xs text-blue-900 font-semibold">
                  New Effective Balance: {editPreviewTotalEggs.toLocaleString()} eggs (Adjustment:{' '}
                  {editPreviewTotalEggs - editingShipment.current_eggs >= 0 ? '+' : ''}
                  {(editPreviewTotalEggs - editingShipment.current_eggs).toLocaleString()} eggs)
                </div>
              )}

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setIsEditShipmentOpen(false)}
                  className="px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-lg cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={editShipmentSubmitting}
                  className="px-4 py-2 text-xs font-semibold bg-green-600 hover:bg-green-700 text-white rounded-lg disabled:opacity-50 cursor-pointer"
                >
                  {editShipmentSubmitting ? 'Saving Audit...' : 'Save Audited Edit'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: REVERSE SHIPMENT */}
      {reversingShipment && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="bg-white rounded-2xl shadow-xl w-full max-w-md overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
              <h3 className="text-base font-bold text-red-700">
                Reverse Shipment {reversingShipment.receipt_number}
              </h3>
              <button
                onClick={() => setReversingShipment(null)}
                className="text-slate-400 hover:text-slate-600 cursor-pointer"
              >
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleReverseSubmit} className="p-6 space-y-4">
              {reverseError && (
                <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-xs">
                  {reverseError}
                </div>
              )}
              <p className="text-xs text-slate-600">
                Reversing this shipment logs a permanent REVERSAL audit entry for{' '}
                <strong>-{reversingShipment.current_eggs.toLocaleString()} eggs</strong> and brings its current balance to 0 without deleting the historical record.
              </p>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Reason for Reversal *</label>
                <textarea
                  rows={3}
                  required
                  value={reverseReason}
                  onChange={(e) => setReverseReason(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setReversingShipment(null)}
                  className="px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-lg cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={reverseSubmitting}
                  className="px-4 py-2 text-xs font-semibold bg-red-600 hover:bg-red-700 text-white rounded-lg disabled:opacity-50 cursor-pointer"
                >
                  {reverseSubmitting ? 'Reversing...' : 'Confirm Reversal'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: SHIPMENT AUDIT TRAIL */}
      {auditShipment && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="bg-white rounded-2xl shadow-xl w-full max-w-2xl overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-slate-900">
                  Audit Trail — {auditShipment.receipt_number}
                </h3>
                <p className="text-xs text-slate-500">
                  Original Received: {auditShipment.base_quantity.toLocaleString()} eggs &middot;
                  Adjusted: {auditShipment.adjusted_eggs >= 0 ? '+' : ''}
                  {auditShipment.adjusted_eggs.toLocaleString()} &middot; Current:{' '}
                  {auditShipment.current_eggs.toLocaleString()} eggs
                </p>
              </div>
              <button
                onClick={() => setAuditShipment(null)}
                className="text-slate-400 hover:text-slate-600 cursor-pointer"
              >
                <X size={18} />
              </button>
            </div>
            <div className="p-6 max-h-[75vh] overflow-y-auto space-y-3">
              {!auditShipment.adjustments || auditShipment.adjustments.length === 0 ? (
                <p className="text-sm text-slate-500 text-center py-6">
                  No edits or adjustments recorded for this shipment.
                </p>
              ) : (
                auditShipment.adjustments.map((adj) => (
                  <div key={adj.id} className="p-3.5 rounded-xl border border-slate-200 bg-slate-50 space-y-1.5 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-slate-900">{adj.adjustment_type_display}</span>
                      <span className="text-slate-500">{new Date(adj.created_at).toLocaleString()}</span>
                    </div>
                    <div className="text-slate-700">
                      Quantity: <strong>{adj.previous_display}</strong> &rarr;{' '}
                      <strong>{adj.new_display}</strong> ({adj.delta_quantity >= 0 ? '+' : ''}
                      {adj.delta_quantity.toLocaleString()} eggs)
                    </div>
                    <div className="text-slate-700">
                      Reason: <span className="font-medium">{adj.reason}</span>
                    </div>
                    {adj.changes_summary && Object.keys(adj.changes_summary).length > 0 && (
                      <div className="text-[11px] text-slate-600 bg-white p-2 rounded border border-slate-200">
                        {Object.entries(adj.changes_summary).map(([field, diff]) => (
                          <div key={field}>
                            <strong>{field}:</strong> {String(diff.old ?? '—')} &rarr;{' '}
                            {String(diff.new ?? '—')}
                          </div>
                        ))}
                      </div>
                    )}
                    <div className="text-[11px] text-slate-500">By: {adj.adjusted_by_name}</div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {/* MODAL: ADD / EDIT COUNTRY */}
      {isCountryModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="bg-white rounded-2xl shadow-xl w-full max-w-md overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900">
                {editingCountry ? 'Edit Country of Origin' : 'Add Country of Origin'}
              </h3>
              <button onClick={() => setIsCountryModalOpen(false)} className="text-slate-400 hover:text-slate-600 cursor-pointer">
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleCountrySubmit} className="p-6 space-y-4">
              {countryModalError && (
                <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-xs">
                  {countryModalError}
                </div>
              )}
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Country Name *</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Turkey, India, UAE, Pakistan"
                  value={countryForm.name}
                  onChange={(e) => setCountryForm({ ...countryForm, name: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Country Code (Optional)</label>
                <input
                  type="text"
                  placeholder="e.g. TR, IN, AE, PK"
                  maxLength={16}
                  value={countryForm.code}
                  onChange={(e) => setCountryForm({ ...countryForm, code: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm uppercase"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Notes</label>
                <textarea
                  rows={2}
                  value={countryForm.notes}
                  onChange={(e) => setCountryForm({ ...countryForm, notes: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>
              <label className="flex items-center gap-2 text-xs font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={countryForm.is_active}
                  onChange={(e) => setCountryForm({ ...countryForm, is_active: e.target.checked })}
                />
                <span>Country is active</span>
              </label>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setIsCountryModalOpen(false)} className="px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-lg cursor-pointer">
                  Cancel
                </button>
                <button type="submit" disabled={countrySubmitting} className="px-4 py-2 text-xs font-semibold bg-green-600 hover:bg-green-700 text-white rounded-lg disabled:opacity-50 cursor-pointer">
                  {countrySubmitting ? 'Saving...' : editingCountry ? 'Save Changes' : 'Add Country'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: ADD / EDIT SUPPLIER */}
      {isSupplierModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="bg-white rounded-2xl shadow-xl w-full max-w-lg overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900">
                {editingSupplier ? 'Edit Origin Supplier' : 'Add Origin Supplier'}
              </h3>
              <button onClick={() => setIsSupplierModalOpen(false)} className="text-slate-400 hover:text-slate-600 cursor-pointer">
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleSupplierSubmit} className="p-6 space-y-4 max-h-[85vh] overflow-y-auto">
              {supplierModalError && (
                <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-xs">
                  {supplierModalError}
                </div>
              )}
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Country of Origin *</label>
                <select
                  required
                  value={supplierForm.country}
                  onChange={(e) => setSupplierForm({ ...supplierForm, country: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white"
                >
                  <option value="">Select Country of Origin...</option>
                  {countries
                    .filter((c) => c.is_active || (editingSupplier && editingSupplier.country === c.id))
                    .map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name} {!c.is_active ? '(Inactive)' : ''}
                      </option>
                    ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Link Existing Finance / AP Supplier (Optional)
                </label>
                <select
                  value={supplierForm.linked_supplier}
                  onChange={(e) => setSupplierForm({ ...supplierForm, linked_supplier: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white"
                >
                  <option value="">-- Keep Unlinked --</option>
                  {apSuppliers.map((ap) => (
                    <option key={ap.id} value={ap.id}>
                      {ap.name} ({ap.supplier_code})
                    </option>
                  ))}
                </select>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Supplier Name *</label>
                  <input
                    type="text"
                    required
                    value={supplierForm.name}
                    onChange={(e) => setSupplierForm({ ...supplierForm, name: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Supplier Code (Optional)</label>
                  <input
                    type="text"
                    placeholder="Auto-generated if blank"
                    value={supplierForm.supplier_code}
                    onChange={(e) => setSupplierForm({ ...supplierForm, supplier_code: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                  />
                </div>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Contact Person</label>
                  <input
                    type="text"
                    value={supplierForm.contact_person}
                    onChange={(e) => setSupplierForm({ ...supplierForm, contact_person: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Phone</label>
                  <input
                    type="text"
                    value={supplierForm.phone}
                    onChange={(e) => setSupplierForm({ ...supplierForm, phone: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Email</label>
                <input
                  type="email"
                  value={supplierForm.email}
                  onChange={(e) => setSupplierForm({ ...supplierForm, email: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Address / Notes</label>
                <textarea
                  rows={2}
                  value={supplierForm.address}
                  onChange={(e) => setSupplierForm({ ...supplierForm, address: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>
              <label className="flex items-center gap-2 text-xs font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={supplierForm.is_active}
                  onChange={(e) => setSupplierForm({ ...supplierForm, is_active: e.target.checked })}
                />
                <span>Supplier is active</span>
              </label>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setIsSupplierModalOpen(false)} className="px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-lg cursor-pointer">
                  Cancel
                </button>
                <button type="submit" disabled={supplierSubmitting} className="px-4 py-2 text-xs font-semibold bg-green-600 hover:bg-green-700 text-white rounded-lg disabled:opacity-50 cursor-pointer">
                  {supplierSubmitting ? 'Saving...' : editingSupplier ? 'Save Changes' : 'Add Supplier'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: ADD / EDIT BRAND / PRODUCT */}
      {isBrandModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="bg-white rounded-2xl shadow-xl w-full max-w-md overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900">
                {editingBrand ? 'Edit Egg Brand / Product' : 'Add Egg Brand / Product'}
              </h3>
              <button onClick={() => setIsBrandModalOpen(false)} className="text-slate-400 hover:text-slate-600 cursor-pointer">
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleBrandSubmit} className="p-6 space-y-4">
              {brandModalError && (
                <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-xs">
                  {brandModalError}
                </div>
              )}
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Brand / Product Name *</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Jazeera UAE Egg, Jadeed PK"
                  value={brandForm.name}
                  onChange={(e) => setBrandForm({ ...brandForm, name: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Code (Optional)</label>
                  <input
                    type="text"
                    value={brandForm.code}
                    onChange={(e) => setBrandForm({ ...brandForm, code: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm uppercase"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Brand Label</label>
                  <input
                    type="text"
                    value={brandForm.brand}
                    onChange={(e) => setBrandForm({ ...brandForm, brand: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Description</label>
                <textarea
                  rows={2}
                  value={brandForm.description}
                  onChange={(e) => setBrandForm({ ...brandForm, description: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>
              <label className="flex items-center gap-2 text-xs font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={brandForm.is_active}
                  onChange={(e) => setBrandForm({ ...brandForm, is_active: e.target.checked })}
                />
                <span>Available for origin shipments</span>
              </label>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setIsBrandModalOpen(false)} className="px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-lg cursor-pointer">
                  Cancel
                </button>
                <button type="submit" disabled={brandSubmitting} className="px-4 py-2 text-xs font-semibold bg-green-600 hover:bg-green-700 text-white rounded-lg disabled:opacity-50 cursor-pointer">
                  {brandSubmitting ? 'Saving...' : editingBrand ? 'Save Changes' : 'Add Brand / Product'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: ADD / EDIT EGG SIZE / GRADE */}
      {isGradeModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="bg-white rounded-2xl shadow-xl w-full max-w-md overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900">
                {editingGrade ? 'Edit Egg Size / Grade' : 'Add Egg Size / Grade'}
              </h3>
              <button onClick={() => setIsGradeModalOpen(false)} className="text-slate-400 hover:text-slate-600 cursor-pointer">
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleGradeSubmit} className="p-6 space-y-4">
              {gradeModalError && (
                <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-xs">
                  {gradeModalError}
                </div>
              )}
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Egg Size / Grade Name *</label>
                <input
                  type="text"
                  required
                  value={gradeForm.name}
                  onChange={(e) => setGradeForm({ ...gradeForm, name: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Short Code</label>
                  <input
                    type="text"
                    value={gradeForm.code}
                    onChange={(e) => setGradeForm({ ...gradeForm, code: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm uppercase"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Sort Order</label>
                  <input
                    type="number"
                    min={0}
                    value={gradeForm.sort_order}
                    onChange={(e) => setGradeForm({ ...gradeForm, sort_order: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Description</label>
                <textarea
                  rows={2}
                  value={gradeForm.description}
                  onChange={(e) => setGradeForm({ ...gradeForm, description: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>
              <label className="flex items-center gap-2 text-xs font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={gradeForm.is_active}
                  onChange={(e) => setGradeForm({ ...gradeForm, is_active: e.target.checked })}
                />
                <span>Size / Grade is active</span>
              </label>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setIsGradeModalOpen(false)} className="px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-lg cursor-pointer">
                  Cancel
                </button>
                <button type="submit" disabled={gradeSubmitting} className="px-4 py-2 text-xs font-semibold bg-green-600 hover:bg-green-700 text-white rounded-lg disabled:opacity-50 cursor-pointer">
                  {gradeSubmitting ? 'Saving...' : editingGrade ? 'Save Changes' : 'Add Size / Grade'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: ADD / EDIT PACKAGING UNIT */}
      {isUnitModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="bg-white rounded-2xl shadow-xl w-full max-w-md overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900">
                {editingUnit ? 'Edit Packaging Unit' : 'Add Packaging Unit'}
              </h3>
              <button onClick={() => setIsUnitModalOpen(false)} className="text-slate-400 hover:text-slate-600 cursor-pointer">
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleUnitSubmit} className="p-6 space-y-4">
              {unitModalError && (
                <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-xs">
                  {unitModalError}
                </div>
              )}
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Unit Name *</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. PALLET, HALF_TRAY"
                  value={unitForm.name}
                  onChange={(e) => setUnitForm({ ...unitForm, name: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm uppercase"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Eggs Per Unit *</label>
                  <input
                    type="number"
                    required
                    min={1}
                    value={unitForm.eggs_per_unit}
                    onChange={(e) => setUnitForm({ ...unitForm, eggs_per_unit: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Sort Order</label>
                  <input
                    type="number"
                    min={0}
                    value={unitForm.sort_order}
                    onChange={(e) => setUnitForm({ ...unitForm, sort_order: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Description</label>
                <input
                  type="text"
                  value={unitForm.description}
                  onChange={(e) => setUnitForm({ ...unitForm, description: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>
              <label className="flex items-center gap-2 text-xs font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={unitForm.is_active}
                  onChange={(e) => setUnitForm({ ...unitForm, is_active: e.target.checked })}
                />
                <span>Packaging unit is active</span>
              </label>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setIsUnitModalOpen(false)} className="px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-lg cursor-pointer">
                  Cancel
                </button>
                <button type="submit" disabled={unitSubmitting} className="px-4 py-2 text-xs font-semibold bg-green-600 hover:bg-green-700 text-white rounded-lg disabled:opacity-50 cursor-pointer">
                  {unitSubmitting ? 'Saving...' : editingUnit ? 'Save Changes' : 'Add Unit'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
