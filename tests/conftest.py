import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework.test import APIClient

from backend.models import Category, Product, ProductInfo, Shop, Contact

User = get_user_model()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def shop_data():
    return {
        "email": "shop@example.com",
        "username": "shopuser",
        "password": "strongpass123",
        "re_password": "strongpass123",
        "type": "shop",
    }


@pytest.fixture
def buyer_data():
    return {
        "email": "buyer@example.com",
        "username": "buyeruser",
        "password": "strongpass123",
        "re_password": "strongpass123",
        "type": "buyer",
    }


def register_user(api_client, data):
    return api_client.post("/api/auth/users/", data, format="json")


def activate_user(api_client, user):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    return api_client.post(
        "/api/auth/users/activation/",
        {"uid": uid, "token": token},
        format="json",
    )


def login_user(api_client, email, password):
    return api_client.post(
        "/api/auth/token/login/",
        {"email": email, "password": password},
        format="json",
    )


@pytest.fixture
def shop_user(api_client, shop_data):
    resp = register_user(api_client, shop_data)
    assert resp.status_code == 201, resp.data
    user = User.objects.get(email=shop_data["email"])
    act = activate_user(api_client, user)
    assert act.status_code == 204, act.data
    user.refresh_from_db()
    assert user.is_active
    return user


@pytest.fixture
def buyer_user(api_client, buyer_data):
    resp = register_user(api_client, buyer_data)
    assert resp.status_code == 201, resp.data
    user = User.objects.get(email=buyer_data["email"])
    act = activate_user(api_client, user)
    assert act.status_code == 204, act.data
    user.refresh_from_db()
    assert user.is_active
    return user


@pytest.fixture
def shop_token(api_client, shop_user):
    resp = login_user(api_client, shop_user.email, "strongpass123")
    assert resp.status_code == 200, resp.data
    return resp.data["auth_token"]


@pytest.fixture
def buyer_token(api_client, buyer_user):
    resp = login_user(api_client, buyer_user.email, "strongpass123")
    assert resp.status_code == 200, resp.data
    return resp.data["auth_token"]


@pytest.fixture
def auth_client(shop_token):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Token {shop_token}")
    return client


@pytest.fixture
def buyer_client(buyer_token):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Token {buyer_token}")
    return client


@pytest.fixture
def category():
    return Category.objects.create(name="Электроника")


@pytest.fixture
def product(category):
    return Product.objects.create(name="Смартфон", category=category)


@pytest.fixture
def shop_for_product():
    return Shop.objects.create(name="Тестовый магазин", url="http://example.com")


@pytest.fixture
def product_info(product, shop_for_product):
    return ProductInfo.objects.create(
        product=product,
        shop=shop_for_product,
        name="Смартфон X",
        quantity=10,
        price=10000,
        price_rrc=12000,
    )


@pytest.fixture
def contact(buyer_user):
    return Contact.objects.create(
        user=buyer_user,
        city="Москва",
        street="Ленина",
        address="10",
        phone="+79990000000",
    )


@pytest.fixture
def mock_yaml_response(mocker):
    yaml_content = """
shop: "Импортированный магазин"
categories:
  - id: 1
    name: "Импортированная категория"
goods:
  - id: 101
    name: "Товар 1"
    category: 1
    model: "Model 1"
    price: 100
    price_rrc: 120
    quantity: 5
    parameters:
      color: "red"
      size: "M"
"""
    mock_resp = mocker.Mock()
    mock_resp.text = yaml_content
    mock_resp.raise_for_status = mocker.Mock()  # не бросает исключение
    mocker.patch("backend.views.requests.get", return_value=mock_resp)
    return mock_resp