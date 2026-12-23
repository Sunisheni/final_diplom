from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.core.mail import send_mail
from rest_framework import permissions, status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from django.core.management import call_command
from django.core.validators import URLValidator
from django.core.exceptions import ValidationError


from .models import ConfirmEmailToken, Contact, Category, Product, Shop, Order, OrderItem, ProductInfo
from .serializers import (
    CartSerializer,
    CategorySerializer,
    ContactSerializer,
    LoginSerializer,
    OrderItemSerializer,
    OrderSerializer,
    OrderItem,
    ProductSerializer,
    PartnerOrderSerializer,
    ShopSerializer,
    UserSerializer,
    )

import json


class RegisterUser(APIView):
    """Регистрация нового пользователя."""
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = UserSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            # Создаём токен подтверждения email
            token = ConfirmEmailToken.objects.create(user=user)
            # Отправляем письмо (консольный backend — видно в терминале)
            send_mail(
                'Подтверждение регистрации',
                f'Ваш токен подтверждения: {token.key}',
                'noreply@retail.local',
                [user.email],
                fail_silently=True,
            )
            return Response(
                {'detail': 'Пользователь создан. Проверьте email для подтверждения.'},
                status=status.HTTP_201_CREATED,
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class RegisterConfirm(APIView):
    """Подтверждение email по токену."""
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get('email')
        token_key = request.data.get('token')
        if not email or not token_key:
            return Response(
                {'detail': 'Не указаны email и token'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        # Ищем пользователя по email
        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return Response({'detail': 'Пользователь не найден'}, status=status.HTTP_404_NOT_FOUND)
        # Ищем токен для этого пользователя
        token = ConfirmEmailToken.objects.filter(user=user, key=token_key).first()
        if not token:
            return Response({'detail': 'Неверный токен'}, status=status.HTTP_400_BAD_REQUEST)
        # Активируем пользователя и удаляем токен
        user.is_active = True
        user.save()
        token.delete()
        return Response({'detail': 'Email подтверждён'}, status=status.HTTP_200_OK)


class LoginView(APIView):
    """Вход по email и паролю."""
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        if serializer.is_valid():
            email = serializer.validated_data['email']
            password = serializer.validated_data['password']
            # Ищем пользователя по email (так как username = email)
            # authenticate вернёт None и для неактивного пользователя
            user = authenticate(username=email, password=password)
            if user:
                token, _ = Token.objects.get_or_create(user=user)
                return Response({'token': token.key}, status=status.HTTP_200_OK)
            return Response(
                {'detail': 'Неверный email или пароль (либо email не подтверждён)'},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class DetailsView(APIView):
    """Профиль пользователя: GET — получить, PUT — обновить."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        return Response({
            'id': user.id,
            'first_name': user.first_name,
            'last_name': user.last_name,
            'email': user.email,
        })

    def put(self, request):
        user = request.user
        user.first_name = request.data.get('first_name', user.first_name)
        user.last_name = request.data.get('last_name', user.last_name)
        new_email = request.data.get('email')
        if new_email and new_email != user.email:
            if User.objects.filter(email=new_email).exists():
                return Response(
                    {'detail': 'Email уже занят'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            user.email = new_email
            user.username = new_email
        new_password = request.data.get('password')
        if new_password:
            user.set_password(new_password)
        user.save()
        return Response({'detail': 'Профиль обновлён'}, status=status.HTTP_200_OK)


class ContactView(viewsets.ModelViewSet):
    """CRUD контактов пользователя."""
    serializer_class = ContactSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        # Пользователь видит только свои контакты
        return Contact.objects.filter(user=self.request.user)


class PasswordResetView(APIView):
    """Запрос сброса пароля: шлём токен на email."""
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get('email')
        if not email:
            return Response({'detail': 'Не указан email'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return Response({'detail': 'Пользователь не найден'}, status=status.HTTP_404_NOT_FOUND)
        # Используем тот же ConfirmEmailToken как токен сброса
        token = ConfirmEmailToken.objects.create(user=user)
        send_mail(
            'Сброс пароля',
            f'Ваш токен для сброса пароля: {token.key}',
            'noreply@retail.local',
            [user.email],
            fail_silently=True,
        )
        return Response({'detail': 'Токен отправлен на email'}, status=status.HTTP_200_OK)


class PasswordResetConfirmView(APIView):
    """Подтверждение сброса: email + token + password."""
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get('email')
        token_key = request.data.get('token')
        password = request.data.get('password')
        if not all([email, token_key, password]):
            return Response(
                {'detail': 'Нужны email, token, password'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return Response({'detail': 'Пользователь не найден'}, status=status.HTTP_404_NOT_FOUND)
        token = ConfirmEmailToken.objects.filter(user=user, key=token_key).first()
        if not token:
            return Response({'detail': 'Неверный токен'}, status=status.HTTP_400_BAD_REQUEST)
        user.set_password(password)
        user.save()
        token.delete()
        return Response({'detail': 'Пароль изменён'}, status=status.HTTP_200_OK)


class ShopViewSet(viewsets.ReadOnlyModelViewSet):
    """Список магазинов (только чтение)."""
    queryset = Shop.objects.all()
    serializer_class = ShopSerializer
    permission_classes = [permissions.IsAuthenticated]


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    """Список категорий (только чтение)."""
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [permissions.IsAuthenticated]


class ProductViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Каталог товаров.
    GET /api/v1/products/ — список с фильтрами shop_id и category_id.
    GET /api/v1/products/<id>/ — карточка товара.
    """
    serializer_class = ProductSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        # Базовый queryset с предзагрузкой связей (чтобы не было N+1)
        qs = Product.objects.select_related('category').prefetch_related(
            'product_infos__shop', 'product_infos__parameters__parameter'
        )
        params = self.request.query_params
        shop_id = params.get('shop_id')
        category_id = params.get('category_id')
        # Фильтр по внутреннему id магазина (через ProductInfo)
        if shop_id:
            qs = qs.filter(product_infos__shop_id=shop_id)
        # Фильтр по внешнему id категории (из YAML, например 224)
        if category_id:
            qs = qs.filter(category__external_id=category_id)
        # Убираем дубли, которые могут появиться из-за join по product_infos
        return qs.distinct()


class BasketView(APIView):
    """
    Корзина — Order со статусом 'basket'.
    GET — показать, POST — добавить, PUT — обновить количество, DELETE — удалить пачкой.
    """
    permission_classes = [permissions.IsAuthenticated]

    def _get_or_create_cart(self, user):
        # Получаем корзину пользователя или создаём новую
        cart, _ = Order.objects.get_or_create(user=user, status='basket')
        return cart

    def _parse_items(self, raw_items):
        # items может прийти строкой с JSON (form-data) или уже списком (raw JSON)
        if isinstance(raw_items, str):
            try:
                return json.loads(raw_items)
            except json.JSONDecodeError:
                return None
        return raw_items

    def get(self, request):
        # GET /basket/ — показать корзину
        cart = self._get_or_create_cart(request.user)
        return Response(CartSerializer(cart).data)

    def post(self, request):
        # POST /basket/ — добавить товары
        cart = self._get_or_create_cart(request.user)
        items = self._parse_items(request.data.get('items'))
        if not isinstance(items, list) or not items:
            return Response({'detail': 'Неверный формат items'}, status=status.HTTP_400_BAD_REQUEST)
        for item in items:
            product_info_id = item.get('product_info')
            quantity = int(item.get('quantity', 1))
            if not product_info_id:
                return Response({'detail': 'Не указан product_info'}, status=status.HTTP_400_BAD_REQUEST)
            try:
                product_info = ProductInfo.objects.get(pk=product_info_id)
            except ProductInfo.DoesNotExist:
                return Response({'detail': f'Товар {product_info_id} не найден'}, status=status.HTTP_404_NOT_FOUND)
            order_item, created = OrderItem.objects.get_or_create(
                order=cart, product_info=product_info,
                defaults={'quantity': quantity},
            )
            if not created:
                order_item.quantity += quantity
                order_item.save()
        return Response(CartSerializer(cart).data, status=status.HTTP_201_CREATED)

    def put(self, request):
        # PUT /basket/ — обновить количество
        cart = self._get_or_create_cart(request.user)
        items = self._parse_items(request.data.get('items'))
        if not isinstance(items, list) or not items:
            return Response({'detail': 'Неверный формат items'}, status=status.HTTP_400_BAD_REQUEST)
        for item in items:
            item_id = item.get('id')
            quantity = int(item.get('quantity', 1))
            if not item_id:
                return Response({'detail': 'Не указан id позиции'}, status=status.HTTP_400_BAD_REQUEST)
            try:
                order_item = cart.items.get(pk=item_id)
            except OrderItem.DoesNotExist:
                return Response({'detail': f'Позиция {item_id} не найдена'}, status=status.HTTP_404_NOT_FOUND)
            order_item.quantity = quantity
            order_item.save()
        return Response(CartSerializer(cart).data, status=status.HTTP_200_OK)

    def delete(self, request):
        # DELETE /basket/ — удалить позиции пачкой
        cart = self._get_or_create_cart(request.user)
        raw_items = request.data.get('items')
        if not raw_items:
            return Response({'detail': 'Не указан items'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            ids = [int(x) for x in str(raw_items).split(',') if x.strip()]
        except ValueError:
            return Response({'detail': 'Неверный формат items'}, status=status.HTTP_400_BAD_REQUEST)
        deleted, _ = cart.items.filter(id__in=ids).delete()
        return Response({'detail': f'Удалено: {deleted}'}, status=status.HTTP_200_OK)


class OrderView(APIView):
    """
    Заказы пользователя.
    GET /order/ — список заказов (без корзины).
    POST /order/ — подтвердить заказ: id корзины + contact.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        # Все заказы пользователя, кроме корзины
        orders = Order.objects.filter(user=request.user).exclude(status='basket')
        serializer = OrderSerializer(orders, many=True)
        return Response(serializer.data)

    def post(self, request):
        # POST /order/ — подтвердить корзину
        cart_id = request.data.get('id')
        contact_id = request.data.get('contact')
        if not cart_id or not contact_id:
            return Response(
                {'detail': 'Нужны id корзины и contact'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        # Ищем корзину пользователя
        try:
            cart = Order.objects.get(pk=cart_id, user=request.user, status='basket')
        except Order.DoesNotExist:
            return Response({'detail': 'Корзина не найдена'}, status=status.HTTP_404_NOT_FOUND)
        # Проверяем, что корзина не пуста
        if not cart.items.exists():
            return Response({'detail': 'Корзина пуста'}, status=status.HTTP_400_BAD_REQUEST)
        # Ищем контакт пользователя
        try:
            contact = Contact.objects.get(pk=contact_id, user=request.user)
        except Contact.DoesNotExist:
            return Response({'detail': 'Контакт не найден'}, status=status.HTTP_404_NOT_FOUND)
        # Подтверждаем заказ: меняем статус и привязываем контакт
        cart.status = 'new'
        cart.contact = contact
        cart.save()
        # Отправляем письмо клиенту (консольный backend — видно в терминале)
        send_mail(
            'Заказ подтверждён',
            f'Ваш заказ #{cart.id} подтверждён. Сумма: {cart.total_sum}',
            'noreply@retail.local',
            [request.user.email],
            fail_silently=True,
        )
        return Response(OrderSerializer(cart).data, status=status.HTTP_201_CREATED)


class PartnerUpdate(APIView):
    """Обновление прайса поставщика по URL (импорт YAML)."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        # Проверяем, что пользователь — поставщик (у него есть магазин)
        if not Shop.objects.filter(user=request.user).exists():
            return Response({'detail': 'Только для магазинов'}, status=status.HTTP_403_FORBIDDEN)
        url = request.data.get('url')
        if not url:
            return Response({'detail': 'Не указан url'}, status=status.HTTP_400_BAD_REQUEST)
        # Валидируем URL
        validator = URLValidator()
        try:
            validator(url)
        except ValidationError:
            return Response({'detail': 'Неверный URL'}, status=status.HTTP_400_BAD_REQUEST)
        # Запускаем существующую management-команду импорта
        try:
            call_command('import_products', url)
        except Exception as e:
            return Response({'detail': f'Ошибка импорта: {e}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        # Привязываем магазин к пользователю, если он ещё не привязан.
        # Ищем магазин без владельца и отдаём его текущему поставщику.
        shop = Shop.objects.filter(user__isnull=True).first()
        if shop:
            shop.user = request.user
            shop.save()

        return Response({'status': True}, status=status.HTTP_200_OK)


class PartnerState(APIView):
    """Статус приёма заказов: GET — получить, POST — включить/выключить."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        try:
            shop = Shop.objects.get(user=request.user)
        except Shop.DoesNotExist:
            return Response({'detail': 'Магазин не найден'}, status=status.HTTP_404_NOT_FOUND)
        return Response({'state': shop.state}, status=status.HTTP_200_OK)

    def post(self, request):
        try:
            shop = Shop.objects.get(user=request.user)
        except Shop.DoesNotExist:
            return Response({'detail': 'Магазин не найден'}, status=status.HTTP_404_NOT_FOUND)
        state = request.data.get('state')
        if state not in ('on', 'off'):
            return Response({'detail': 'state должен быть on или off'}, status=status.HTTP_400_BAD_REQUEST)
        shop.state = (state == 'on')
        shop.save()
        return Response({'state': shop.state}, status=status.HTTP_200_OK)


class PartnerOrders(APIView):
    """Заказы, содержащие товары текущего поставщика."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        try:
            shop = Shop.objects.get(user=request.user)
        except Shop.DoesNotExist:
            return Response({'detail': 'Магазин не найден'}, status=status.HTTP_404_NOT_FOUND)
        # Заказы (не корзины), где есть позиции этого магазина
        orders = Order.objects.filter(
            items__product_info__shop=shop
        ).exclude(status='basket').distinct()
        serializer = PartnerOrderSerializer(orders, many=True, context={'shop': shop})
        return Response(serializer.data, status=status.HTTP_200_OK)