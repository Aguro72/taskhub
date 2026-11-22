from django.contrib import admin
from .models import Category, Customer, Product, Order, Profile
from django.contrib.auth.models import User

admin.site.register(Category)
admin.site.register(Customer)
admin.site.register(Product)
admin.site.register(Order)
admin.site.register(Profile)


# mix profile user info
class Profileinline(admin.StackedInline):
	model = Profile

# extend User Model
class UserAdmin(admin.ModelAdmin):
	model = User
	field = ["username", "first_name", "last_name", "email"]
	inlines = [Profileinline]

#Unregister the old way
admin.site.unregister(User)

#re-register the new way
admin.site.register(User, UserAdmin)
