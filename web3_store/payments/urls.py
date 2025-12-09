from django.urls import path
from . import views

urlpatterns = [
    # Payment methods
    path('methods/', views.PaymentMethodsListView.as_view(), name='payment-methods-list'),
    path('methods/<str:method>/', views.PaymentMethodDetailView.as_view(), name='payment-method-detail'),
    
    # Create payment
    path('create/', views.CreatePaymentView.as_view(), name='create-payment'),
    path('create/crypto/', views.CreateCryptoPaymentView.as_view(), name='create-crypto-payment'),
    path('create/wallet/', views.CreateWalletPaymentView.as_view(), name='create-wallet-payment'),
    
    # Process payment
    path('process/<uuid:payment_id>/', views.ProcessPaymentView.as_view(), name='process-payment'),
    path('process/crypto/<uuid:payment_id>/', views.ProcessCryptoPaymentView.as_view(), name='process-crypto-payment'),
    
    # Verify payment
    path('verify/<uuid:payment_id>/', views.VerifyPaymentView.as_view(), name='verify-payment'),
    path('verify/crypto/<uuid:payment_id>/', views.VerifyCryptoPaymentView.as_view(), name='verify-crypto-payment'),
    
    # Webhooks
    path('webhook/stripe/', views.StripeWebhookView.as_view(), name='stripe-webhook'),
    path('webhook/coinbase/', views.CoinbaseWebhookView.as_view(), name='coinbase-webhook'),
    path('webhook/web3/', views.Web3WebhookView.as_view(), name='web3-webhook'),
    
    # Crypto payment monitoring
    path('crypto/address/', views.GenerateCryptoAddressView.as_view(), name='generate-crypto-address'),
    path('crypto/check-payment/', views.CheckCryptoPaymentView.as_view(), name='check-crypto-payment'),
    path('crypto/convert/', views.CryptoConversionView.as_view(), name='crypto-conversion'),
    
    # Refunds
    path('refund/<uuid:payment_id>/', views.CreateRefundView.as_view(), name='create-refund'),
    path('refund/status/<uuid:refund_id>/', views.RefundStatusView.as_view(), name='refund-status'),
    
    # Transaction history
    path('history/', views.PaymentHistoryView.as_view(), name='payment-history'),
    path('transaction/<str:tx_hash>/', views.TransactionDetailView.as_view(), name='transaction-detail'),
]