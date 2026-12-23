from django.contrib.auth.models import User
from rest_framework import serializers

from .models import Category, Contact, Product, ProductInfo, ProductParameter, Shop, OrderItem, Order


class UserSerializer(serializers.ModelSerializer):
    """Сериализатор для регистрации пользователя."""
    # Пароль только на запись — в ответ не попадает
    password = serializers.CharField(write_only=True)

    class Meta:
        model = User
        # company/position из Postman не объявляем — DRF их просто отбросит
        fields = ('id', 'first_name', 'last_name', 'email', 'password')

    def validate_email(self, value):
        # Проверяем, что email ещё не занят
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError('Пользователь с таким email уже существует')
        return value

    def create(self, validated_data):
        # Используем create_user, чтобы пароль захешировался
        user = User.objects.create_user(
            username=validated_data['email'],
            email=validated_data['email'],
            first_name=validated_data.get('first_name', ''),
            last_name=validated_data.get('last_name', ''),
            password=validated_data['password'],
        )
        # Пользователь неактивен, пока не подтвердит email
        user.is_active = False
        user.save()
        return user


class LoginSerializer(serializers.Serializer):
    """Сериализатор для входа."""
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)


class ContactSerializer(serializers.ModelSerializer):
    """Сериализатор для контактов (адресов доставки)."""

    class Meta:
        model = Contact
        fields = (
            'id', 'first_name', 'last_name', 'middle_name', 'email', 'phone',
            'city', 'street', 'house', 'building', 'structure', 'apartment',
        )
        read_only_fields = ('id',)

    def create(self, validated_data):
        # Автоматически привязываем контакт к текущему авторизованному пользователю
        validated_data['user'] = self.context['request'].user
        return super().create(validated_data)


class ShopSerializer(serializers.ModelSerializer):
    """Сериализатор магазина (поставщика)."""

    class Meta:
        model = Shop
        fields = ('id', 'name', 'url', 'state')


class CategorySerializer(serializers.ModelSerializer):
    """Сериализатор категории."""

    class Meta:
        model = Category
        fields = ('id', 'name', 'external_id')


class ProductParameterSerializer(serializers.ModelSerializer):
    """Значение характеристики товара."""
    name = serializers.CharField(source='parameter.name', read_only=True)

    class Meta:
        model = ProductParameter
        fields = ('id', 'name', 'value')


class ProductInfoSerializer(serializers.ModelSerializer):
    """Предложение товара от конкретного магазина."""
    shop_name = serializers.CharField(source='shop.name', read_only=True)
    # Характеристики для этой позиции
    parameters = ProductParameterSerializer(many=True, read_only=True)

    class Meta:
        model = ProductInfo
        fields = (
            'id', 'shop', 'shop_name', 'price', 'price_rrc',
            'quantity', 'external_id', 'parameters',
        )


class ProductSerializer(serializers.ModelSerializer):
    """Карточка товара со всеми предложениями магазинов."""
    category_name = serializers.CharField(source='category.name', read_only=True)
    # Вложенные предложения от магазинов (цена/количество/характеристики)
    product_infos = ProductInfoSerializer(many=True, read_only=True)

    class Meta:
        model = Product
        fields = (
            'id', 'name', 'category', 'category_name', 'model',
            'external_id', 'image', 'product_infos',
        )


class OrderItemSerializer(serializers.ModelSerializer):
    """Сериализатор для позиции в корзине."""
    # Показываем название товара и цену для удобства чтения
    product_name = serializers.CharField(source='product_info.product.name', read_only=True)
    shop_name = serializers.CharField(source='product_info.shop.name', read_only=True)
    price = serializers.DecimalField(
        source='product_info.price', max_digits=10, decimal_places=2, read_only=True
    )
    total_price = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = (
            'id', 'product_info', 'product_name', 'shop_name',
            'quantity', 'price', 'total_price',
        )

    def get_total_price(self, obj):
        return obj.product_info.price * obj.quantity


class CartSerializer(serializers.ModelSerializer):
    """Сериализатор для корзины (Order со статусом basket)."""
    items = OrderItemSerializer(many=True, read_only=True)
    total_sum = serializers.ReadOnlyField()

    class Meta:
        model = Order
        fields = ('id', 'items', 'total_sum', 'created_at')


class OrderSerializer(serializers.ModelSerializer):
    """Сериализатор заказа (без корзины)."""
    # Вложенные позиции заказа
    items = OrderItemSerializer(many=True, read_only=True)
    # Сумма заказа (свойство модели)
    total_sum = serializers.ReadOnlyField()
    # Контакт (адрес доставки) — читаем вложенно
    contact = ContactSerializer(read_only=True)
    # Человекочитаемый статус
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Order
        fields = (
            'id', 'status', 'status_display', 'contact', 'items',
            'total_sum', 'created_at', 'updated_at',
        )


class PartnerOrderItemSerializer(serializers.ModelSerializer):
    """Позиция заказа глазами поставщика (только его товары)."""
    product_name = serializers.CharField(source='product_info.product.name', read_only=True)
    price = serializers.DecimalField(
        source='product_info.price', max_digits=10, decimal_places=2, read_only=True
    )
    total_price = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = ('id', 'product_info', 'product_name', 'quantity', 'price', 'total_price')

    def get_total_price(self, obj):
        return obj.product_info.price * obj.quantity


class PartnerOrderSerializer(serializers.ModelSerializer):
    """Заказ глазами поставщика: только его позиции и сумма по ним."""
    items = serializers.SerializerMethodField()
    total_sum = serializers.SerializerMethodField()
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    contact = ContactSerializer(read_only=True)

    class Meta:
        model = Order
        fields = ('id', 'status', 'status_display', 'contact', 'items', 'total_sum', 'created_at', 'updated_at')

    def get_items(self, obj):
        # Только позиции, относящиеся к магазину текущего поставщика
        shop = self.context.get('shop')
        items = obj.items.filter(product_info__shop=shop)
        return PartnerOrderItemSerializer(items, many=True).data

    def get_total_sum(self, obj):
        # Сумма только по позициям этого поставщика
        shop = self.context.get('shop')
        return sum(
            item.product_info.price * item.quantity
            for item in obj.items.filter(product_info__shop=shop)
        )