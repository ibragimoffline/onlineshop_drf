from tokenize import TokenError
from rest_framework import serializers
from django.contrib.auth import get_user_model, authenticate
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.exceptions import ValidationError
from .models import CustomUser, VIA_EMAIL, VIA_PHONE, CODE_VERIFY, CodeVerify, CHANGE_INFO, SELLER, DONE
from shared.utility import check_email_or_phone
from shared.utils import send_to_mail
from django.utils import timezone
from django.contrib.auth.password_validation import validate_password


class SignUpSerializer(serializers.ModelSerializer):
    email_or_phone = serializers.CharField(write_only=True, required=True)

    class Meta:
        model = CustomUser
        fields = ['id', 'auth_type', 'auth_status', 'email_or_phone']
        read_only_fields = ['auth_type', 'auth_status']

    def validate(self, attrs):
        user_input = attrs.get('email_or_phone', '')
        
        field_type, cleaned_value = check_email_or_phone(user_input)

        if field_type == 'email':
            if CustomUser.objects.filter(email=cleaned_value).exists():
                raise ValidationError({"email_or_phone": "Bu email bilan ro'yxatdan o'tilgan"})
        
            attrs['email'] = cleaned_value
            attrs['auth_type'] = VIA_EMAIL

        elif field_type == 'phone':
            if CustomUser.objects.filter(phone_number=cleaned_value).exists():
                raise ValidationError({"email_or_phone": "Bu telefon raqami bilan ro'yxatdan o'tilgan"})

            attrs['phone_number'] = cleaned_value
            attrs['auth_type'] = VIA_PHONE

        attrs.pop('email_or_phone', None)
        return attrs

    def create(self, validated_data):
        user = CustomUser.objects.create(**validated_data)

        if user.auth_type == VIA_EMAIL:
            code = user.create_code(VIA_EMAIL)
            send_to_mail(user.email, code)
            print(f"Email kod: {code}")
            
        elif user.auth_type == VIA_PHONE:
            code = user.create_code(VIA_PHONE)
            # send_phone(user.phone_number, code)
            print(f"Telefon kod: {code}")

        return user
    
    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['token'] = instance.token()
        return data
    

class VerifyCodeSerializer(serializers.Serializer):
    email_or_phone = serializers.CharField(required=True, write_only=True)
    code = serializers.CharField(max_length=4, required=True, write_only=True)

    def validate(self, attrs):
        user_input = attrs.get('email_or_phone', '')
        code = attrs.get('code', '').strip()

        field_type, cleaned_value = check_email_or_phone(user_input)
        

        if field_type == 'email':
            user = CustomUser.objects.filter(email=cleaned_value).first()
        else:
            user = CustomUser.objects.filter(phone_number=cleaned_value).first()
            
        if not user:
            raise ValidationError({"message": "Foydalanuvchi topilmadi"})

        verify_code = CodeVerify.objects.filter(
            user=user, 
            code=code, 
            is_used=False
        ).order_by('-created_at').first()
        
        if not verify_code:
            raise ValidationError({"code": "Tasdiqlash kodi xato!"})
            

        if verify_code.expiration_time and verify_code.expiration_time < timezone.now():
            raise ValidationError({"code": "Kodning amal qilish vaqti tugagan!"})
            
        attrs['user'] = user
        attrs['verify_code'] = verify_code
        return attrs
    

class ResendCodeSerializer(serializers.Serializer):
    email_or_phone = serializers.CharField(required=True, write_only=True)

    def validate(self, attrs):
        user_input = attrs.get('email_or_phone', '')
        field_type, cleaned_value = check_email_or_phone(user_input)
        
        if field_type == 'email':
            user = CustomUser.objects.filter(email=cleaned_value).first()
        else:
            user = CustomUser.objects.filter(phone_number=cleaned_value).first()
            
        if not user:
            raise ValidationError({"message": "Foydalanuvchi topilmadi"})
            
        active_code = CodeVerify.objects.filter(user=user, is_used = False, expiration_time__gte = timezone.now()).order_by('-created_at').first()

        if active_code:
            raise ValidationError({"message":f"Sizda hali aktiv kod mavjud {active_code.expiration_time}" })
     
                
        attrs['user'] = user
        return attrs
    

class ChangeProfileInfoSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=True, validators=[validate_password])
    confirm_password = serializers.CharField(write_only=True, required=True)
    first_name = serializers.CharField(required=True, max_length=100)
    last_name = serializers.CharField(required=True, max_length=100)
    user_role = serializers.CharField(required = True, max_length=100)
    

    class Meta:
        model = CustomUser
        fields = ['first_name', 'last_name', 'password', 'confirm_password', "user_role"]

    def validate(self, attrs):
        if attrs['password'] and attrs['confirm_password'] and  attrs['password'] != attrs['confirm_password']:
            raise ValidationError({"password": "Parollar bir-biriga mos kelmadi"})
        return attrs

    def update(self, instance, validated_data):
        validated_data.pop('confirm_password', None)
        password = validated_data.pop('password', None)

        instance.first_name = validated_data.get('first_name', instance.first_name)
        instance.last_name = validated_data.get('last_name', instance.last_name)
        instance.user_role = validated_data.get('user_role', instance.user_role)

        if password:
            instance.set_password(password)

        instance.auth_status = CHANGE_INFO
        instance.save()
        return instance
    

class UploadProfilePhotoSerializer(serializers.ModelSerializer):
    photo = serializers.ImageField(required=True)

    class Meta:
        model = CustomUser
        fields = ['photo']

    def update(self, instance, validated_data):
        instance.photo = validated_data.get('photo', instance.photo)
        
        instance.auth_status = DONE
        instance.save()
        return instance


class ProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomUser
        fields = [
            "id",
            "username",
            "first_name",
            "last_name",
            "email",
            "phone_number",
            "photo",
            "user_role",
            "auth_type",
            "auth_status",
        ]
        read_only_fields = [
            "id",
            "email",
            "phone_number",
            "user_role",
            "auth_type",
            "auth_status",
        ]


class ProfileUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomUser
        fields = [
            "username",
            "first_name",
            "last_name",
            "photo",
        ]

    def validate_username(self, value):
        user = self.context["request"].user

        if CustomUser.objects.filter(username=value).exclude(id=user.id).exists():
            raise ValidationError({
                "username": "Bu username boshqa foydalanuvchi tomonidan band qilingan"
            })
        return value

    def update(self, instance, validated_data):
        instance.username = validated_data.get("username", instance.username)
        instance.first_name = validated_data.get("first_name", instance.first_name)
        instance.last_name = validated_data.get("last_name", instance.last_name)
        instance.photo = validated_data.get("photo", instance.photo)

        if instance.auth_status == CHANGE_INFO:
            instance.auth_status = DONE
        instance.save()
        return instance
    

class LoginSerializer(serializers.Serializer):
    email_or_phone = serializers.CharField(write_only=True, required=True)
    password = serializers.CharField(write_only=True, required=True)

    def validate(self, attrs):
        email_or_phone = attrs.get("email_or_phone")
        password = attrs.get("password")

        field_type, cleaned_value = check_email_or_phone(email_or_phone)

        if field_type == "email":
            user = CustomUser.objects.filter(email=cleaned_value).first()
        else:
            user = CustomUser.objects.filter(phone_number=cleaned_value).first()
        if not user:
            raise ValidationError({
                "email_or_phone": "Bunday foydalanuvchi topilmadi"
            })
        if not user.check_password(password):
            raise ValidationError({
                "password": "Parol notog'ri"
            })
        if user.auth_status != DONE:
            raise ValidationError({
                "auth_status": "Account to'liq yakunlanmagan yoki tasdiqlanmagan"
            })

        attrs["user"] = user
        return attrs

    def to_representation(self, instance):
        user = instance["user"]

        return {
            "success": True,
            "message": "Login muvaffaqiyatli amalga oshirildi",
            "user": ProfileSerializer(user).data,
            "tokens": user.token(),
        }
    

