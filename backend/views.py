from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.core.mail import send_mail
from rest_framework import permissions, status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import ConfirmEmailToken, Contact, Category, Product, Shop
from .serializers import (
    CategorySerializer,
    ContactSerializer,
    LoginSerializer,
    ProductSerializer,
    ShopSerializer,
    UserSerializer,
    )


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