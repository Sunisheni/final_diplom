# Backend для автоматизации закупок в розничной сети

Дипломный проект по профессии «Python-разработчик».

## Описание
Сервис предоставляет REST API для автоматизации закупок.
Взаимодействие с приложением ведется исключительно через API запросы.

Роли:
- **Клиент (покупатель)**: просмотр каталога, управление корзиной, оформление заказов.
- **Поставщик**: обновление прайса, управление статусом приема заказов, получение списка заказов.

Роль определяется полем `type` у пользователя (`buyer` / `shop`), а также связью `Shop.user`.

## Стек технологий
- Python 3.10+
- Django 5.2
- Django Rest Framework
- PostgreSQL
- DRF Token Authentication
- django-rest-passwordreset (сброс пароля)
- PyYAML (для импорта)
- python-dotenv (для .env)

## Установка и запуск

1. Клонируйте репозиторий и перейдите в папку проекта:
   ```bash
   git clone <URL репозитория>
   cd <папка проекта>
   ```

2. Создайте виртуальное окружение и активируйте его:
   ```bash
   python -m venv env
   # Windows:
   env\Scripts\activate
   # Linux/Mac:
   source env/bin/activate
   ```

3. Установите зависимости:
   ```bash
   pip install -r requirements.txt
   ```

4. Создайте базу данных PostgreSQL и пользователя:
   ```sql
   CREATE DATABASE retail_orders_db;
   CREATE USER retail_user WITH PASSWORD 'order';
   GRANT ALL PRIVILEGES ON DATABASE retail_orders_db TO retail_user;
   ALTER DATABASE retail_orders_db OWNER TO retail_user;
   ```

5. Создайте файл `.env` на основе `.env.example` и укажите свои значения:
   ```text
   SECRET_KEY=...
   DEBUG=True
   ALLOWED_HOSTS=127.0.0.1,localhost
   DB_NAME=retail_orders_db
   DB_USER=retail_user
   DB_PASSWORD=order
   DB_HOST=localhost
   DB_PORT=5432
   EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
   ADMIN_EMAIL=admin@retail.local
   ```

6. Примените миграции:
   ```bash
   python manage.py makemigrations
   python manage.py migrate
   ```

7. Импортируйте товары из YAML (пример):
   ```bash
   python manage.py import_products https://raw.githubusercontent.com/netology-code/pd-diplom/master/data/shop1.yaml
   ```
   Для привязки магазина к поставщику передайте email пользователя:
   ```bash
   python manage.py import_products <url> --user shop@example.com
   ```
   (при импорте через API `POST /partner/update/` привязка к текущему поставщику происходит автоматически).

8. Запустите сервер:
   ```bash
   python manage.py runserver
   ```

## Эндпоинты API

Базовый префикс: `/api/v1/`

### Пользователь
- `POST /user/register/` — регистрация (`first_name`, `last_name`, `email`, `password`; опционально `company`, `position`, `type` — `buyer`/`shop`, по умолчанию `buyer`). Шлёт токен на email; в dev-режиме письмо печатается в консоль.
- `POST /user/register/confirm/` — подтверждение email (`email`, `token`)
- `POST /user/login/` — вход (`email`, `password`), возвращает Token
- `GET/PUT /user/details/` — профиль
- `GET/POST/PUT/DELETE /user/contact/` — контакты (адреса доставки)
- `POST /user/password_reset/` — запрос сброса пароля (`email`)
- `POST /user/password_reset/confirm/` — подтверждение сброса (`email`, `token`, `password`)

### Каталог
- `GET /shops/` — список магазинов
- `GET /categories/` — список категорий
- `GET /products/?shop_id=&category_id=` — товары с фильтрами

### Корзина
- `GET /basket/` — просмотр
- `POST /basket/` — добавить (`items`: `[{"product_info": 1, "quantity": 2}]`)
- `PUT /basket/` — обновить количество (`items`: `[{"id": 1, "quantity": 5}]`)
- `DELETE /basket/` — удалить пачкой (`items`: `"1,2"`)

### Заказы
- `GET /order/` — список заказов пользователя
- `POST /order/` — подтвердить заказ (`id` корзины, `contact`). Отправляет письма клиенту и администратору (`ADMIN_EMAIL`).

### Партнёр (поставщик)
- `POST /partner/update/` — импорт прайса по `url` (только для `type='shop'`). Магазин привязывается к текущему поставщику.
- `GET/POST /partner/state/` — статус приёма заказов (`state`: `on`/`off`)
- `GET /partner/orders/` — заказы со своими товарами

## Авторизация
Все защищённые эндпоинты требуют заголовок:
```text
Authorization: Token <ключ>
```

## Примечания
- В режиме разработки письма выводятся в консоль (`EMAIL_BACKEND=...console...`).
- Для продакшена нужно настроить SMTP.
- Сброс пароля реализован через `django-rest-passwordreset`.
- Продвинутая часть (админка склада, Celery, docker-compose) не реализована.