class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField(required=True)

    def validate(self, attrs):
        self.refresh_token = attrs.get("refresh")
        return attrs
    def save(self, **kwargs):
        try:
            token = RefreshToken(self.refresh_token)
            token.blacklist()
        except TokenError:
            raise ValidationError({
                "refresh": "Refresh token noto'g'ri yoki bekor qilingan"
            })


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True, required=True)
    new_password = serializers.CharField(
        write_only=True,
        required=True,
        validators=[validate_password]
    )
    confirm_password = serializers.CharField(write_only=True, required=True)

    def validate(self, attrs):
        user = self.context["request"].user

        old_password = attrs.get("old_password")
        new_password = attrs.get("new_password")
        confirm_password = attrs.get("confirm_password")

        if not user.check_password(old_password):
            raise ValidationError({
                "old_password": "Eski parol noto'g'ri."
            })
        if new_password != confirm_password:
            raise ValidationError({
                "confirm_password": "Yangi parollar mos emas"
            })
        if old_password == new_password:
            raise ValidationError({
                "new_password": "Yangi parol eski paroldan farq qilishi kerak"
            })
        return attrs

    def save(self, **kwargs):
        user = self.context["request"].user
        user.set_password(self.validated_data["new_password"])
        user.save()
        return user
    



class ForgotPasswordSerializer(serializers.Serializer):
    email_or_phone = serializers.CharField(write_only=True, required=True)

    def validate(self, attrs):
        email_or_phone = attrs.get("email_or_phone")
        field_type, cleaned_value = check_email_or_phone(email_or_phone)

        if field_type == "email":
            user = CustomUser.objects.filter(email=cleaned_value).first()
            verify_type = VIA_EMAIL
        else:
            user = CustomUser.objects.filter(phone_number=cleaned_value).first()
            verify_type = VIA_PHONE
        if not user:
            raise ValidationError({
                "email_or_phone": "Bunday foydalanuvchi topilmadi"
            })
        attrs["user"] = user
        attrs["verify_type"] = verify_type
        return attrs

    def save(self, **kwargs):
        user = self.validated_data["user"]
        verify_type = self.validated_data["verify_type"]

        code = user.create_code(verify_type)

        if verify_type == VIA_EMAIL:
            send_to_mail(user.email, code)
        else:
            print(f"Telefon uchun parolni tiklash kodi: {code}")
        return {
            "success": True,
            "message": "Parolni qayta tiklash kodi yuborildi"
        }
    


class ResetPasswordSerializer(serializers.Serializer):
    email_or_phone = serializers.CharField(write_only=True, required=True)
    code = serializers.CharField(write_only=True, required=True, max_length=4)
    new_password = serializers.CharField(
        write_only=True,
        required=True,
        validators=[validate_password]
    )
    confirm_password = serializers.CharField(write_only=True, required=True)

    def validate(self, attrs):
        email_or_phone = attrs.get("email_or_phone")
        code = attrs.get("code")
        new_password = attrs.get("new_password")
        confirm_password = attrs.get("confirm_password")

        if new_password != confirm_password:
            raise ValidationError({
                "confirm_password": "Parollar mos emas"
            })

        field_type, cleaned_value = check_email_or_phone(email_or_phone)
        if field_type == "email":
            user = CustomUser.objects.filter(email=cleaned_value).first()
            verify_type = VIA_EMAIL
        else:
            user = CustomUser.objects.filter(phone_number=cleaned_value).first()
            verify_type = VIA_PHONE
        if not user:
            raise ValidationError({
                "email_or_phone": "Bunday foydalanuvchi topilmadi"
            })

        code_obj = CodeVerify.objects.filter(
            user=user,
            code=code,
            verify_type=verify_type,
            is_used=False
        ).order_by("-created_at").first()

        if not code_obj:
            raise ValidationError({
                "code": "Kod xato yoki allaqachon ishlatilgan"
            })

        if code_obj.expiration_time and code_obj.expiration_time < timezone.now():
            raise ValidationError({
                "code": "Kodning amal qilish muddati tugagan"
            })

        attrs["user"] = user
        attrs["code_obj"] = code_obj
        return attrs

    def save(self, **kwargs):
        user = self.validated_data["user"]
        code_obj = self.validated_data["code_obj"]

        user.set_password(self.validated_data["new_password"])
        user.save()

        code_obj.is_used = True
        code_obj.save()

        return user
    
