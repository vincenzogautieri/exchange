import sqlite3
import uuid
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.http import JsonResponse, HttpResponse
from django.shortcuts import render, redirect
from django.views.decorators.http import require_POST, require_safe, require_http_methods
from .forms import OrderForm, RegistrationForm
from .matching import ExchangeError, display_btc, display_usd, display_price
from .store import Store

def current(request):
    # Auth database and trading database form a pair; never reset only one.
    owner=str(request.user.pk)
    store=Store(settings.TRADING_DB)
    store.ensure_wallet(owner)
    return store,owner

def present(data,owner):
    wallet=data['wallet']
    out={'available_btc':display_btc(wallet['btc']),'available_usd':display_usd(wallet['usd']),'locked_btc':display_btc(data['locked_btc']),'locked_usd':display_usd(data['locked_usd'])}
    for side in ('buy','sell'):
        out[side]=[{'id':x['id'],'price':display_price(x['price']),'quantity':display_btc(x['remaining'])} for x in data['book'][side]]
    out['orders']=[{'id':x['id'],'side':x['side'],'price':display_price(x['price']),'quantity':display_btc(x['quantity']),'remaining':display_btc(x['remaining']),'status':x['status'],'created':x['created']} for x in data['orders']]
    out['trades']=[{'id':x['id'],'side':'buy' if x['buyer']==owner else 'sell','price':display_price(x['price']),'quantity':display_btc(x['quantity']),'cost':display_usd(x['price']*x['quantity']),'created':x['created']} for x in data['trades']]
    return out

@login_required
@require_http_methods(['GET','HEAD','POST'])
def home(request):
    try:
        store,owner=current(request)
        form=OrderForm(request.POST if request.method=='POST' else None,initial={'client_id':uuid.uuid4()})
        if request.method=='POST' and form.is_valid():
            d=form.cleaned_data
            try:
                oid=store.place(owner,d['side'],d['price'],d['quantity'],str(d['client_id']))
                messages.success(request,f'Order #{oid} accepted.')
                return redirect('home')
            except ExchangeError as exc:
                form.add_error(None,str(exc))
        return render(request,'app/home.html',{'form':form,'data':present(store.snapshot(owner),owner)})
    except sqlite3.Error:
        return HttpResponse('Trading storage temporarily unavailable.',status=503)

@login_required
@require_POST
def cancel(request,order_id):
    try:
        store,owner=current(request)
        store.cancel(owner,order_id)
        messages.success(request,'Order cancelled. Reserved funds released.')
    except ExchangeError as exc:
        messages.error(request,str(exc))
    except sqlite3.Error:
        return HttpResponse('Trading storage temporarily unavailable.',status=503)
    return redirect('home')

@login_required
@require_safe
def orderBook(request):
    try:
        store,owner=current(request)
        d=present(store.snapshot(owner),owner)
        return JsonResponse({'buy':d['buy'],'sell':d['sell'],'simulation':True})
    except sqlite3.Error:
        return HttpResponse('Trading storage temporarily unavailable.',status=503)

@login_required
@require_safe
def profit(request):
    # Legacy route: intentionally no misleading profit metric.
    try:
        store,owner=current(request)
        d=present(store.snapshot(owner),owner)
        return JsonResponse({k:d[k] for k in ['available_btc','available_usd','locked_btc','locked_usd','trades']})
    except sqlite3.Error:
        return HttpResponse('Trading storage temporarily unavailable.',status=503)

@require_http_methods(['GET','HEAD','POST'])
def registerView(request):
    if request.user.is_authenticated:
        return redirect('home')
    form=RegistrationForm(request.POST if request.method=='POST' else None)
    if request.method=='POST' and form.is_valid():
        form.save()
        messages.success(request,'Account created. Sign in to receive virtual funds.')
        return redirect('login')
    return render(request,'app/register.html',{'form':form})

@require_http_methods(['GET','HEAD','POST'])
def loginView(request):
    if request.user.is_authenticated:
        return redirect('home')
    form=AuthenticationForm(request,data=request.POST if request.method=='POST' else None)
    if request.method=='POST' and form.is_valid():
        login(request,form.get_user())
        return redirect('home')
    return render(request,'app/login.html',{'form':form})

@require_POST
def logoutView(request):
    logout(request)
    return redirect('login')
