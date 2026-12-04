from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.authtoken.models import Token
from django.http import JsonResponse
import yaml
import requests
import logging
from requests.exceptions import RequestException, Timeout, HTTPError
from urllib.request import urlopen
from .models import ProductParameter

from rest_framework.decorators import api_view, permission_classes

from .models import (
    Shop,
    Category,
    Product,
    ProductInfo,
    Parameter,
    Order,
    OrderItem,
    Contact,
)
from .serializers import (
    UserSerializer,
    LoginSerializer,
    ContactSerializer,
    ShopSerializer,
    CategorySerializer,
    ProductSerializer,
    ParameterSerializer,
    ProductInfoSerializer,
    OrderSerializer,
)
logger = logging.getLogger(__name__)

class UserViewSet(viewsets.GenericViewSet):
    serializer_class = UserSerializer
    permission_classes = [AllowAny]

    @action(detail=False, methods=["post"])
    def register(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        token, _ = Token.objects.get_or_create(user=user)
        return Response({"token": token.key}, status=201)

    @action(detail=False, methods=["post"])
    def login(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        token, _ = Token.objects.get_or_create(user=user)
        return Response({"token": token.key})

    @action(detail=False, methods=["post"], permission_classes=[IsAuthenticated])
    def logout(self, request):
        Token.objects.filter(user=request.user).delete()
        return Response(status=204)

    # Запрос сведений о себе
    @action(detail=False, methods=["get"], permission_classes=[IsAuthenticated])
    def me(self, request):
        serializer = self.get_serializer(request.user)
        return Response(serializer.data)

    # Смена типа у своего пользователя
    @action(detail=False, methods=["post"], permission_classes=[IsAuthenticated])
    def set_type(self, request):
        new_type = request.data.get("type")

        if new_type not in ["buyer", "shop"]:
            return Response(
                {"error": 'type должен быть "buyer" или "shop"'},
                status=400,
            )

        user = request.user
        user.type = new_type
        user.save()

        return Response(
            {
                "status": "ok",
                "type": user.type,
            }
        )


class ContactViewSet(viewsets.ModelViewSet):
    serializer_class = ContactSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Contact.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ShopViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Shop.objects.all()
    serializer_class = ShopSerializer
    permission_classes = [AllowAny]


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [AllowAny]


class ProductViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Product.objects.all()
    serializer_class = ProductSerializer
    permission_classes = [AllowAny]


class ParameterViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Parameter.objects.all()
    serializer_class = ParameterSerializer
    permission_classes = [AllowAny]


class ProductInfoViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ProductInfoSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        qs = ProductInfo.objects.all()
        shop_id = self.request.query_params.get("shop_id")
        category_id = self.request.query_params.get("category_id")
        if shop_id:
            qs = qs.filter(shop_id=shop_id)
        if category_id:
            qs = qs.filter(product__category_id=category_id)
        return qs


class OrderViewSet(viewsets.ModelViewSet):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Order.objects.filter(user=self.request.user).order_by("-dt")

    def _basket(self):
        basket, _ = Order.objects.get_or_create(user=self.request.user, status="basket")
        return basket

    @action(detail=False, methods=["get", "post", "put", "delete"])
    def basket(self, request):
        basket = self._basket()

        if request.method == "GET":
            return Response(self.get_serializer(basket).data)

        if request.method == "POST":
            items = request.data.get("items", [])

            for item in items:
                product_info_id = item.get("product_info")
                try:
                    product_info = ProductInfo.objects.get(id=item["product_info"])
                except ProductInfo.DoesNotExist:
                    return Response(
                        {"error": f"Товар с id={product_info_id} не найден"}, status=404
                    )

            for item in items:
                product_info = ProductInfo.objects.get(id=item["product_info"])
                OrderItem.objects.update_or_create(
                    order=basket,
                    product_info=product_info,
                    defaults={"quantity": item["quantity"]},
                )
            return Response(self.get_serializer(basket).data, status=201)

        if request.method == "PUT":
            items = request.data.get("items", [])

            for item in items:
                product_info_id = item.get("product_info")
                if not ProductInfo.objects.filter(id=product_info_id).exists():
                    return Response(
                        {"error": f"Товар с id={product_info_id} не найден"},
                        status=404,
                    )

            basket.items.all().delete()
            for item in items:
                product_info = ProductInfo.objects.get(id=item["product_info"])
                OrderItem.objects.create(
                    order=basket,
                    product_info=product_info,
                    quantity=item["quantity"],
                )
            return Response(self.get_serializer(basket).data)

        if request.method == "DELETE":
            product_info_id = request.data.get("product_info_id")
            basket.items.filter(product_info_id=product_info_id).delete()
            return Response(self.get_serializer(basket).data)

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        order = self.get_object()
        if order.status != "basket":
            return Response({"error": "Подтвердить можно только корзину"}, status=400)
        if not order.items.exists():
            return Response({"error": "Корзина пуста"}, status=400)

        contact_id = request.data.get("contact_id")
        if not contact_id:
            return Response({"error": "Не передан contact_id"}, status=400)
        contact = get_object_or_404(Contact, id=contact_id, user=request.user)

        order.contact = contact
        order.status = "new"
        order.save()

        return Response(self.get_serializer(order).data, status=200)


def ping(request):
    return JsonResponse({"status": "ok", "message": "Сервер работает"})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def partner_update(request):
    if request.user.type != "shop":
        return Response(
            {"Status": False, "Error": "Только для магазинов"},
            status=403,
        )

    url = request.data.get("url")
    if not url:
        return Response(
            {"Status": False, "Error": "Не передан url"},
            status=400,
        )

    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = yaml.safe_load(response.text)
    except Timeout:
        return Response(
            {"Status": False, "Error": "Таймаут при загрузке файла"}, status=504
        )
    except HTTPError as e:
        return Response(
            {"Status": False, "Error": f"HTTP ошибка: {e.response.status_code}"},
            status=502,
        )
    except RequestException as e:
        return Response(
            {"Status": False, "Error": f"Ошибка сети: {str(e)}"}, status=502
        )
    except yaml.YAMLError:
        return Response({"Status": False, "Error": "Некорректный YAML"}, status=400)

    shop, _ = Shop.objects.get_or_create(name=data["shop"])

    for cat in data["categories"]:
        category, created = Category.objects.get_or_create(
            id=cat["id"],
            defaults={"name": cat["name"]},
        )
        if not created and category.name != cat["name"]:
            # Категория с таким ID уже существует, но с другим именем — предупреждение
            logger.warning(f"Category ID {cat['id']} already exists with name '{category.name}', "
                        f"supplier sent '{cat['name']}'")
        category.shops.add(shop)

    ProductInfo.objects.filter(shop=shop).delete()

    for item in data["goods"]:
        product, _ = Product.objects.get_or_create(
            name=item["name"],
            category_id=item["category"],
        )
        product_info = ProductInfo.objects.create(
            product=product,
            shop=shop,
            external_id=item["id"],
            model=item["model"],
            name=item["name"],
            price=item["price"],
            price_rrc=item["price_rrc"],
            quantity=item["quantity"],
        )

        for name, value in item.get("parameters", {}).items():
            parameter, _ = Parameter.objects.get_or_create(name=name)
            ProductParameter.objects.create(
                product_info=product_info,
                parameter=parameter,
                value=str(value),
            )

    return Response({"Status": True})
