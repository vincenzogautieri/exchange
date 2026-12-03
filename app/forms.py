from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .matching import order_units, ExchangeError
class RegistrationForm(UserCreationForm):
    class Meta:
        model=User
        fields=('username',)
class OrderForm(forms.Form):
    side=forms.ChoiceField(choices=[('buy','Buy'),('sell','Sell')])
    price=forms.CharField(max_length=22, label='Limit price (USD per BTC)',widget=forms.TextInput(attrs={'inputmode':'decimal','placeholder':'50000.00'}))
    quantity=forms.CharField(max_length=22,label='Quantity (BTC)',widget=forms.TextInput(attrs={'inputmode':'decimal','placeholder':'0.10'}))
    client_id=forms.UUIDField(widget=forms.HiddenInput)
    def clean(self):
        data=super().clean()
        if all(k in data for k in ('side','price','quantity')):
            try:
                order_units(data['side'],data['price'],data['quantity'])
            except ExchangeError as exc:
                raise forms.ValidationError(str(exc)) from exc
        return data
