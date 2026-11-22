from django.db import models
import datetime
from django.contrib.auth.models import User
from django.db.models.signals import post_save

class Profile(models.Model):
	user = models.OneToOneField(User, on_delete=models.CASCADE)
	date_modified = models.DateTimeField(User, auto_now=True)
	mobile_phone = models.CharField(max_length=11, blank=True)
	address = models.CharField(max_length=50, blank=True)
	city = models.CharField(max_length=50, blank=True)
	province_or_state = models.CharField(max_length=50, blank=True)
	country = models.CharField(max_length=50, blank=True)
	zipcode = models.CharField(max_length=50, blank=True)
	old_cart = models.CharField(max_length=50, blank=True, null=True)

	def  __str__(self):
		return self.user.username

# create user profile
def create_profile(sender, instance, created, **kwargs):
	if created:
		user_profile = Profile(user=instance)
		user_profile.save()
#automate the profile thing
post_save.connect(create_profile, sender=User)



class Category(models.Model):
	name = models.CharField(max_length=50)

	def __str__(self):
		return self.name

	class Meta:
		verbose_name_plural = 'categories'

class Customer(models.Model):
	first_name = models.CharField(max_length=50)
	last_name = models.CharField(max_length=50)
	mobile_phone = models.CharField(max_length=11)
	email = models.EmailField(max_length=50)
	password = models.CharField(max_length=50)

	def __str__(self):
		return f'{self.frist_name} {self.last_name}'

class Product(models.Model):
	name = models.CharField(max_length=50)
	price = models.DecimalField(default=0, decimal_places=2, max_digits=6)
	category = models.ForeignKey(Category, on_delete=models.CASCADE, default=1)
	description = models.CharField(max_length=250, default='', blank=True, null=True)
	image = models.ImageField(upload_to="uploads/product/")
	# Sale Stuff
	is_sale = models.BooleanField(default=False)
	sale_price = models.DecimalField(default=0, decimal_places=2, max_digits=6)


	def __str__(self):
		return self.name

class Order(models.Model):
	product = models.ForeignKey(Product, on_delete=models.CASCADE)
	custumer = models.ForeignKey(Customer,on_delete=models.CASCADE)
	quantity = models.IntegerField(default=1)
	address = models.CharField(max_length=100, default='', blank=True)
	mobile_phone =models.CharField(max_length=11)
	date =models.DateField(default=datetime.datetime.today)
	status = models.BooleanField(default=False)

	def __str__(self):
		return self.product

# Create your models here.
