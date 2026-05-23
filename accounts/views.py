from django.shortcuts import render
from .models import VIA_EMAIL, VIA_PHONE, SELLER, ORDINARY_USER, CODE_VERIFY, CHANGE_INFO
from rest_framework.generics import CreateAPIView
from rest_framework import permissions
from .serializers import SignUpSerializer, VerifyCodeSerializer, ResendCodeSerializer, ProfileSerializer, ProfileUpdateSerializer, LoginSerializer, LogoutSerializer, ChangePasswordSerializer, ForgotPasswordSerializer, ResetPasswordSerializer
from .models import CustomUser
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from shared.utils import send_to_mail
from django.conf import settings
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.permissions import IsAuthenticated, AllowAny
# Create your views here.


class SignUpView(CreateAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = SignUpSerializer
    queryset = CustomUser.objects.all()


class VerifyCodeView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request, *args, **kwargs):
        serializer = VerifyCodeSerializer(data=request.data)
        
        if serializer.is_valid():
            user = serializer.validated_data['user']
            verify_code = serializer.validated_data['verify_code']

            verify_code.is_used = True
            verify_code.save()
            
            user.auth_status = CODE_VERIFY 
            user.save()
            return Response({
                "success": True,
                "message": "Account tasdiqlandi",
                "auth_status": user.auth_status,
                "tokens": user.token() 
            }, status=status.HTTP_200_OK)
            
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    

class ResendCodeView(APIView):
    permission_classes = [permissions.AllowAny]
    def post(self, request, *args, **kwargs):
        serializer = ResendCodeSerializer(data=request.data)
        
        if serializer.is_valid():
            user = serializer.validated_data['user']
            
            code = user.create_code(user.auth_type)

            if user.auth_type == VIA_EMAIL:
                send_to_mail(
                    message=f"Sizning yangi tasdiqlash kodingiz: {code}",
                    email=user.email,
                )
                
            elif user.auth_type == VIA_PHONE:
                print(f"Yangi kodingiz: {code}")
                
            return Response({
                "success": True,
                "message": "Yangi tasdiqlash kodi yuborildi"
            }, status=status.HTTP_200_OK)
            
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    


from .serializers import ChangeProfileInfoSerializer, UploadProfilePhotoSerializer



class ChangeProfileInfoView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def put(self, request, *args, **kwargs):
        user = request.user
        
        if user.auth_status != CODE_VERIFY:
            return Response(
                {"message": "Siz avval kodni tasdiqlashingiz kerak"},
                status=status.HTTP_400_BAD_REQUEST
            )
        serializer = ChangeProfileInfoSerializer(instance=user, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response({
                "success": True,
                "message": "Ism va parollar muvaffaqiyatli saqlandi. Endi rasm yuklangan holda ro'yxatdan o'tish yakunlanadi",
                "auth_status": user.auth_status
            }, status=status.HTTP_200_OK)
            
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class UploadProfilePhotoView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser] 

    def put(self, request, *args, **kwargs):
        user = request.user
        
        if user.auth_status != CHANGE_INFO:
            return Response(
                {"message": "Ism, sharif va parollarni kiritishingiz shart"},
                status=status.HTTP_400_BAD_REQUEST
            )
        serializer = UploadProfilePhotoSerializer(instance=user, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({
                "success": True,
                "message": "Ro'yxatdan o'tish muvaffaqiyatli amalga oshirildi",
                "auth_status": user.auth_status
            }, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    

class ProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = ProfileSerializer(request.user)
        return Response(
            {
                "success": True,
                "user": serializer.data
            },
            status=status.HTTP_200_OK
        )
    

class ProfileUpdateView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def patch(self, request):
        serializer = ProfileUpdateSerializer(
            instance=request.user,
            data=request.data,
            partial=True,
            context={"request": request}
        )

        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            {
                "success": True,
                "message": "Profil muvaffaqiyatli yangilandi",
                "user": ProfileSerializer(user).data
            },
            status=status.HTTP_200_OK
        )

    def put(self, request):
        serializer = ProfileUpdateSerializer(
            instance=request.user,
            data=request.data,
            context={"request": request}
        )

        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            {
                "success": True,
                "message": "Profil muvaffaqiyatli yangilandi",
                "user": ProfileSerializer(user).data
            },
            status=status.HTTP_200_OK
        )
    

class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(
            serializer.data,
            status=status.HTTP_200_OK
        )
    

class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(
            {
                "success": True,
                "message": "Tizimdan muvaffaqiyatli chiqildi"
            },
            status=status.HTTP_200_OK
        )
    

class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(
            data=request.data,
            context={"request": request}
        )

        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(
            {
                "success": True,
                "message": "Parol muvaffaqiyatli o'zgartirildi"
            },
            status=status.HTTP_200_OK
        )
    


class ForgotPasswordView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ForgotPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.save()

        return Response(data, status=status.HTTP_200_OK)
    


class ResetPasswordView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(
            {
                "success": True,
                "message": "Parol tiklandi"
            },
            status=status.HTTP_200_OK
        )
    


