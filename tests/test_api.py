import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from backend.models import Category, Product, ProductInfo, Shop, Order

User = get_user_model()


# ---------- 1. Регистрация shop ----------
@pytest.mark.django_db
def test_register_shop_user(api_client, shop_data):
    resp = api_client.post("/api/auth/users/", shop_data, format="json")
    assert resp.status_code == 201, resp.data
    user = User.objects.get(email=shop_data["email"])
    assert user.type == "shop"
    assert user.is_active is False  # djoser создаёт неактивным


# ---------- 2. Активация shop ----------
@pytest.mark.django_db
def test_activate_shop_user(api_client, shop_data):
    api_client.post("/api/auth/users/", shop_data, format="json")
    user = User.objects.get(email=shop_data["email"])

    from django.contrib.auth.tokens import default_token_generator
    from django.utils.encoding import force_bytes
    from django.utils.http import urlsafe_base64_encode

    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)

    resp = api_client.post(
        "/api/auth/users/activation/",
        {"uid": uid, "token": token},
        format="json",
    )
    assert resp.status_code == 204, resp.data
    user.refresh_from_db()
    assert user.is_active is True


# ---------- 3. Логин shop ----------
@pytest.mark.django_db
def test_login_shop_user(api_client, shop_user):
    resp = api_client.post(
        "/api/auth/token/login/",
        {"email": shop_user.email, "password": "strongpass123"},
        format="json",
    )
    assert resp.status_code == 200, resp.data
    assert "auth_token" in resp.data


# ---------- 4. Категории и продукты (shop) ----------
@pytest.mark.django_db
def test_shop_get_categories_and_products(auth_client, category, product):
    resp = auth_client.get("/api/categories/")
    assert resp.status_code == 200
    assert len(resp.data) >= 1

    resp = auth_client.get("/api/products/")
    assert resp.status_code == 200
    assert len(resp.data) >= 1


# ---------- 5. Импорт товаров (mock URL) ----------
@pytest.mark.django_db
def test_partner_update_with_mock_url(auth_client, mock_yaml_response):
    resp = auth_client.post(
        "/api/partner/update/",
        {"url": "http://example.com/data.yaml"},
        format="json",
    )
    assert resp.status_code == 200, resp.data
    assert resp.data["Status"] is True

    assert Shop.objects.filter(name="Импортированный магазин").exists()
    assert Category.objects.filter(name="Импортированная категория").exists()
    assert ProductInfo.objects.filter(name="Товар 1").exists()


# ---------- 6. Регистрация buyer ----------
@pytest.mark.django_db
def test_register_buyer_user(api_client, buyer_data):
    resp = api_client.post("/api/auth/users/", buyer_data, format="json")
    assert resp.status_code == 201, resp.data
    user = User.objects.get(email=buyer_data["email"])
    assert user.type == "buyer"
    assert user.is_active is False


# ---------- 7. Активация buyer ----------
@pytest.mark.django_db
def test_activate_buyer_user(api_client, buyer_data):
    api_client.post("/api/auth/users/", buyer_data, format="json")
    user = User.objects.get(email=buyer_data["email"])

    from django.contrib.auth.tokens import default_token_generator
    from django.utils.encoding import force_bytes
    from django.utils.http import urlsafe_base64_encode

    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)

    resp = api_client.post(
        "/api/auth/users/activation/",
        {"uid": uid, "token": token},
        format="json",
    )
    assert resp.status_code == 204, resp.data
    user.refresh_from_db()
    assert user.is_active is True


# ---------- 8. Логин buyer ----------
@pytest.mark.django_db
def test_login_buyer_user(api_client, buyer_user):
    resp = api_client.post(
        "/api/auth/token/login/",
        {"email": buyer_user.email, "password": "strongpass123"},
        format="json",
    )
    assert resp.status_code == 200, resp.data
    assert "auth_token" in resp.data


