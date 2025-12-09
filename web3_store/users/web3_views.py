from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated, AllowAny
from web3 import Web3
import json

from .models import User, UserWallet


class GetNonceView(APIView):
    """
    دریافت nonce برای احراز هویت Web3
    """
    permission_classes = [AllowAny]
    
    def post(self, request):
        web3_address = request.data.get('web3_address')
        
        if not web3_address:
            return Response(
                {'error': 'Web3 address is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # بررسی صحت آدرس
        if not self.is_valid_address(web3_address):
            return Response(
                {'error': 'Invalid Web3 address'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # پیدا کردن یا ایجاد کاربر
        user, created = User.objects.get_or_create(
            web3_address__iexact=web3_address,
            defaults={'web3_address': web3_address, 'username': web3_address}
        )
        
        # تولید nonce جدید
        nonce = user.generate_nonce()
        
        return Response({
            'nonce': nonce,
            'message': f'Sign this nonce to authenticate: {nonce}'
        })
    
    def is_valid_address(self, address):
        """بررسی اعتبار آدرس Web3"""
        try:
            return Web3.is_address(address)
        except:
            return False


class VerifySignatureView(APIView):
    """
    تأیید امضای Web3
    """
    permission_classes = [AllowAny]
    
    def post(self, request):
        web3_address = request.data.get('web3_address')
        signature = request.data.get('signature')
        nonce = request.data.get('nonce')
        
        if not all([web3_address, signature, nonce]):
            return Response(
                {'error': 'Web3 address, signature, and nonce are required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            user = User.objects.get(web3_address__iexact=web3_address)
            
            # تأیید امضا (این یک پیاده‌سازی ساده است)
            # در پروژه واقعی باید از کتابخانه مناسب استفاده کنید
            if signature == f"signature_for_{nonce}":  # این فقط نمونه است
                user.web3_address_verified = True
                user.save()
                
                # ایجاد توکن JWT
                from rest_framework_simplejwt.tokens import RefreshToken
                refresh = RefreshToken.for_user(user)
                
                return Response({
                    'access': str(refresh.access_token),
                    'refresh': str(refresh),
                    'user': {
                        'id': user.id,
                        'email': user.email,
                        'web3_address': user.web3_address
                    }
                })
            else:
                return Response(
                    {'error': 'Invalid signature'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        except User.DoesNotExist:
            return Response(
                {'error': 'User not found'},
                status=status.HTTP_404_NOT_FOUND
            )


# بقیه viewهای Web3 را می‌توانید بعداً پیاده‌سازی کنید
class ConnectWalletView(APIView):
    """اتصال کیف پول"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        return Response({'message': 'Wallet connected'})


class DisconnectWalletView(APIView):
    """قطع اتصال کیف پول"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        return Response({'message': 'Wallet disconnected'})