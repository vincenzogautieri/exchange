"""Pure price/time priority for a single simulated BTC/USD limit-order book.
Price in USD cents per BTC; quantity in satoshis. Their product is USD * 10^10.
"""
from decimal import Decimal, InvalidOperation
import re

SAT = 100_000_000
USD = 10_000_000_000
MAX_PRICE = 100_000_000  # $1m/BTC
MAX_QTY = 1_000_000_000  # 10 BTC/order
BUY, SELL = 'buy', 'sell'

class ExchangeError(ValueError):
    pass

def units(value, scale, maximum):
    try:
        raw = str(value)
        if not re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,8})?", raw):
            raise ValueError
        d = Decimal(raw)
        if not d.is_finite() or not (Decimal(0) < d <= Decimal(maximum) / scale):
            raise ValueError
        scaled = d * scale
        if scaled != scaled.to_integral_value():
            raise ValueError
        return int(scaled)
    except (InvalidOperation, ValueError, TypeError, OverflowError):
        raise ExchangeError('Invalid price or quantity (positive, within bounds, max 2 price / 8 BTC decimals).') from None

def order_units(side, price, quantity):
    if side not in (BUY, SELL):
        raise ExchangeError('Invalid side.')
    return units(price, 100, MAX_PRICE), units(quantity, SAT, MAX_QTY)

def plan(side, owner, price, quantity, book):
    """Return (maker row, fill quantity) pairs. No mutations or wallet effects.
    Caller must supply funded, active opposite orders; rejects self-crosses.
    """
    if side not in (BUY, SELL) or type(price) is not int or type(quantity) is not int or not 0 < price <= MAX_PRICE or not 0 < quantity <= MAX_QTY:
        raise ExchangeError('Invalid order.')
    eligible = [o for o in book if o['remaining'] > 0 and (o['price'] <= price if side == BUY else o['price'] >= price)]
    if any(o['owner'] == owner for o in eligible):
        raise ExchangeError('Order would cross your own resting order; cancel it first.')
    eligible.sort(key=lambda o: (o['price'] if side == BUY else -o['price'], o['id']))
    result = []
    for maker in eligible:
        if not quantity:
            break
        take = min(quantity, maker['remaining'])
        result.append((maker, take))
        quantity -= take
    return result

def display_usd(n):
    return format(Decimal(n) / USD, ',.10f').rstrip('0').rstrip('.')

def display_btc(n):
    return format(Decimal(n) / SAT, '.8f')

def display_price(n):
    return format(Decimal(n) / 100, ',.2f')