# ---------- 9. Категории и продукты (buyer) ----------
@pytest.mark.django_db
def test_buyer_get_categories_and_products(buyer_client, category, product):
    resp = buyer_client.get("/api/categories/")
    assert resp.status_code == 200
    assert len(resp.data) >= 1

    resp = buyer_client.get("/api/products/")
    assert resp.status_code == 200
    assert len(resp.data) >= 1


# ---------- 10. Корзина: несколько продуктов ----------
@pytest.mark.django_db
def test_add_multiple_products_to_basket(buyer_client, product_info):
    # второй ProductInfo
    product2 = Product.objects.create(
        name="Планшет", category=product_info.product.category
    )
    pi2 = ProductInfo.objects.create(
        product=product2,
        shop=product_info.shop,
        name="Планшет Y",
        quantity=5,
        price=20000,
        price_rrc=25000,
    )

    items = [
        {"product_info": product_info.id, "quantity": 2},
        {"product_info": pi2.id, "quantity": 1},
    ]
    resp = buyer_client.post(
        "/api/orders/basket/",
        {"items": items},
        format="json",
    )
    assert resp.status_code == 201, resp.data
    assert len(resp.data["items"]) == 2


# ---------- 11. Подтверждение корзины ----------
@pytest.mark.django_db
def test_confirm_basket(buyer_client, product_info, contact):
    # Добавляем товар
    buyer_client.post(
        "/api/orders/basket/",
        {"items": [{"product_info": product_info.id, "quantity": 1}]},
        format="json",
    )

    # Получаем order_id корзины
    basket = buyer_client.get("/api/orders/basket/").data
    order_id = basket["id"]

    resp = buyer_client.post(
        f"/api/orders/{order_id}/confirm/",
        {"contact_id": contact.id},
        format="json",
    )
    assert resp.status_code == 200, resp.data
    assert resp.data["status"] == "new"


def _extract_list(data):
    """Достаёт список из ответа DRF: list или пагинированный dict."""
    if isinstance(data, dict):
        return data.get("results", [])
    return data


# ---------- 12. Список заказов buyer ----------
@pytest.mark.django_db
def test_get_orders_for_buyer(buyer_client, product_info, contact):
    buyer_client.post(
        "/api/orders/basket/",
        {"items": [{"product_info": product_info.id, "quantity": 1}]},
        format="json",
    )
    basket = buyer_client.get("/api/orders/basket/").data
    order_id = basket["id"]

    buyer_client.post(
        f"/api/orders/{order_id}/confirm/",
        {"contact_id": contact.id},
        format="json",
    )

    resp = buyer_client.get("/api/orders/")
    assert resp.status_code == 200
    orders = _extract_list(resp.data)
    assert len(orders) >= 1
    assert any(o["id"] == order_id for o in orders)


# ---------- 13. Список заказов shop ----------
@pytest.mark.django_db
def test_get_orders_for_shop(auth_client, buyer_client, product_info, contact):
    """
    Текущая реализация OrderViewSet.get_queryset() фильтрует заказы
    только по request.user. Поэтому магазин видит лишь свои заказы
    (как покупатель). Заказ, созданный другим пользователем,
    в его список не попадает — это ожидаемое поведение до доработки.
    """
    # Создаём заказ от имени buyer
    buyer_client.post(
        "/api/orders/basket/",
        {"items": [{"product_info": product_info.id, "quantity": 1}]},
        format="json",
    )
    basket = buyer_client.get("/api/orders/basket/").data
    order_id = basket["id"]

    buyer_client.post(
        f"/api/orders/{order_id}/confirm/",
        {"contact_id": contact.id},
        format="json",
    )

    # Запрос от shop
    resp = auth_client.get("/api/orders/")
    assert resp.status_code == 200
    orders = _extract_list(resp.data)
    # Заказ покупателя не должен быть виден магазину
    assert all(o["id"] != order_id for o in orders)
