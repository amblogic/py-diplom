from django.db.models.signals import post_save
from django.dispatch import receiver
from django.core.mail import send_mail
from django.conf import settings
from .models import Order


@receiver(post_save, sender=Order)
def send_order_notifications(sender, instance, created, **kwargs):
    # при создании не не отправлояем
    if created:
        return  

    # Заказ подтверждён — письмо клиенту
    if instance.status == "new":
        subject = f"Заказ №{instance.id} подтверждён"
        message = f"Ваш заказ №{instance.id} принят и будет обработан."
        send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [instance.user.email])

    # Заказ собран — письмо администратору
    if instance.status == "assembled":
        subject = f"Накладная по заказу №{instance.id}"
        items = instance.items.all()
        lines = [
            f"{item.product_info.product.name} — {item.quantity} шт." for item in items
        ]
        message = f"Заказ №{instance.id}:\n" + "\n".join(lines)
        send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [settings.ADMIN_EMAIL])
