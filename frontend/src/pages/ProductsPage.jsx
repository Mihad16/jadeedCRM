/**
 * Product & Packaging Units Management Page for Jadeed Al Jazeera CRM.
 *
 * Supports product catalog, packaging unit conversions, and price matrix configuration.
 */
import { useState, useEffect, useCallback } from 'react'
import { productApi } from '../api/products'
import { useAuth } from '../context/AuthContext'
import {
  Egg,
  Plus,
  Search,
  Filter,
  CheckCircle,
  XCircle,
  AlertCircle,
  Loader2,
  X,
  Edit2,
  Trash2,
  Eye,
  Package,
  Layers,
  DollarSign,
  Tag,
} from 'lucide-react'

const EGG_TYPE_LABELS = {
  WHITE: 'White Eggs',
  BROWN: 'Brown Eggs',
  OTHER: 'Specialty / Other',
}

const EGG_SIZE_LABELS = {
  SMALL: 'Small (<53g)',
  MEDIUM: 'Medium (53-63g)',
  LARGE: 'Large (63-73g)',
  EXTRA_LARGE: 'Extra Large (>73g)',
  MIXED: 'Mixed / Unsorted',
}

export default function ProductsPage() {
  const { isOwner, isManager, isAccountant } = useAuth()
  const canEditCatalog = isOwner || isManager
  const canEditPricing = isOwner || isManager || isAccountant

  const [products, setProducts] = useState([])
  const [packagingUnits, setPackagingUnits] = useState([])
  const [loading, setLoading] = useState(true)
  const [searchTerm, setSearchTerm] = useState('')
  const [selectedEggType, setSelectedEggType] = useState('ALL')
  const [selectedSize, setSelectedSize] = useState('ALL')
  const [errorMessage, setErrorMessage] = useState('')
  const [successMessage, setSuccessMessage] = useState('')

  // Modals & Panels
  const [isProductModalOpen, setIsProductModalOpen] = useState(false)
  const [isEditingProduct, setIsEditingProduct] = useState(false)
  const [viewingProduct, setViewingProduct] = useState(null)
  const [isPackagingModalOpen, setIsPackagingModalOpen] = useState(false)
  const [isPriceModalOpen, setIsPriceModalOpen] = useState(false)
  const [selectedProductForPrice, setSelectedProductForPrice] = useState(null)
  const [submitting, setSubmitting] = useState(false)

  // Product Form State
  const [productForm, setProductForm] = useState({
    id: null,
    product_code: '',
    name: '',
    egg_type: 'WHITE',
    size: 'MEDIUM',
    brand: '',
    default_packaging_unit: '',
    eggs_per_piece: '',
    pieces_per_carton: '',
    eggs_per_pack: '',
    description: '',
    is_active: true,
  })

  // Packaging Unit Form State
  const [unitForm, setUnitForm] = useState({
    name: 'TRAY',
    eggs_per_unit: 30,
  })

  // Price Form State
  const [priceForm, setPriceForm] = useState({
    packaging_unit: '',
    selling_price: '',
    purchase_price: '',
  })

  // Load Packaging Units
  const fetchPackagingUnits = useCallback(async () => {
    try {
      const data = await productApi.getPackagingUnits()
      setPackagingUnits(data)
    } catch {
      // Ignored
    }
  }, [])

  // Load Products
  const fetchProducts = useCallback(async () => {
    try {
      setLoading(true)
      const params = {}
      if (searchTerm.trim()) params.search = searchTerm.trim()
      if (selectedEggType !== 'ALL') params.egg_type = selectedEggType
      if (selectedSize !== 'ALL') params.size = selectedSize

      const data = await productApi.getProducts(params)
      setProducts(data)
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to load egg products.')
    } finally {
      setLoading(false)
    }
  }, [searchTerm, selectedEggType, selectedSize])

  useEffect(() => {
    fetchPackagingUnits()
  }, [fetchPackagingUnits])

  useEffect(() => {
    const delayDebounce = setTimeout(() => {
      fetchProducts()
    }, 250)
    return () => clearTimeout(delayDebounce)
  }, [fetchProducts])

  // Open Add Product
  const handleOpenAddProduct = () => {
    setIsEditingProduct(false)
    setProductForm({
      id: null,
      product_code: '',
      name: '',
      egg_type: 'WHITE',
      size: 'MEDIUM',
      brand: 'Al Jazira',
      default_packaging_unit: '',
      eggs_per_piece: '',
      pieces_per_carton: '',
      eggs_per_pack: '',
      description: '',
      is_active: true,
    })
    setIsProductModalOpen(true)
    setErrorMessage('')
    setSuccessMessage('')
  }

  // Open Edit Product
  const handleOpenEditProduct = (prod) => {
    setIsEditingProduct(true)
    setProductForm({
      id: prod.id,
      product_code: prod.product_code,
      name: prod.name,
      egg_type: prod.egg_type,
      size: prod.size,
      brand: prod.brand || '',
      default_packaging_unit: prod.default_packaging_unit || '',
      eggs_per_piece: prod.eggs_per_piece ? String(prod.eggs_per_piece) : '',
      pieces_per_carton: prod.pieces_per_carton ? String(prod.pieces_per_carton) : '',
      eggs_per_pack: prod.eggs_per_pack ? String(prod.eggs_per_pack) : '',
      description: prod.description || '',
      is_active: prod.is_active,
    })
    setIsProductModalOpen(true)
    setErrorMessage('')
    setSuccessMessage('')
  }

  // Submit Product Form
  const handleProductSubmit = async (e) => {
    e.preventDefault()
    setSubmitting(true)
    setErrorMessage('')

    try {
      const payload = { ...productForm }
      if (!payload.product_code) delete payload.product_code
      payload.default_packaging_unit = payload.default_packaging_unit || null
      const epp = payload.eggs_per_piece ? parseInt(payload.eggs_per_piece, 10) : null
      const ppc = payload.pieces_per_carton ? parseInt(payload.pieces_per_carton, 10) : null
      if ((epp && !ppc) || (!epp && ppc)) {
        setErrorMessage('Please enter both Eggs per Piece and Pieces per Carton (positive integers).')
        setSubmitting(false)
        return
      }
      if ((epp !== null && epp <= 0) || (ppc !== null && ppc <= 0)) {
        setErrorMessage('Eggs per Piece and Pieces per Carton must be positive integers.')
        setSubmitting(false)
        return
      }
      payload.eggs_per_piece = epp
      payload.pieces_per_carton = ppc
      payload.eggs_per_pack = epp && ppc ? epp * ppc : payload.eggs_per_pack ? parseInt(payload.eggs_per_pack, 10) : null

      if (isEditingProduct) {
        await productApi.updateProduct(productForm.id, payload)
        setSuccessMessage(`Product "${productForm.name}" updated successfully.`)
      } else {
        await productApi.createProduct(payload)
        setSuccessMessage(`Product "${productForm.name}" created successfully.`)
      }
      setIsProductModalOpen(false)
      fetchProducts()
    } catch (err) {
      const data = err.response?.data
      let msg = 'Failed to save product.'
      if (data) {
        if (typeof data === 'string') msg = data
        else if (data.detail) msg = data.detail
        else {
          const firstKey = Object.keys(data)[0]
          msg = `${firstKey}: ${Array.isArray(data[firstKey]) ? data[firstKey][0] : data[firstKey]}`
        }
      }
      setErrorMessage(msg)
    } finally {
      setSubmitting(false)
    }
  }

  // Delete Product
  const handleDeleteProduct = async (prod) => {
    if (!confirm(`Are you sure you want to delete product "${prod.name}"?`)) {
      return
    }

    try {
      await productApi.deleteProduct(prod.id)
      setSuccessMessage(`Product "${prod.name}" removed successfully.`)
      if (viewingProduct?.id === prod.id) setViewingProduct(null)
      fetchProducts()
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to delete product.')
    }
  }

  // Open Price Matrix Manager
  const handleOpenPriceModal = (prod) => {
    setSelectedProductForPrice(prod)
    setPriceForm({
      packaging_unit: packagingUnits[0]?.id || '',
      selling_price: '',
      purchase_price: '',
    })
    setIsPriceModalOpen(true)
    setErrorMessage('')
    setSuccessMessage('')
  }

  // Submit Price Form
  const handlePriceSubmit = async (e) => {
    e.preventDefault()
    setSubmitting(true)
    setErrorMessage('')

    try {
      await productApi.createProductPrice({
        product: selectedProductForPrice.id,
        packaging_unit: priceForm.packaging_unit,
        selling_price: priceForm.selling_price,
        purchase_price: priceForm.purchase_price || null,
        currency: 'AED',
      })
      setSuccessMessage('Packaging unit price configured successfully.')
      // Refresh current product data
      const updated = await productApi.getProduct(selectedProductForPrice.id)
      setSelectedProductForPrice(updated)
      if (viewingProduct?.id === updated.id) setViewingProduct(updated)
      fetchProducts()
      setPriceForm({ ...priceForm, selling_price: '', purchase_price: '' })
    } catch (err) {
      setErrorMessage(err.response?.data?.selling_price?.[0] || err.response?.data?.detail || 'Failed to save price.')
    } finally {
      setSubmitting(false)
    }
  }

  // Delete Price
  const handleDeletePrice = async (priceId) => {
    if (!confirm('Remove this unit price entry?')) return
    try {
      await productApi.deleteProductPrice(priceId)
      const updated = await productApi.getProduct(selectedProductForPrice.id)
      setSelectedProductForPrice(updated)
      if (viewingProduct?.id === updated.id) setViewingProduct(updated)
      fetchProducts()
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || 'Failed to remove price.')
    }
  }

  // Submit Unit Form
  const handleUnitSubmit = async (e) => {
    e.preventDefault()
    try {
      await productApi.createPackagingUnit(unitForm)
      setSuccessMessage(`Packaging unit "${unitForm.name}" created.`)
      fetchPackagingUnits()
    } catch (err) {
      setErrorMessage(err.response?.data?.detail || err.response?.data?.name?.[0] || 'Failed to add unit.')
    }
  }

  return (
    <div className="p-4 sm:p-6 max-w-7xl mx-auto space-y-6">
      {/* Top Banner & Title */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 flex items-center gap-2">
            <Egg className="text-green-600" size={24} />
            Egg Products & Pricing
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            Egg grades, color types, packaging configurations (trays, cartons, boxes), and AED selling rates.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {canEditCatalog && (
            <>
              <button
                onClick={() => setIsPackagingModalOpen(true)}
                className="inline-flex items-center justify-center gap-1.5 px-3 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-semibold rounded-lg transition cursor-pointer"
              >
                <Layers size={15} /> Packaging Units
              </button>
              <button
                onClick={handleOpenAddProduct}
                className="inline-flex items-center justify-center gap-1.5 px-3.5 py-2 bg-green-600 hover:bg-green-700 text-white text-xs font-semibold rounded-lg shadow-sm transition cursor-pointer"
              >
                <Plus size={15} /> Add Egg Product
              </button>
            </>
          )}
        </div>
      </div>

      {/* Notifications */}
      {errorMessage && (
        <div className="p-3.5 rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm flex items-center gap-2">
          <AlertCircle size={18} className="shrink-0" />
          <span>{errorMessage}</span>
        </div>
      )}
      {successMessage && (
        <div className="p-3.5 rounded-lg bg-green-50 border border-green-200 text-green-700 text-sm flex items-center gap-2">
          <CheckCircle size={18} className="shrink-0" />
          <span>{successMessage}</span>
        </div>
      )}

      {/* Filter and Search Bar */}
      <div className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm flex flex-col md:flex-row gap-3">
        <div className="relative flex-1">
          <Search size={16} className="absolute left-3 top-3 text-slate-400" />
          <input
            type="text"
            placeholder="Search by product name, code or brand..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full pl-9 pr-3 py-2 border border-slate-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-green-500"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-1.5 text-xs text-slate-500">
            <Filter size={14} />
            <span>Egg Type:</span>
          </div>
          <select
            value={selectedEggType}
            onChange={(e) => setSelectedEggType(e.target.value)}
            className="border border-slate-200 rounded-lg text-xs px-2.5 py-2 bg-white focus:outline-none focus:ring-2 focus:ring-green-500"
          >
            <option value="ALL">All Egg Colors</option>
            <option value="WHITE">White Eggs</option>
            <option value="BROWN">Brown Eggs</option>
            <option value="OTHER">Other / Specialty</option>
          </select>

          <select
            value={selectedSize}
            onChange={(e) => setSelectedSize(e.target.value)}
            className="border border-slate-200 rounded-lg text-xs px-2.5 py-2 bg-white focus:outline-none focus:ring-2 focus:ring-green-500"
          >
            <option value="ALL">All Sizes</option>
            <option value="SMALL">Small</option>
            <option value="MEDIUM">Medium</option>
            <option value="LARGE">Large</option>
            <option value="EXTRA_LARGE">Extra Large</option>
            <option value="MIXED">Mixed / Unsorted</option>
          </select>
        </div>
      </div>

      {/* Product Table */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        {loading ? (
          <div className="p-12 text-center text-slate-500">
            <Loader2 size={24} className="animate-spin mx-auto mb-2 text-green-600" />
            <p className="text-sm">Loading egg catalog...</p>
          </div>
        ) : products.length === 0 ? (
          <div className="p-12 text-center text-slate-500">
            <Egg size={36} className="mx-auto mb-2 text-slate-300" />
            <p className="text-sm font-medium">No egg products found</p>
            <p className="text-xs text-slate-400 mt-1">Add egg grades and configure their prices.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-sm">
              <thead>
                <tr className="bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-500 uppercase tracking-wider">
                  <th className="px-5 py-3">Code & Product</th>
                  <th className="px-5 py-3">Type & Size</th>
                  <th className="px-5 py-3">Brand</th>
                  <th className="px-5 py-3">Pack Capacity</th>
                  <th className="px-5 py-3">Pricing Matrix (AED)</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {products.map((p) => (
                  <tr key={p.id} className="hover:bg-slate-50 transition-colors">
                    <td className="px-5 py-3.5">
                      <div className="font-semibold text-slate-900">{p.name}</div>
                      <div className="text-xs font-mono text-slate-500">{p.product_code}</div>
                    </td>
                    <td className="px-5 py-3.5 text-xs">
                      <span className="font-semibold text-slate-800">{EGG_TYPE_LABELS[p.egg_type] || p.egg_type}</span>
                      <div className="text-slate-500 mt-0.5">{EGG_SIZE_LABELS[p.size] || p.size}</div>
                    </td>
                    <td className="px-5 py-3.5 text-xs text-slate-700">
                      {p.brand || <span className="text-slate-400">—</span>}
                    </td>
                    <td className="px-5 py-3.5 text-xs">
                      <span className="inline-flex items-center px-2 py-0.5 rounded-md bg-blue-50 border border-blue-200 text-blue-800 font-semibold">
                        {p.resolved_eggs_per_pack || p.eggs_per_pack || 1} eggs/carton
                      </span>
                      {p.eggs_per_piece && p.pieces_per_carton ? (
                        <div className="text-[11px] text-slate-600 mt-0.5">
                          {p.eggs_per_piece} eggs/pc &times; {p.pieces_per_carton} pcs/ctn
                        </div>
                      ) : p.default_packaging_unit_name ? (
                        <div className="text-[11px] text-slate-500 mt-0.5">
                          Unit: {p.default_packaging_unit_name}
                        </div>
                      ) : null}
                    </td>
                    <td className="px-5 py-3.5 text-xs">
                      {p.prices && p.prices.length > 0 ? (
                        <div className="flex flex-wrap gap-1.5">
                          {p.prices.map((pr) => (
                            <span
                              key={pr.id}
                              className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-green-50 border border-green-200 text-green-800 font-medium text-[11px]"
                            >
                              <Tag size={10} className="text-green-600" />
                              {pr.packaging_unit_name}: AED {parseFloat(pr.selling_price).toFixed(2)}
                            </span>
                          ))}
                        </div>
                      ) : (
                        <span className="text-slate-400 italic">No price set</span>
                      )}
                    </td>
                    <td className="px-5 py-3.5">
                      {p.is_active ? (
                        <span className="inline-flex items-center gap-1 text-xs text-emerald-700 font-medium">
                          <CheckCircle size={13} className="text-emerald-500" /> Active
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-xs text-slate-400 font-medium">
                          <XCircle size={13} className="text-slate-400" /> Inactive
                        </span>
                      )}
                    </td>
                    <td className="px-5 py-3.5 text-right space-x-1">
                      <button
                        onClick={() => setViewingProduct(p)}
                        title="View Product Details"
                        className="text-slate-500 hover:text-slate-800 p-1.5 rounded-lg hover:bg-slate-100 transition cursor-pointer"
                      >
                        <Eye size={16} />
                      </button>
                      {canEditPricing && (
                        <button
                          onClick={() => handleOpenPriceModal(p)}
                          title="Manage Pricing"
                          className="text-emerald-600 hover:text-emerald-800 p-1.5 rounded-lg hover:bg-emerald-50 transition cursor-pointer"
                        >
                          <DollarSign size={16} />
                        </button>
                      )}
                      {canEditCatalog && (
                        <>
                          <button
                            onClick={() => handleOpenEditProduct(p)}
                            title="Edit Product"
                            className="text-blue-600 hover:text-blue-800 p-1.5 rounded-lg hover:bg-blue-50 transition cursor-pointer"
                          >
                            <Edit2 size={16} />
                          </button>
                          <button
                            onClick={() => handleDeleteProduct(p)}
                            title="Delete Product"
                            className="text-red-500 hover:text-red-700 p-1.5 rounded-lg hover:bg-red-50 transition cursor-pointer"
                          >
                            <Trash2 size={16} />
                          </button>
                        </>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Add / Edit Product Modal */}
      {isProductModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 overflow-y-auto">
          <div className="bg-white rounded-2xl shadow-xl max-w-lg w-full p-6 relative my-8">
            <button
              onClick={() => setIsProductModalOpen(false)}
              className="absolute top-4 right-4 text-slate-400 hover:text-slate-600 cursor-pointer"
            >
              <X size={20} />
            </button>
            <h2 className="text-lg font-bold text-slate-900 mb-1">
              {isEditingProduct ? 'Edit Egg Product' : 'Add Egg Product Grade'}
            </h2>
            <p className="text-xs text-slate-500 mb-4">
              Define the egg color, grade size, brand, and specifications.
            </p>

            <form onSubmit={handleProductSubmit} className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Product Code (Optional)
                  </label>
                  <input
                    type="text"
                    value={productForm.product_code}
                    onChange={(e) => setProductForm({ ...productForm, product_code: e.target.value })}
                    placeholder="Auto-generated if blank (PRD-0001)"
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-green-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Product Name *
                  </label>
                  <input
                    type="text"
                    required
                    value={productForm.name}
                    onChange={(e) => setProductForm({ ...productForm, name: e.target.value })}
                    placeholder="e.g. White Table Eggs — Large"
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-green-500 focus:outline-none"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Egg Color / Type *
                  </label>
                  <select
                    value={productForm.egg_type}
                    onChange={(e) => setProductForm({ ...productForm, egg_type: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white focus:ring-2 focus:ring-green-500 focus:outline-none"
                  >
                    <option value="WHITE">White Eggs</option>
                    <option value="BROWN">Brown Eggs</option>
                    <option value="OTHER">Other / Specialty</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Size / Grade *
                  </label>
                  <select
                    value={productForm.size}
                    onChange={(e) => setProductForm({ ...productForm, size: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white focus:ring-2 focus:ring-green-500 focus:outline-none"
                  >
                    <option value="SMALL">Small (&lt;53g)</option>
                    <option value="MEDIUM">Medium (53-63g)</option>
                    <option value="LARGE">Large (63-73g)</option>
                    <option value="EXTRA_LARGE">Extra Large (&gt;73g)</option>
                    <option value="MIXED">Mixed / Unsorted</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Brand Name (Optional)
                </label>
                <input
                  type="text"
                  value={productForm.brand}
                  onChange={(e) => setProductForm({ ...productForm, brand: e.target.value })}
                  placeholder="e.g. Al Jazira, Al Jazira Gold"
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-green-500 focus:outline-none"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 bg-slate-50 p-3 rounded-xl border border-slate-200">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Eggs per Piece *
                  </label>
                  <input
                    type="number"
                    min="1"
                    step="1"
                    value={productForm.eggs_per_piece}
                    onChange={(e) => {
                      const val = e.target.value
                      const eppNum = parseInt(val, 10)
                      const ppcNum = parseInt(productForm.pieces_per_carton, 10)
                      setProductForm({
                        ...productForm,
                        eggs_per_piece: val,
                        eggs_per_pack: eppNum > 0 && ppcNum > 0 ? String(eppNum * ppcNum) : productForm.eggs_per_pack,
                      })
                    }}
                    placeholder="e.g. 15, 20, 30, 6"
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white focus:ring-2 focus:ring-green-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Pieces per Carton *
                  </label>
                  <input
                    type="number"
                    min="1"
                    step="1"
                    value={productForm.pieces_per_carton}
                    onChange={(e) => {
                      const val = e.target.value
                      const eppNum = parseInt(productForm.eggs_per_piece, 10)
                      const ppcNum = parseInt(val, 10)
                      setProductForm({
                        ...productForm,
                        pieces_per_carton: val,
                        eggs_per_pack: eppNum > 0 && ppcNum > 0 ? String(eppNum * ppcNum) : productForm.eggs_per_pack,
                      })
                    }}
                    placeholder="e.g. 24, 10, 12, 60"
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white focus:ring-2 focus:ring-green-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Default Packaging Unit
                  </label>
                  <select
                    value={productForm.default_packaging_unit}
                    onChange={(e) => {
                      const unitId = e.target.value
                      const selectedUnit = packagingUnits.find((u) => u.id === unitId)
                      setProductForm({
                        ...productForm,
                        default_packaging_unit: unitId,
                        eggs_per_pack:
                          productForm.eggs_per_pack || (selectedUnit ? String(selectedUnit.eggs_per_unit) : ''),
                      })
                    }}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white focus:ring-2 focus:ring-green-500 focus:outline-none"
                  >
                    <option value="">-- Select Default Unit --</option>
                    {packagingUnits.map((u) => (
                      <option key={u.id} value={u.id}>
                        {u.name_display || u.name} ({u.eggs_per_unit} eggs)
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Eggs Per Carton (Auto-calculated)
                  </label>
                  <input
                    type="number"
                    min="1"
                    step="1"
                    readOnly={Boolean(productForm.eggs_per_piece && productForm.pieces_per_carton)}
                    value={productForm.eggs_per_pack}
                    onChange={(e) => setProductForm({ ...productForm, eggs_per_pack: e.target.value })}
                    placeholder="e.g. 360, 200"
                    className={`w-full px-3 py-2 border border-slate-300 rounded-lg text-sm font-semibold focus:ring-2 focus:ring-green-500 focus:outline-none ${
                      productForm.eggs_per_piece && productForm.pieces_per_carton
                        ? 'bg-emerald-50 text-emerald-900 border-emerald-300'
                        : 'bg-white'
                    }`}
                  />
                </div>
                <p className="sm:col-span-2 text-[11px] text-slate-500">
                  Formula: <strong>Eggs per Carton = Eggs per Piece &times; Pieces per Carton</strong> (e.g. 15 &times; 24 = 360, 20 &times; 10 = 200). Changing this later does not alter historical stock balances.
                </p>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Description & Specifications
                </label>
                <textarea
                  rows="2"
                  value={productForm.description}
                  onChange={(e) => setProductForm({ ...productForm, description: e.target.value })}
                  placeholder="Grade quality, shelf life, storage instructions..."
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:ring-2 focus:ring-green-500 focus:outline-none"
                />
              </div>

              <div className="flex items-center gap-2 pt-1">
                <input
                  type="checkbox"
                  id="prod_is_active"
                  checked={productForm.is_active}
                  onChange={(e) => setProductForm({ ...productForm, is_active: e.target.checked })}
                  className="rounded text-green-600 focus:ring-green-500"
                />
                <label htmlFor="prod_is_active" className="text-xs font-semibold text-slate-700">
                  Product is active and visible to salesmen and warehouse
                </label>
              </div>

              <div className="flex items-center justify-end gap-3 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setIsProductModalOpen(false)}
                  className="px-4 py-2 border border-slate-300 text-slate-700 rounded-lg text-sm hover:bg-slate-50 cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="px-4 py-2 bg-green-600 hover:bg-green-700 text-white rounded-lg text-sm font-semibold flex items-center gap-2 disabled:opacity-50 cursor-pointer"
                >
                  {submitting && <Loader2 size={16} className="animate-spin" />}
                  {isEditingProduct ? 'Save Changes' : 'Create Product'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Pricing Management Modal */}
      {isPriceModalOpen && selectedProductForPrice && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 overflow-y-auto">
          <div className="bg-white rounded-2xl shadow-xl max-w-xl w-full p-6 relative my-8">
            <button
              onClick={() => setIsPriceModalOpen(false)}
              className="absolute top-4 right-4 text-slate-400 hover:text-slate-600 cursor-pointer"
            >
              <X size={20} />
            </button>
            <h2 className="text-lg font-bold text-slate-900 mb-1">
              Pricing Matrix — {selectedProductForPrice.name}
            </h2>
            <p className="text-xs text-slate-500 mb-4">
              Configure selling rates and purchase costs per packaging unit.
            </p>

            {/* Existing Prices Table */}
            <div className="bg-slate-50 border border-slate-200 rounded-xl overflow-hidden mb-5">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-100 text-slate-600 font-semibold border-b border-slate-200">
                  <tr>
                    <th className="px-3.5 py-2">Packaging Unit</th>
                    <th className="px-3.5 py-2">Eggs/Unit</th>
                    <th className="px-3.5 py-2">Selling Price</th>
                    <th className="px-3.5 py-2">Purchase Cost</th>
                    <th className="px-3.5 py-2 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200">
                  {selectedProductForPrice.prices && selectedProductForPrice.prices.length > 0 ? (
                    selectedProductForPrice.prices.map((pr) => (
                      <tr key={pr.id}>
                        <td className="px-3.5 py-2 font-semibold text-slate-800">{pr.packaging_unit_name}</td>
                        <td className="px-3.5 py-2 text-slate-600">{pr.eggs_per_unit} eggs</td>
                        <td className="px-3.5 py-2 font-bold text-emerald-700">AED {parseFloat(pr.selling_price).toFixed(2)}</td>
                        <td className="px-3.5 py-2 text-slate-500">
                          {pr.purchase_price ? `AED ${parseFloat(pr.purchase_price).toFixed(2)}` : '—'}
                        </td>
                        <td className="px-3.5 py-2 text-right">
                          <button
                            onClick={() => handleDeletePrice(pr.id)}
                            className="text-red-500 hover:text-red-700 p-1 rounded cursor-pointer"
                            title="Delete Price"
                          >
                            <Trash2 size={14} />
                          </button>
                        </td>
                      </tr>
                    ))
                  ) : (
                    <tr>
                      <td colSpan="5" className="px-3.5 py-3 text-center text-slate-400 italic">
                        No prices configured yet for this product.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>

            {/* Add Price Entry Form */}
            <form onSubmit={handlePriceSubmit} className="space-y-3 p-4 bg-slate-50 rounded-xl border border-slate-200">
              <h4 className="text-xs font-bold text-slate-800">Add or Update Unit Price</h4>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label className="block text-[11px] font-semibold text-slate-600 mb-1">Unit</label>
                  <select
                    value={priceForm.packaging_unit}
                    onChange={(e) => setPriceForm({ ...priceForm, packaging_unit: e.target.value })}
                    required
                    className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg text-xs bg-white"
                  >
                    {packagingUnits.map((u) => (
                      <option key={u.id} value={u.id}>
                        {u.name_display || u.name} ({u.eggs_per_unit} eggs)
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-slate-600 mb-1">Selling Price (AED) *</label>
                  <input
                    type="number"
                    step="0.01"
                    min="0.01"
                    required
                    value={priceForm.selling_price}
                    onChange={(e) => setPriceForm({ ...priceForm, selling_price: e.target.value })}
                    placeholder="18.50"
                    className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg text-xs focus:ring-2 focus:ring-green-500"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-slate-600 mb-1">Purchase Cost (AED)</label>
                  <input
                    type="number"
                    step="0.01"
                    min="0"
                    value={priceForm.purchase_price}
                    onChange={(e) => setPriceForm({ ...priceForm, purchase_price: e.target.value })}
                    placeholder="15.00"
                    className="w-full px-2.5 py-1.5 border border-slate-300 rounded-lg text-xs focus:ring-2 focus:ring-green-500"
                  />
                </div>
              </div>
              <div className="flex justify-end pt-1">
                <button
                  type="submit"
                  disabled={submitting}
                  className="px-3.5 py-1.5 bg-green-600 hover:bg-green-700 text-white rounded-lg text-xs font-semibold cursor-pointer"
                >
                  Save Price
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Packaging Units Manager Modal */}
      {isPackagingModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 overflow-y-auto">
          <div className="bg-white rounded-2xl shadow-xl max-w-md w-full p-6 relative my-8">
            <button
              onClick={() => setIsPackagingModalOpen(false)}
              className="absolute top-4 right-4 text-slate-400 hover:text-slate-600 cursor-pointer"
            >
              <X size={20} />
            </button>
            <h2 className="text-lg font-bold text-slate-900 mb-1">Packaging Units</h2>
            <p className="text-xs text-slate-500 mb-4">
              Standard egg distribution units and egg counts per unit.
            </p>

            <div className="space-y-2 mb-4">
              {packagingUnits.map((u) => (
                <div
                  key={u.id}
                  className="flex items-center justify-between p-2.5 bg-slate-50 border border-slate-200 rounded-lg text-xs"
                >
                  <div className="flex items-center gap-2">
                    <Package size={16} className="text-green-600" />
                    <span className="font-semibold text-slate-800">{u.name_display || u.name}</span>
                  </div>
                  <span className="font-mono text-slate-600 bg-white px-2 py-0.5 rounded border border-slate-200">
                    {u.eggs_per_unit} eggs
                  </span>
                </div>
              ))}
            </div>

            <form onSubmit={handleUnitSubmit} className="p-3 bg-slate-50 border border-slate-200 rounded-xl space-y-3">
              <h4 className="text-xs font-bold text-slate-800">Add Packaging Unit</h4>
              <div className="grid grid-cols-2 gap-2">
                <select
                  value={unitForm.name}
                  onChange={(e) => setUnitForm({ ...unitForm, name: e.target.value })}
                  className="border border-slate-300 rounded-lg text-xs p-1.5 bg-white"
                >
                  <option value="TRAY">Tray</option>
                  <option value="CARTON">Carton</option>
                  <option value="BOX">Box</option>
                  <option value="CRATE">Crate</option>
                  <option value="PIECE">Piece</option>
                  <option value="OTHER">Other</option>
                </select>
                <input
                  type="number"
                  min="1"
                  required
                  value={unitForm.eggs_per_unit}
                  onChange={(e) => setUnitForm({ ...unitForm, eggs_per_unit: parseInt(e.target.value) || 1 })}
                  placeholder="Eggs count"
                  className="border border-slate-300 rounded-lg text-xs p-1.5"
                />
              </div>
              <button
                type="submit"
                className="w-full py-1.5 bg-slate-900 hover:bg-slate-800 text-white rounded-lg text-xs font-semibold cursor-pointer"
              >
                Add Unit
              </button>
            </form>
          </div>
        </div>
      )}

      {/* Product Detail Drawer */}
      {viewingProduct && (
        <div className="fixed inset-0 z-50 flex items-center justify-end bg-black/40 p-0 sm:p-4">
          <div className="bg-white h-full sm:h-auto sm:max-h-[90vh] sm:rounded-2xl shadow-2xl max-w-lg w-full p-6 overflow-y-auto relative flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between pb-4 border-b border-slate-100">
                <div>
                  <h3 className="text-base font-bold text-slate-900">{viewingProduct.name}</h3>
                  <span className="text-xs font-mono text-green-700 bg-green-50 px-2 py-0.5 rounded-md font-semibold">
                    {viewingProduct.product_code}
                  </span>
                </div>
                <button
                  onClick={() => setViewingProduct(null)}
                  className="text-slate-400 hover:text-slate-600 cursor-pointer"
                >
                  <X size={20} />
                </button>
              </div>

              <div className="py-4 space-y-4 text-xs">
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <p className="font-semibold text-slate-500 uppercase tracking-wider mb-1">Color / Type</p>
                    <p className="text-sm font-medium text-slate-800">
                      {EGG_TYPE_LABELS[viewingProduct.egg_type] || viewingProduct.egg_type}
                    </p>
                  </div>
                  <div>
                    <p className="font-semibold text-slate-500 uppercase tracking-wider mb-1">Size Grade</p>
                    <p className="text-sm font-medium text-slate-800">
                      {EGG_SIZE_LABELS[viewingProduct.size] || viewingProduct.size}
                    </p>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <p className="font-semibold text-slate-500 uppercase tracking-wider mb-1">Brand</p>
                    <p className="text-sm font-medium text-slate-800">{viewingProduct.brand || 'Unbranded'}</p>
                  </div>
                  <div>
                    <p className="font-semibold text-slate-500 uppercase tracking-wider mb-1">Pack Capacity</p>
                    <p className="text-sm font-semibold text-blue-700">
                      {viewingProduct.resolved_eggs_per_pack || viewingProduct.eggs_per_pack || 1} eggs / pack
                      {viewingProduct.default_packaging_unit_name ? ` (${viewingProduct.default_packaging_unit_name})` : ''}
                    </p>
                  </div>
                </div>

                <div>
                  <p className="font-semibold text-slate-500 uppercase tracking-wider mb-1">Description</p>
                  <p className="text-sm text-slate-600">{viewingProduct.description || 'No description entered.'}</p>
                </div>

                {/* Pricing List */}
                <div>
                  <p className="font-semibold text-slate-500 uppercase tracking-wider mb-2">Unit Price Matrix</p>
                  {viewingProduct.prices && viewingProduct.prices.length > 0 ? (
                    <div className="space-y-1.5">
                      {viewingProduct.prices.map((pr) => (
                        <div key={pr.id} className="flex items-center justify-between p-2 bg-slate-50 rounded-lg border border-slate-200">
                          <div>
                            <span className="font-semibold text-slate-800">{pr.packaging_unit_name}</span>
                            <span className="text-[11px] text-slate-400 ml-1.5">({pr.eggs_per_unit} eggs)</span>
                          </div>
                          <span className="font-bold text-emerald-700">AED {parseFloat(pr.selling_price).toFixed(2)}</span>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="text-slate-400 italic">No price configured.</p>
                  )}
                </div>
              </div>
            </div>

            <div className="pt-4 border-t border-slate-100 flex items-center justify-end gap-2">
              <button
                onClick={() => setViewingProduct(null)}
                className="px-3.5 py-1.5 bg-slate-100 text-slate-700 hover:bg-slate-200 rounded-lg text-xs font-semibold cursor-pointer"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
