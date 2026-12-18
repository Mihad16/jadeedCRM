"""
API app URL patterns — Day 1 & Day 2.
"""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register(r"users", views.UserManagementViewSet, basename="user")
router.register(r"customers", views.CustomerViewSet, basename="customer")
router.register(r"suppliers", views.SupplierViewSet, basename="supplier")
router.register(r"products", views.ProductViewSet, basename="product")
router.register(r"packaging-units", views.PackagingUnitViewSet, basename="packaging-unit")
router.register(r"product-prices", views.ProductPriceViewSet, basename="product-price")
router.register(r"warehouses", views.WarehouseViewSet, basename="warehouse")
router.register(r"batches", views.StockBatchViewSet, basename="batch")
router.register(r"movements", views.StockMovementViewSet, basename="movement")
router.register(r"return-requests", views.StockReturnRequestViewSet, basename="return-request")
router.register(r"van-returns", views.VanReturnViewSet, basename="van-return")
router.register(r"customer-returns", views.CustomerReturnViewSet, basename="customer-return")
router.register(r"damage-records", views.DamageRecordViewSet, basename="damage-record")
router.register(r"orders", views.SalesOrderViewSet, basename="sales-order")
router.register(r"deliveries", views.DeliveryViewSet, basename="delivery")
router.register(r"invoices", views.InvoiceViewSet, basename="invoice")
router.register(r"payments", views.PaymentViewSet, basename="payment")
router.register(r"cash-handovers", views.CashHandoverViewSet, basename="cash-handover")
router.register(r"expenses", views.ExpenseViewSet, basename="expense")
router.register(r"daily-closings", views.DailyClosingViewSet, basename="daily-closing")
router.register(r"purchases", views.PurchaseOrderViewSet, basename="purchase-order")
router.register(r"bills", views.BillViewSet, basename="bill")
# Dynamic Country of Origin, Origin Suppliers, Egg Grades & Origin Stock Receipts
router.register(r"origin/countries", views.CountryOfOriginViewSet, basename="origin-country")
router.register(r"origin/suppliers", views.OriginSupplierViewSet, basename="origin-supplier")
router.register(r"origin/brand-products", views.OriginBrandProductViewSet, basename="origin-brand-product")
router.register(r"origin/egg-grades", views.OriginEggGradeViewSet, basename="origin-egg-grade")
router.register(r"origin/packaging-units", views.OriginPackagingUnitViewSet, basename="origin-packaging-unit")
router.register(r"origin/receipts", views.OriginStockReceiptViewSet, basename="origin-stock-receipt")
router.register(r"origin/adjustments", views.OriginStockAdjustmentViewSet, basename="origin-stock-adjustment")
router.register(r"inventory/productions", views.ProductionBatchViewSet, basename="inventory-production")

urlpatterns = [
    # Day 1: Health check
    path("health/", views.health_check, name="health-check"),
    # Day 2: Authentication
    path("auth/login/", views.CustomLoginView.as_view(), name="auth-login"),
    path("auth/refresh/", views.CustomTokenRefreshView.as_view(), name="auth-refresh"),
    path("auth/logout/", views.LogoutView.as_view(), name="auth-logout"),
    path("auth/me/", views.CurrentUserView.as_view(), name="auth-me"),
    # Day 4: Inventory actions & balances
    path("inventory/receive/", views.StockReceiveView.as_view(), name="inventory-receive"),
    path("inventory/issue/", views.StockTransferView.as_view(), name="inventory-issue"),
    path("inventory/adjust/", views.StockAdjustmentView.as_view(), name="inventory-adjust"),
    path("inventory/balances/warehouse/", views.WarehouseStockBalanceView.as_view(), name="inventory-balance-warehouse"),
    path("inventory/balances/salesman/", views.SalesmanStockBalanceView.as_view(), name="inventory-balance-salesman"),
    path("inventory/summary/", views.InventorySummaryView.as_view(), name="inventory-summary"),
    path("inventory/low-stock/", views.LowStockAlertView.as_view(), name="inventory-low-stock"),
    path("inventory/reports/", views.ConnectedInventoryReportsView.as_view(), name="inventory-reports"),
    # Dynamic Country of Origin stock balances
    path("origin/balances/", views.OriginStockBalanceView.as_view(), name="origin-stock-balances"),
    # Day 5: Sales actions & config
    path("sales/direct/", views.DirectSaleView.as_view(), name="sales-direct"),
    path("sales/config/", views.SalesConfigView.as_view(), name="sales-config"),
    path("sales/summary/", views.SalesDashboardSummaryView.as_view(), name="sales-summary"),
    # Day 6: Customer balances, statements, owner dashboard, reports
    path("customers/<uuid:customer_id>/balance/", views.CustomerAccountBalanceView.as_view(), name="customer-balance"),
    path("customers/<uuid:customer_id>/statement/", views.CustomerStatementView.as_view(), name="customer-statement"),
    path("dashboard/owner/", views.OwnerDashboardFinancialView.as_view(), name="dashboard-owner"),
    path("finance/overview/", views.FinanceOverviewView.as_view(), name="finance-overview"),
    path("financial-management/customers/", views.FinancialManagementCustomerSearchView.as_view(), name="fm-customers"),
    path("financial-management/customers/<uuid:customer_id>/overview/", views.FinancialManagementCustomerOverviewView.as_view(), name="fm-customer-overview"),
    path("financial-management/invoices/", views.FinancialManagementInvoicesView.as_view(), name="fm-invoices"),
    path("financial-management/invoices/<uuid:invoice_id>/correct/", views.FinancialManagementInvoiceCorrectView.as_view(), name="fm-invoice-correct"),
    path("reports/<str:report_type>/", views.ReportsExportView.as_view(), name="reports-export"),
    # Router endpoints
    path("", include(router.urls)),
]
