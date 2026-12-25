import secrets
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.utils.translation import gettext_lazy as _
from django.db import models


class UserManager(BaseUserManager):
    """Менеджер для кастомной модели User (логин по email)."""
    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError('Email обязателен')
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', False)
        extra_fields.setdefault('is_superuser', False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')
        return self._create_user(email, password, **extra_fields)


USER_TYPE_CHOICES = (
    ('buyer', 'Покупатель'),
    ('shop', 'Магазин'),
)


class User(AbstractUser):
    """Кастомная модель пользователя: логин по email, роль, компания, должность."""
    REQUIRED_FIELDS = []
    objects = UserManager()
    USERNAME_FIELD = 'email'
    email = models.EmailField(_('email address'), unique=True)
    company = models.CharField(max_length=40, blank=True, verbose_name='Компания')
    position = models.CharField(max_length=40, blank=True, verbose_name='Должность')
    type = models.CharField(
        max_length=5, choices=USER_TYPE_CHOICES, default='buyer',
        verbose_name='Тип пользователя',
    )
    # username оставляем, но он необязателен и не используется для входа
    username = models.CharField(max_length=150, unique=True, blank=True, null=True)

    class Meta:
        verbose_name = 'Пользователь'
        verbose_name_plural = 'Список пользователей'
        ordering = ('email',)

    def __str__(self):
        return f'{self.first_name} {self.last_name} ({self.email})'


class Shop(models.Model):
    """Магазин (поставщик), через который продаются товары."""
    name = models.CharField(max_length=100, verbose_name='Название')
    url = models.URLField(null=True, blank=True, verbose_name='Ссылка на прайс')
    # Поставщик может включать/отключать приём заказов
    state = models.BooleanField(default=True, verbose_name='Приём заказов')
    # Поставщик — пользователь, которому принадлежит магазин.
    user = models.OneToOneField(
        User, on_delete=models.CASCADE, null=True, blank=True,
        related_name='shop', verbose_name='Пользователь'
    )

    class Meta:
        verbose_name = 'Магазин'
        verbose_name_plural = 'Магазины'
        ordering = ['name']

    def __str__(self):
        return self.name


class Category(models.Model):
    """Категория товаров. Одна категория может быть у нескольких магазинов."""
    name = models.CharField(max_length=100, verbose_name='Название')
    external_id = models.BigIntegerField(unique=True, null=True, blank=True, verbose_name='Внешний ID')
    shops = models.ManyToManyField(Shop, related_name='categories', verbose_name='Магазины')

    class Meta:
        verbose_name = 'Категория'
        verbose_name_plural = 'Категории'
        ordering = ['name']

    def __str__(self):
        return self.name


class Product(models.Model):
    """Товар (карточка товара без привязки к магазину)."""
    name = models.CharField(max_length=255, verbose_name='Наименование')
    category = models.ForeignKey(
        Category, on_delete=models.CASCADE, related_name='products', verbose_name='Категория'
    )
    # Артикул из файла импорта (например, apple/iphone/xs-max)
    model = models.CharField(max_length=255, blank=True, verbose_name='Артикул')
    # Внешний ID из файла импорта — для идемпотентности
    external_id = models.BigIntegerField(unique=True, null=True, blank=True, verbose_name='Внешний ID')
    # Картинка (если появится — поле уже есть)
    image = models.ImageField(upload_to='products/', null=True, blank=True, verbose_name='Изображение')

    class Meta:
        verbose_name = 'Товар'
        verbose_name_plural = 'Товары'
        ordering = ['name']

    def __str__(self):
        return self.name


class ProductInfo(models.Model):
    """
    Конкретное предложение товара от конкретного магазина.
    Один и тот же Product может продаваться в нескольких Shop с разной ценой.
    """
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name='product_infos', verbose_name='Товар'
    )
    shop = models.ForeignKey(
        Shop, on_delete=models.CASCADE, related_name='product_infos', verbose_name='Магазин'
    )
    price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Цена')
    price_rrc = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Рекомендованная цена')
    quantity = models.PositiveIntegerField(default=0, verbose_name='Количество')
    # Внешний ID позиции из файла импорта (id товара в прайсе магазина)
    external_id = models.BigIntegerField(null=True, blank=True, verbose_name='Внешний ID')

    class Meta:
        verbose_name = 'Информация о товаре'
        verbose_name_plural = 'Информация о товарах'
        # Один товар + один магазин = одна позиция прайса
        unique_together = ('product', 'shop', 'external_id')
        ordering = ['product', 'shop']

    def __str__(self):
        return f'{self.product.name} — {self.shop.name}'


class Parameter(models.Model):
    """Справочник названий характеристик (например, «Цвет», «Диагональ»)."""
    name = models.CharField(max_length=100, unique=True, verbose_name='Название')

    class Meta:
        verbose_name = 'Характеристика'
        verbose_name_plural = 'Характеристики'
        ordering = ['name']

    def __str__(self):
        return self.name


