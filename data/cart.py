from decimal import Decimal


class Cart:
    """Формируемый заказ. Хранится до подтверждения или отказа от заказа."""
    def __init__(self):
        self.items = []

    def add_item(self, new_item):
        # Одинаковые модель и размер объединяются в одну позицию
        for item in self.items:
            if item.id_product == new_item.id_product and item.id_size == new_item.id_size:
                item.amount += new_item.amount
                item.stock_amount = new_item.stock_amount
                return
        self.items.append(new_item)

    def remove_item(self, index):
        del self.items[index]

    def get_reserved_amount(self, id_product, id_size=None):
        """Количество пар товара (или его размера), уже добавленных в заказ."""
        return sum(item.amount for item in self.items
                   if item.id_product == id_product and (id_size is None or item.id_size == id_size))

    def get_total_sum(self):
        return sum((item.get_sum() for item in self.items), Decimal("0.00"))

    def get_pairs_count(self):
        return sum(item.amount for item in self.items)

    def is_empty(self):
        return not self.items

    def clear(self):
        self.items.clear()
