# py-diplom

Django REST API интернет-магазина: каталог, корзина и заказы, контакты доставки,
импорт товаров от партнёров, регистрация с активацией по email, восстановление
пароля, email-уведомления.

## Стек

- Python 3.10+, Django 4.x, DRF
- djoser — регистрация и активация по email
- django-rest-passwordreset — сброс пароля
- requests + PyYAML — импорт товаров
- SQLite (по умолчанию) / PostgreSQL
- SMTP (Yandex / Gmail / корпоративный) — отправка писем

## Запуск

1. Клонирование и окружение:

   git clone https://github.com/amblogic/py-diplom.git
   
   cd py-diplom

   python -m venv venv
   
   source venv/bin/activate
   
   pip install -r requirements.txt

   На Windows активация: venv\Scripts\activate

2. Переменные окружения — создайте .env в корне проекта:

   SECRET_KEY=change-me
   
   DEBUG=True
   
   ALLOWED_HOSTS=127.0.0.1,localhost

   EMAIL_HOST=smtp.yandex.ru
   
   EMAIL_PORT=465
   
   EMAIL_USE_SSL=True
   
   EMAIL_HOST_USER=your_login@yandex.ru
   
   EMAIL_HOST_PASSWORD=your_app_password
   
   DEFAULT_FROM_EMAIL=your_login@yandex.ru
   
   ADMIN_EMAIL=admin@example.com

   Для Yandex и Gmail нужен пароль приложения, а не обычный пароль.

3. Миграции и суперпользователь:

   python manage.py migrate
   
   python manage.py createsuperuser

4. Запуск:

   python manage.py runserver

API: http://127.0.0.1:8000/api
Админка: http://127.0.0.1:8000/admin/

Для отладки почты без реальной отправки добавьте в .env:

   EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend

Письма (с uid/token активации и токеном сброса пароля) будут печататься
в консоль runserver.

## API

Все пути указаны относительно base_url = http://127.0.0.1:8000/api/.
Авторизация: заголовок Authorization: Token <auth_token> после логина.

<*auth*> — требуется авторизация

### Аутентификация

POST    /auth/users/                     Регистрация (is_active=False) + письмо активации

POST    /auth/users/activation/          Активация: {uid, token} в теле

POST    /auth/users/resend_activation/   Повторная отправка письма

POST    /auth/token/login/               Логин → {"auth_token": "..."}\

POST    /auth/token/logout/              Выход  <*auth*>

GET     /auth/users/me/                  Текущий пользователь <*auth*>

### Пользователи

GET     /users/                          Список пользователей <*auth*>

GET     /users/{id}/                     Профиль  <*auth*>

POST    /users/set_type/                 Сменить type: buyer / shop  <*auth*>

### Каталог

GET    /shops/                          Магазины

GET    /categories/                     Категории

GET    /products/                       Товары

GET    /parameters/                     Параметры

GET    /product-info/                   Предложения (фильтры ?shop_id=, ?category_id=)

### Контакты доставки  (<*auth*> на все методы)

GET    /contacts/                       Список контактов пользователя

POST   /contacts/                       Создать (city, street, address, phone)

PUT    /contacts/{id}/                  Изменить

PATCH  /contacts/{id}/                  Частично изменить

DELETE /contacts/{id}/                  Удалить

### Корзина и заказы  (<*auth*> на все методы)

GET    /orders/basket/                  Текущая корзина

POST   /orders/basket/                  Добавить/обновить: {"items":[{"product_info":ID,"quantity":N}]}

PUT    /orders/basket/                  Полностью заменить состав корзины

DELETE /orders/basket/                  Удалить позицию: {"product_info_id": ID}

POST   /orders/{id}/confirm/            Подтвердить: {"contact_id": ID} → статус new

GET    /orders/                         Список заказов пользователя

GET    /orders/{id}/                    Детали заказа

Статусы заказа: basket → new → confirmed → assembled → sent → delivered / canceled.

### Импорт товаров  (<*auth*> на все методы)

POST   /partner/update/                 YAML по URL: {"url": "https://..."}. Только type=shop.
                                        Ошибки: 400/502/504

### Восстановление пароля

POST   /password_reset/                 Запрос: {"email": "..."} → письмо с токеном

POST   /password_reset/confirm/         Смена пароля: {"token": "...", "password": "..."}

### Прочее

GET    /ping/                           Проверка доступности сервера

## Тесты

Запуск:

   pytest -v

Покрывают: регистрацию/активацию/логин shop и buyer, каталог, импорт товаров
(с моком URL), работу корзины, подтверждение заказа, списки заказов.
Тестовая БД создаётся и удаляется автоматически — данные в основной БД
не затрагиваются.