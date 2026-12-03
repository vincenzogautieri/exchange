"""Django integration tests: run on a host with Django installed."""
import tempfile
import uuid
from pathlib import Path
from django.contrib.auth.models import User
from django.test import TestCase, Client, override_settings
from django.urls import reverse
from .store import Store, START_BTC, START_USD
from .matching import SAT, USD

class WebTests(TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'trade.sqlite3'
        cfg=override_settings(TRADING_DB=self.path,SESSION_COOKIE_SECURE=False,CSRF_COOKIE_SECURE=False)
        cfg.enable();self.addCleanup(cfg.disable)
        self.a=User.objects.create_user(username='alice',password='demo-unique-pass-472!')
        self.b=User.objects.create_user(username='bob',password='demo-unique-pass-472!')
    def order(self,client,side,price,quantity):
        return client.post(reverse('home'),dict(side=side,price=price,quantity=quantity,client_id=str(uuid.uuid4())))
    def test_auth_required(self):
        self.assertEqual(self.client.get(reverse('home')).status_code,302)
        self.assertEqual(self.client.get(reverse('orderBook')).status_code,302)
    def test_register_login_and_seed(self):
        self.assertRedirects(self.client.post(reverse('register'),dict(username='newuser',password1='demo-unique-pass-493!',password2='demo-unique-pass-493!')),reverse('login'))
        self.assertRedirects(self.client.post(reverse('login'),dict(username='newuser',password='demo-unique-pass-493!')),reverse('home'))
        self.assertContains(self.client.get(reverse('home')),'100,000')
        w=Store(self.path).snapshot(str(User.objects.get(username='newuser').pk))['wallet']
        self.assertEqual(w['btc'],START_BTC)
    def test_two_users_trade_and_wallet_privacy(self):
        self.client.force_login(self.a)
        self.assertEqual(self.order(self.client,'sell','50000','0.5').status_code,302)
        other=Client();other.force_login(self.b)
        self.assertEqual(self.order(other,'buy','51000','0.5').status_code,302)
        self.assertContains(other.get(reverse('home')),'2.50000000')
        data=other.get(reverse('profit')).json()
        self.assertEqual(data['available_usd'],'75,000')
        self.assertEqual(len(data['trades']),1)
        self.assertNotIn('buyer',data['trades'][0]);self.assertNotIn('owner',data['trades'][0])
    def test_invalid_order(self):
        self.client.force_login(self.a)
        self.assertEqual(self.order(self.client,'sell','-1','1').status_code,200)
        self.assertEqual(Store(self.path).snapshot(str(self.a.pk))['orders'],[])
    def test_cancel_ownership_and_post_only(self):
        self.client.force_login(self.a)
        self.order(self.client,'sell','50000','1')
        oid=Store(self.path).snapshot(str(self.a.pk))['orders'][0]['id']
        url=reverse('cancel',args=[oid]);other=Client();other.force_login(self.b)
        self.assertEqual(other.get(url).status_code,405)
        other.post(url)
        self.assertEqual(Store(self.path).snapshot(str(self.a.pk))['locked_btc'],SAT)
        self.client.post(url)
        self.assertEqual(Store(self.path).snapshot(str(self.a.pk))['locked_btc'],0)
    def test_csrf_and_logout(self):
        client=Client(enforce_csrf_checks=True);client.force_login(self.a)
        self.assertEqual(client.post(reverse('home'),{}).status_code,403)
        self.assertEqual(client.get(reverse('logout')).status_code,405)
        client.get(reverse('home'))
        token=client.cookies['csrftoken'].value
        self.assertEqual(client.post(reverse('logout'),{'csrfmiddlewaretoken':token}).status_code,302)
        self.assertEqual(client.get(reverse('home')).status_code,302)
