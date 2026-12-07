from djoser.serializers import UserCreateSerializer as BaseUserCreateSerializer
from rest_framework import serializers

from .models import (
    Category,
    Contact,
    Order,
    OrderItem,
    Parameter,
    Product,
    ProductInfo,
    ProductParameter,
    Shop,
    User,
)


class UserSerializer(serializers.ModelSerializer):
    """Используется в UserViewSet (CRUD, /users/, /users/set_type/)."""

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "username",
            "first_name",
            "last_name",
            "company",
            "position",
            "type",
        )
        read_only_fields = ("id", "email", "username")


class UserCreateSerializer(BaseUserCreateSerializer):
    type = serializers.ChoiceField(
        choices=("buyer", "shop"), required=False, default="buyer"
    )

    class Meta(BaseUserCreateSerializer.Meta):
        model = User
        fields = (
            "id",
            "email",
            "username",
            "password",
            "first_name",
            "last_name",
            "company",
            "position",
            "type",
        )

    def create(self, validated_data):
        user_type = validated_data.pop("type", "buyer")

        # djoser вызовет User.objects.create_user(**validated_data)
        user = super().create(validated_data)

        # принудительно выставляем type ещё раз после создания
        if user.type != user_type:
            User.objects.filter(pk=user.pk).update(type=user_type)
            user.refresh_from_db(fields=["type"])

        return user


class ShopSerializer(serializers.ModelSerializer):
    class Meta:
        model = Shop
        fields = ("id", "name", "url", "state")
        read_only_fields = "id"


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name", "shops")


class ParameterSerializer(serializers.ModelSerializer):
    class Meta:
        model = Parameter
        fields = ("id", "name")


class ProductSerializer(serializers.ModelSerializer):
    category = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = Product
        fields = ("id", "name", "category")


class ProductParameterSerializer(serializers.ModelSerializer):
    parameter = serializers.CharField(source="parameter.name", read_only=True)

    class Meta:
        model = ProductParameter
        fields = ("id", "parameter", "value")


class ProductInfoSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)
    shop = ShopSerializer(read_only=True)
    parameters = ProductParameterSerializer(many=True, read_only=True)

    class Meta:
        model = ProductInfo
        fields = (
            "id",
            "product",
            "shop",
            "name",
            "quantity",
            "price",
            "price_rrc",
            "parameters",
        )


class ContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = Contact
        fields = ("id", "city", "street", "address", "phone")
        read_only_fields = ("id",)


class OrderItemSerializer(serializers.ModelSerializer):
    product_info = ProductInfoSerializer(read_only=True)

    class Meta:
        model = OrderItem
        fields = ("id", "product_info", "quantity")


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    contact = ContactSerializer(read_only=True)
    total_sum = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = ("id", "dt", "status", "items", "contact", "total_sum")

    def get_total_sum(self, obj):
        return sum(i.product_info.price * i.quantity for i in obj.items.all())
