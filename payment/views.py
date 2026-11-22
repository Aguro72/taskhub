from django.shortcuts import render, redirect
from cart.cart import Cart
from payment.forms import ShippingForm, PaymentForm, PaymentmethodForm
from payment.models import ShippingAddress, Order, OrderItem
from django.contrib.auth.models import User
from django.contrib import messages
from store.models import Product, Profile
import datetime
from django.urls import reverse
from paypal.standard.forms import PayPalPaymentsForm
from django.conf import settings
import uuid
from paymongo import Paymongo
import requests


def orders(request, pk):
	if request.user.is_authenticated and request.user.is_superuser:
		# get order id
		order = Order.objects.get(id=pk)
		# get order items
		items = OrderItem.objects.filter(order=pk)
		if request.POST:
			status = request.POST['shipping_status']
			# check the order status
			if status == "true":
				# get the order
				order = Order.objects.filter(id=pk)
				# update status
				now = datetime.datetime.now()
				order.update(shipped=True, date_shipped=now)
				messages.success(request,"Shipping status updated...")
				return redirect('not_shipped_dash')
			else:
				order = Order.objects.filter(id=pk)
				# update status
				order.update(shipped=False)
			messages.success(request,"Shipping status updated...")
			return redirect('shipped_dash')
		return render(request, "payment/orders.html", {"order":order, "items":items})
	else:
		messages.success(request, "Access denied ...")
		return redirect('home')

def not_shipped_dash(request):
	if request.user.is_authenticated and request.user.is_superuser:
		orders = Order.objects.filter(shipped=False)
		return render(request, "payment/not_shipped_dash.html", {"orders":orders})
	else:
		messages.success(request, "Access denied ...")
		return redirect('home')
	


def shipped_dash(request):
	if request.user.is_authenticated and request.user.is_superuser:
		orders = Order.objects.filter(shipped=True)
		return render(request, "payment/shipped_dash.html", {"orders":orders})
	else:
		messages.success(request, "Access denied ...")
		return redirect('home')
	

def process_order(request):
	if request.POST:
		cart = Cart(request)
		cart_products = cart.get_prods
		quantities = cart.get_quants
		totals = cart.cart_total()
		# get billing info
		payment_form = PaymentForm(request.POST or None)
		my_shipping = request.session.get('my_shipping')
		# gader order info

		# get shipping session data
		full_name = my_shipping['shipping_full_name']
		mobile_number = my_shipping['shipping_mobile_phone']
		shipping_address = f"{my_shipping['shipping_address']}\n{my_shipping['shipping_city']}\n{my_shipping['shipping_state_or_province']}\n{my_shipping['shipping_country']}\n{my_shipping['shipping_zipcode']}"
		amount_paid = totals

		if request.user.is_authenticated:
			user = request.user
			# create order
			create_order = Order(user=user, full_name=full_name, mobile_number=mobile_number, shipping_address=shipping_address, amount_paid=amount_paid)
			create_order.save()
			# add order item...

			# get the order...
			order_id = create_order.pk
			# get products info...
			for product in cart_products():
				# get product ID...
				product_id = product.id
				# get product price...
				if product.is_sale:
					price = product.sale_price
				else:
					price = product.price
				# get quantity...
				for key,value in quantities().items():
					if int(key) == product.id:
						# create order item
						create_order_item = OrderItem(order_id=order_id, product_id=product_id, user=user, quantity=value, price=price)
						create_order_item.save()

			# delete our cart
			for key in list(request.session.keys()):
				if key == "session_key":
					# delete the key
					del request.session[key]

			# delete oldcart from database
			current_user = Profile.objects.filter(user__id=request.user.id)
			current_user.update(old_cart="")



			messages.success(request, "Order placed...")
			return redirect('home')


		else:
			# not logged in...
			create_order = Order(full_name=full_name, mobile_number=mobile_number, shipping_address=shipping_address, amount_paid=amount_paid)
			create_order.save()

			# get the order...
			order_id = create_order.pk
			# get products info...
			for product in cart_products():
				# get product ID...
				product_id = product.id
				# get product price...
				if product.is_sale:
					price = product.sale_price
				else:
					price = product.price
				# get quantity...
				for key,value in quantities().items():
					if int(key) == product.id:
						# create order item
						create_order_item = OrderItem(order_id=order_id, product_id=product_id, quantity=value, price=price)
						create_order_item.save()

			for key in list(request.session.keys()):
				if key == "session_key":
					# delete the key
					del request.session[key]
					
			response = requests.post(url, json=payload, headers=headers)
			print(response.text)
	else:
		messages.success(request, "Access denied")
		return redirect('home')


