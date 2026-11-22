from django.db import models
from django.contrib.auth.models import User
from store.models import Product
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
import datetime

class ShippingAddress(models.Model):
	user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
	shipping_full_name = models.CharField(max_length=100)
	shipping_mobile_phone = models.CharField(max_length=100)
	shipping_address = models.CharField(max_length=100)
	shipping_city = models.CharField(max_length=100)
	shipping_state_or_province = models.CharField(max_length=100, null=True, blank=True)
	shipping_zipcode = models.CharField(max_length=100, null=True, blank=True)
	shipping_country = models.CharField(max_length=100)

	class Meta:
		verbose_name_plural = "Shipping Address"

	def __str__(self):
		return f'Shipping Address - {str(self.id)}'

	# create user shipping address
def create_shipping(sender, instance, created, **kwargs):
	if created:
		user_shipping = ShippingAddress(user=instance)
		user_shipping.save()
#automate the profile thing
post_save.connect(create_shipping, sender=User)

#create oder mode
class Order(models.Model):
	# foreign key
	user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
	full_name = models.CharField(max_length=100)
	mobile_number = models.CharField(max_length=100)
	shipping_address = models.TextField(max_length=200)
	amount_paid = models.DecimalField(max_digits=10, decimal_places=2)
	date_ordered = models.DateTimeField(auto_now_add=True)
	shipped = models.BooleanField(default=False)
	date_shipped = models.DateTimeField(blank=True, null=True)
	# paypal invoice and paid status
	invoice = models.CharField(max_length=100, null=True, blank=True)
	method = (
        ('gcash', 'gcash'),
        ('paymaya', 'paymaya'),
        ('card', 'card'),
        ('shopee_pay', 'shopee pay'),
        ('qrph', 'QR code'),
        ('grab_pay', 'grab pay'),
        ('billease', 'billease'),
        ('dob', 'BPI online'),
        ('dob_ubp', 'UnionBank online'),
        ('brankas_bdo', 'BDO online banking'),
        ('brankas_landbank', 'LandbankiAccess'),
        ('brankas_metrobank', 'Metrobank online'),
    )
	payment_method = models.CharField(max_length=100, null=True, blank=False, choices=method)
	paid = models.BooleanField(default=False)

	def __str__(self):
		return f'Order - {str(self.id)}'


# auto add shippping date
@receiver(pre_save, sender=Order)
def set_shipped_date_on_update(sender, instance, **kwargs):
	if instance.pk:
		now = datetime.datetime.now()
		obj = sender._default_manager.get(pk=instance.pk)
		if instance.shipped and not obj.shipped:
			instance.date_shipped = now		

# create order items model
class OrderItem(models.Model):
	# foreign key
	order = models.ForeignKey(Order, on_delete=models.CASCADE, null=True)
	product = models.ForeignKey(Product, on_delete=models.CASCADE, null=True)
	user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)

	quantity = models.PositiveBigIntegerField(default=1)
	price = models.DecimalField(max_digits=10, decimal_places=2)

	def __str__(self):
		return f'Order Item - {str(self.id)}'