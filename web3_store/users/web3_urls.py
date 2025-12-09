from django.urls import path
from . import web3_views

urlpatterns = [
    # Web3 Authentication
    path('auth/nonce/', web3_views.GetNonceView.as_view(), name='web3-nonce'),
    path('auth/verify/', web3_views.VerifySignatureView.as_view(), name='web3-verify'),
    path('auth/connect/', web3_views.ConnectWalletView.as_view(), name='web3-connect'),
    path('auth/disconnect/', web3_views.DisconnectWalletView.as_view(), name='web3-disconnect'),
    
    # Wallet Management
    path('wallet/balance/', web3_views.GetWalletBalanceView.as_view(), name='wallet-balance'),
    path('wallet/tokens/', web3_views.GetWalletTokensView.as_view(), name='wallet-tokens'),
    path('wallet/nfts/', web3_views.GetWalletNFTsView.as_view(), name='wallet-nfts'),
    
    # Blockchain Operations
    path('transaction/status/', web3_views.CheckTransactionStatusView.as_view(), name='transaction-status'),
    path('gas/estimate/', web3_views.EstimateGasView.as_view(), name='estimate-gas'),
    
    # NFT Management
    path('nft/mint/', web3_views.MintNFTView.as_view(), name='mint-nft'),
    path('nft/transfer/', web3_views.TransferNFTView.as_view(), name='transfer-nft'),
    path('nft/burn/', web3_views.BurnNFTView.as_view(), name='burn-nft'),
    
    # Smart Contract
    path('contract/abi/', web3_views.GetContractABIView.as_view(), name='contract-abi'),
    path('contract/call/', web3_views.CallContractView.as_view(), name='call-contract'),
    path('contract/execute/', web3_views.ExecuteContractView.as_view(), name='execute-contract'),
]