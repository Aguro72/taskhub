from django import forms
from .models import ShippingAddress, Order

class PaymentmethodForm(forms.ModelForm):
    class Meta:
    	model = Order
    	fields = ['payment_method']

class ShippingForm(forms.ModelForm):
	shipping_full_name = forms.CharField(label="", widget=forms.TextInput(attrs={'class':'form-control', 'placeholder':'Full Name'}), required=True)
	shipping_mobile_phone = forms.CharField(label="", widget=forms.TextInput(attrs={'class':'form-control', 'placeholder':'Contact number'}), required=True)
	shipping_address = forms.CharField(label="", widget=forms.TextInput(attrs={'class':'form-control', 'placeholder':'Address'}), required=True)
	shipping_city = forms.CharField(label="", widget=forms.TextInput(attrs={'class':'form-control', 'placeholder':'City'}), required=True)
	shipping_state_or_province = forms.CharField(label="", widget=forms.TextInput(attrs={'class':'form-control', 'placeholder':'State or Province'}), required=False)
	shipping_zipcode = forms.CharField(label="", widget=forms.TextInput(attrs={'class':'form-control', 'placeholder':'Zipcode'}), required=False)
	shipping_country = forms.CharField(label="", widget=forms.TextInput(attrs={'class':'form-control', 'placeholder':'Country'}), required=True)

	class Meta:
		model = ShippingAddress
		fields = ['shipping_full_name', 'shipping_mobile_phone', 'shipping_address', 'shipping_city', 'shipping_state_or_province', 'shipping_zipcode', 'shipping_country']

		exclude = ['user',]

	def __init__(self, *args, **kwargs):
		super(ShippingForm, self).__init__(*args, **kwargs)

		self.fields['shipping_mobile_phone'].help_text = '<span class="form-text text-muted"><small>Mobile phone number</small></span>'
		self.fields['shipping_address'].help_text = '<span class="form-text text-muted"><small>Brgy/street/building/House no./subdivision address.</small></span>'

class PaymentForm(forms.Form):
	card_name = forms.CharField(label="", widget=forms.TextInput(attrs={'class':'form-control', 'placeholder':'Your full name on card'}), required=True)
	card_number = forms.CharField(label="", widget=forms.TextInput(attrs={'class':'form-control', 'placeholder':'Card 16-digits'}), required=True)
	card_exp_date = forms.CharField(label="", widget=forms.TextInput(attrs={'class':'form-control', 'placeholder':'Expiry date'}), required=True)
	card_ccv_number = forms.CharField(label="", widget=forms.TextInput(attrs={'class':'form-control', 'placeholder':'ccv'}), required=True)
	card_address1 = forms.CharField(label="", widget=forms.TextInput(attrs={'class':'form-control', 'placeholder':'Brgy/street/building/house no./subdivision address'}), required=True)
	card_city = forms.CharField(label="", widget=forms.TextInput(attrs={'class':'form-control', 'placeholder':'City'}), required=True)
	card_state_or_province = forms.CharField(label="", widget=forms.TextInput(attrs={'class':'form-control', 'placeholder':'State or Province'}), required=True)
	card_country = forms.CharField(label="", widget=forms.TextInput(attrs={'class':'form-control', 'placeholder':'Country'}), required=True)
	card_zipcode = forms.CharField(label="", widget=forms.TextInput(attrs={'class':'form-control', 'placeholder':'Zipcode'}), required=True)

