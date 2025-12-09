from django.urls import path
from . import views

urlpatterns = [
    # Page views
    path('pageview/', views.RecordPageViewView.as_view(), name='record-pageview'),
    path('pageview/stats/', views.PageViewStatsView.as_view(), name='pageview-stats'),
    
    # Product views
    path('productview/', views.RecordProductViewView.as_view(), name='record-productview'),
    path('productview/stats/', views.ProductViewStatsView.as_view(), name='productview-stats'),
    path('productview/top/', views.TopProductsView.as_view(), name='top-products'),
    
    # User activity
    path('activity/', views.RecordUserActivityView.as_view(), name='record-activity'),
    path('activity/stats/', views.UserActivityStatsView.as_view(), name='activity-stats'),
    
    # Sales analytics
    path('sales/daily/', views.DailySalesView.as_view(), name='daily-sales'),
    path('sales/weekly/', views.WeeklySalesView.as_view(), name='weekly-sales'),
    path('sales/monthly/', views.MonthlySalesView.as_view(), name='monthly-sales'),
    path('sales/yearly/', views.YearlySalesView.as_view(), name='yearly-sales'),
    path('sales/compare/', views.SalesComparisonView.as_view(), name='sales-comparison'),
    
    # Search analytics
    path('search/record/', views.RecordSearchView.as_view(), name='record-search'),
    path('search/popular/', views.PopularSearchesView.as_view(), name='popular-searches'),
    path('search/conversion/', views.SearchConversionView.as_view(), name='search-conversion'),
    
    # User analytics
    path('users/stats/', views.UserStatsView.as_view(), name='user-stats'),
    path('users/retention/', views.UserRetentionView.as_view(), name='user-retention'),
    path('users/geographic/', views.UserGeographicView.as_view(), name='user-geographic'),
    
    # Product analytics
    path('products/performance/', views.ProductPerformanceView.as_view(), name='product-performance'),
    path('products/inventory/', views.InventoryAnalyticsView.as_view(), name='inventory-analytics'),
    
    # Web3 analytics
    path('web3/stats/', views.Web3StatsView.as_view(), name='web3-stats'),
    path('web3/transactions/', views.Web3TransactionsView.as_view(), name='web3-transactions'),
    path('web3/nfts/', views.NFTAnalyticsView.as_view(), name='nft-analytics'),
    
    # Export data
    path('export/sales/', views.ExportSalesDataView.as_view(), name='export-sales'),
    path('export/users/', views.ExportUserDataView.as_view(), name='export-users'),
    path('export/products/', views.ExportProductDataView.as_view(), name='export-products'),
]