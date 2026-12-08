from django.contrib.auth.models import User
from rest_framework import serializers
from .models import Contact

class UserSerializer(serializers.ModelSerializer):
    """Сериализатор для регистрации пользователя."""

    class Meta:
        model = User
        fields = ('id', 'first_name', 'last_name', 'email', 'password')

    def create(self,validated_data):
        #Используем create_user, чтобы пароль захешировался
        user = User.objects.create_user(
            username=validated_data['email'],
            email=validated_data['email'],
            first_name=validated_data['first_name'],
            last_name=validated_data['last_name'],
            password=validated_data['password']
        )
        return user


class LoginSerializer(serializers.Serializer):
    """Сериализатор для входа"""
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)


class ContactSerializer(serializers.ModelSerializer):
    """Сериализатор для контактов (адресов доставки)."""

    class Meta:
        model = Contact
        fields = ('id', 'first_name', 'last_name', 'middle_name', 'email', 'phone', 'city',
                  'street', 'house', 'building', 'structure', 'apartment' )
        read_only_fields = ('id',)

    def create(self,validated_data):
        #Автоматически привязываем контакт к текущему авторизованному пользователю
        validated_data['user'] = self.context['request'].user
        return super().create(validated_data)