def billing_info(request):
	if request.POST:
		cart = Cart(request)
		cart_products = cart.get_prods
		quantities = cart.get_quants
		totals = cart.cart_total()
		# create a session with shipping info
		my_shipping = request.POST
		request.session['my_shipping'] = my_shipping

        # get shipping session data
		full_name = my_shipping['shipping_full_name']
		mobile_number = my_shipping['shipping_mobile_phone']
		shipping_address = f"{my_shipping['shipping_address']}\n{my_shipping['shipping_city']}\n{my_shipping['shipping_state_or_province']}\n{my_shipping['shipping_country']}\n{my_shipping['shipping_zipcode']}"
		amount_paid = totals

		my_payment = request.POST
		request.session['my_payment'] = my_payment
		payment_methods = my_payment['payment_method']

		# create paypal from
		host = request.get_host()
		# create invoice number
		my_invoice = str(uuid.uuid4())



		# Multiply by 100 to validate on paymongo amount
		result = totals * 100
		# convert to an integer if you don't want the decimal point
		payment = int(result)
		# create paymongo...
		# paymongo variable
		paymongo = Paymongo(secret_key=settings.PAYMONGO_SECRET_KEY)
		url = "https://api.paymongo.com/v1/checkout_sessions"
		success_url = request.build_absolute_uri('payment_success')
		cancel_url = request.build_absolute_uri('payment_failed')
		payload = { "data": { "attributes": {
            "billing": {
                "name": full_name,
                "phone": mobile_number,
                # "email": "agurodustin@gmail.com"
            },
            "line_items": [
                {
                    "currency": "PHP",
                    "amount": payment,
                    "name": "Ordered Items",
                    "quantity": 1
                }
            ],
            "payment_method_types": [payment_methods],
            "send_email_receipt": True,
            "show_description": True,
            "show_line_items": True,
            "statement_descriptor": "misamis oriental",
            "success_url": success_url,
            "cancel_url": cancel_url,
            "description": "Order payment"
        } } }

		headers = {
		"accept": "application/json",
		"Content-Type": "application/json",
		"authorization": "Basic c2tfdGVzdF9Sb25CeW1mcVRxYkpBNTl5S2d5Z3U5aVE6Sm9mZmF4QDA5MjY1ODQwNDM0"
}

		# create paypal from dictionary
		paypal_dict = {
		    'business': settings.PAYPAL_RECEIVER_EMAIL,
		    'amount': totals,
		    'item_name': 'Item order',
		    'no_shipping': '2',
		    'invoice': my_invoice,
		    'currency_code': 'PHP',
		    'notify_url': 'https://{}{}'.format(host, reverse("paypal-ipn")),
		    'return_url': 'https://{}{}'.format(host, reverse("payment_success")),
		    'cancel_return': 'https://{}{}'.format(host, reverse("payment_failed")),

		}

		# create actual paypal form
		paypal_form = PayPalPaymentsForm(initial=paypal_dict)
		if request.user.is_authenticated:
			billing_form = PaymentForm()
			# if logged in
			user = request.user
			# create order
			create_order = Order(user=user, full_name=full_name, mobile_number=mobile_number, shipping_address=shipping_address, amount_paid=amount_paid, invoice=my_invoice, payment_method=payment_methods)
			create_order.save()

			# add order item...
			# get the order...
			order_id = create_order.pk
			# get products info...
			for product in cart_products():
				# get product ID...
				product_id = product.id
				# get product price...
				if product.is_sale:
					price = product.sale_price
				else:
					price = product.price
				# get quantity...
				for key,value in quantities().items():
					if int(key) == product.id:
						# create order item
						create_order_item = OrderItem(order_id=order_id, product_id=product_id, user=user, quantity=value, price=price)
						create_order_item.save()


			# delete oldcart from database
			current_user = Profile.objects.filter(user__id=request.user.id)
			current_user.update(old_cart="")

			response = requests.post(url, json=payload, headers=headers)
			session_data = response.json()
			checkout_url = session_data['data']['attributes']['checkout_url']
			return redirect(checkout_url)

			return render(request, "payment/billing_info.html", {"paypal_form": paypal_form, "cart_products":cart_products, "quantities":quantities, "totals":totals, "shipping_form":request.POST, "billing_form":billing_form, "response": response, "checkout_url": checkout_url})

		else:
			# if not logged in...
			# create order
			create_order = Order(full_name=full_name, mobile_number=mobile_number, shipping_address=shipping_address, amount_paid=amount_paid, invoice=my_invoice, payment_method=payment_methods)
			create_order.save()

			# get the order...
			order_id = create_order.pk
			# get products info...
			for product in cart_products():
				# get product ID...
				product_id = product.id
				# get product price...
				if product.is_sale:
					price = product.sale_price
				else:
					price = product.price
				# get quantity...
				for key,value in quantities().items():
					if int(key) == product.id:
						# create order item
						create_order_item = OrderItem(order_id=order_id, product_id=product_id, quantity=value, price=price)
						create_order_item.save()

			billing_form = PaymentForm()

			response = requests.post(url, json=payload, headers=headers)
			session_data = response.json()
			checkout_url = session_data['data']['attributes']['checkout_url']
			return redirect(checkout_url)

			
			return render(request, "payment/billing_info.html", {"paypal_form": paypal_form,"cart_products":cart_products, "quantities":quantities, "totals":totals, "shipping_form":request.POST, "billing_form":billing_form ,"checkout_url": checkout_url})
	else:
		messages.success(request, "Access denied")
		return redirect('home')

	

def checkout(request):
	cart = Cart(request)
	cart_products = cart.get_prods
	quantities = cart.get_quants
	totals = cart.cart_total()
# check out as login user
	if request.user.is_authenticated:
		#shipping user
		shipping_user = ShippingAddress.objects.get(user__id=request.user.id)
		#shipping form
		shipping_form = ShippingForm(request.POST or None, instance=shipping_user)
		# payment form
		paymentmethod_form = PaymentmethodForm(request.POST)

		return render(request, "payment/checkout.html", {"cart_products":cart_products, "quantities":quantities, "totals":totals, "shipping_form":shipping_form, "paymentmethod_form":paymentmethod_form})
	else:
		# checkout as guest
		paymentmethod_form = PaymentmethodForm(request.POST)
		shipping_form = ShippingForm(request.POST or None)
		return render(request, "payment/checkout.html", {"cart_products":cart_products, "quantities":quantities, "totals":totals, "shipping_form":shipping_form, "paymentmethod_form":paymentmethod_form})

def payment_success(request):
	# delete our cart
	for key in list(request.session.keys()):
		if key == "session_key":
			# delete the key
			del request.session[key]		

	return render(request, "payment/payment_success.html", {})

def payment_failed(request):
	return render(request, "payment/payment_failed.html", {})