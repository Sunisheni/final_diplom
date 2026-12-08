import yaml
import requests
from django.core.management.base import BaseCommand
from backend.models import Shop, Category, Product, ProductInfo, Parameter, ProductParameter


class Command(BaseCommand):
    help = 'Импорт товаров из YAML файла (локального или по ссылке)'

    def add_arguments(self, parser):
        # Аргумент для указания пути к файлу или ссылки
        parser.add_argument('file_path', type=str, help='Путь к YAML файлу или URL')

    def handle(self, *args, **options):
        file_path = options['file_path']

        # 1. Загружаем YAML
        if file_path.startswith('http://') or file_path.startswith('https://'):
            self.stdout.write(self.style.SUCCESS(f'Загрузка по ссылке: {file_path}'))
            response = requests.get(file_path)
            data = yaml.safe_load(response.content)
        else:
            self.stdout.write(self.style.SUCCESS(f'Чтение файла: {file_path}'))
            with open(file_path, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f)

        # 2. Создаем или обновляем магазин
        shop_name = data.get('shop')
        shop, _ = Shop.objects.get_or_create(name=shop_name)
        self.stdout.write(f'Магазин: {shop_name}')

        # 3. Создаем категории
        for category_data in data.get('categories', []):
            category, _ = Category.objects.get_or_create(
                external_id=category_data['id'],
                defaults={'name': category_data['name']}
            )
            category.shops.add(shop)

        # 4. Импортируем товары
        for product_data in data.get('goods', []):
            # Ищем категорию
            category = Category.objects.get(external_id=product_data['category'])

            # Создаем или обновляем сам товар (карточку)
            product, _ = Product.objects.update_or_create(
                external_id=product_data['id'],
                defaults={
                    'name': product_data['name'],
                    'category': category,
                    'model': product_data.get('model', ''),
                }
            )

            # Создаем или обновляем предложение от магазина (цена, количество)
            product_info, _ = ProductInfo.objects.update_or_create(
                product=product,
                shop=shop,
                external_id=product_data['id'],
                defaults={
                    'price': product_data['price'],
                    'price_rrc': product_data['price_rrc'],
                    'quantity': product_data['quantity'],
                }
            )

            # Обрабатываем характеристики (параметры)
            for param_name, param_value in product_data.get('parameters', {}).items():
                parameter, _ = Parameter.objects.get_or_create(name=param_name)
                ProductParameter.objects.update_or_create(
                    product_info=product_info,
                    parameter=parameter,
                    defaults={'value': str(param_value)}
                )

        self.stdout.write(self.style.SUCCESS('Импорт успешно завершен!'))