class ProductParameter(models.Model):
    """Значение характеристики для конкретной позиции товара."""
    product_info = models.ForeignKey(
        ProductInfo, on_delete=models.CASCADE, related_name='parameters', verbose_name='Позиция'
    )
    parameter = models.ForeignKey(
        Parameter, on_delete=models.CASCADE, related_name='product_parameters', verbose_name='Характеристика'
    )
    value = models.CharField(max_length=255, verbose_name='Значение')

    class Meta:
        verbose_name = 'Значение характеристики'
        verbose_name_plural = 'Значения характеристик'
        unique_together = ('product_info', 'parameter')

    def __str__(self):
        return f'{self.parameter.name}: {self.value}'


class Contact(models.Model):
    """Контакт пользователя — используется как адрес доставки."""
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='contacts', verbose_name='Пользователь'
    )
    last_name = models.CharField(max_length=50, verbose_name='Фамилия')
    first_name = models.CharField(max_length=50, verbose_name='Имя')
    middle_name = models.CharField(max_length=50, blank=True, verbose_name='Отчество')
    email = models.EmailField(verbose_name='Email')
    phone = models.CharField(max_length=20, verbose_name='Телефон')

    # Адрес разбит по полям согласно спецификации
    city = models.CharField(max_length=50, verbose_name='Город')
    street = models.CharField(max_length=100, verbose_name='Улица')
    house = models.CharField(max_length=20, verbose_name='Дом')
    building = models.CharField(max_length=20, blank=True, verbose_name='Корпус')
    structure = models.CharField(max_length=20, blank=True, verbose_name='Строение')
    apartment = models.CharField(max_length=20, blank=True, verbose_name='Квартира')

    class Meta:
        verbose_name = 'Контакт'
        verbose_name_plural = 'Контакты'
        ordering = ['last_name', 'first_name']

    def __str__(self):
        return f'{self.last_name} {self.first_name} ({self.city}, {self.street})'


class Order(models.Model):
    """
    Заказ. Корзина — это Order со статусом 'basket'.
    При подтверждении заказа статус меняется на 'new' и привязывается контакт.
    """
    STATUS_CHOICES = [
        ('basket', 'Корзина'),
        ('new', 'Новый'),
        ('confirmed', 'Подтверждён'),
        ('assembled', 'Собран'),
        ('sent', 'Отправлен'),
        ('delivered', 'Доставлен'),
        ('canceled', 'Отменён'),
    ]

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='orders', verbose_name='Пользователь'
    )
    contact = models.ForeignKey(
        Contact, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='orders', verbose_name='Контакт'
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='basket', verbose_name='Статус')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата создания')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Дата обновления')

    class Meta:
        verbose_name = 'Заказ'
        verbose_name_plural = 'Заказы'
        ordering = ['-created_at']

    def __str__(self):
        return f'Заказ #{self.id} ({self.get_status_display()})'

    @property
    def total_sum(self):
        """Сумма всех позиций заказа."""
        return sum(item.total_price for item in self.items.all())


class OrderItem(models.Model):
    """Позиция заказа: конкретный товар + количество."""
    order = models.ForeignKey(
        Order, on_delete=models.CASCADE, related_name='items', verbose_name='Заказ'
    )
    product_info = models.ForeignKey(
        ProductInfo, on_delete=models.CASCADE, related_name='order_items', verbose_name='Позиция товара'
    )
    quantity = models.PositiveIntegerField(default=1, verbose_name='Количество')

    class Meta:
        verbose_name = 'Позиция заказа'
        verbose_name_plural = 'Позиции заказа'
        # В одном заказе одна позиция товара = одна строка (количество суммируется)
        unique_together = ('order', 'product_info')

    def __str__(self):
        return f'{self.product_info.product.name} × {self.quantity}'

    @property
    def total_price(self):
        """Сумма по позиции: цена × количество."""
        return self.product_info.price * self.quantity


class ConfirmEmailToken(models.Model):
    """Токен подтверждения email. Создаётся при регистрации, живёт до подтверждения."""
    user = models.ForeignKey(
        User, on_delete=models.CASCADE,
        related_name='confirm_email_tokens', verbose_name='Пользователь'
    )
    key = models.CharField(max_length=64, unique=True, blank=True, verbose_name='Ключ')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата создания')

    class Meta:
        verbose_name = 'Токен подтверждения Email'
        verbose_name_plural = 'Токены подтверждения Email'

    def save(self, *args, **kwargs):
        # Если ключ не задан — генерируем случайный
        if not self.key:
            self.key = secrets.token_hex(16)
        return super().save(*args, **kwargs)

    def __str__(self):
        return f'Токен для {self.user.email}'