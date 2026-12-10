from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

DISCOUNT_PERCENT = 25
MANY_PAIRS_LIMIT = 5
LOW_STOCK_LIMIT = 3


def get_previous_month_period(calc_date=None):
    """Возвращает первый и последний день предыдущего календарного месяца относительно даты расчета."""
    calc_date = calc_date or date.today()
    first_day_of_current_month = calc_date.replace(day=1)
    last_day_of_previous_month = first_day_of_current_month - timedelta(days=1)
    first_day_of_previous_month = last_day_of_previous_month.replace(day=1)
    return first_day_of_previous_month, last_day_of_previous_month


def get_discount_percent(has_orders_in_previous_month):
    """Скидка 25% действует на товары, по которым не было заказов в предыдущем календарном месяце."""
    if has_orders_in_previous_month:
        return 0
    return DISCOUNT_PERCENT


def calculate_price_with_discount(price, discount_percent):
    """Цена со скидкой в рублях, округленная до копеек."""
    price = Decimal(str(price))
    discounted_price = price * (100 - discount_percent) / 100
    return discounted_price.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def get_amount_text(total_amount):
    """«много» - если пар данной модели (по всем размерам) больше пяти, иначе «мало»."""
    if total_amount > MANY_PAIRS_LIMIT:
        return "много"
    return "мало"


def is_low_stock(total_amount):
    """Товар подсвечивается, если доступно для заказа три пары или меньше."""
    return total_amount <= LOW_STOCK_LIMIT
