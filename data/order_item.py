class OrderItem:
    """Позиция заказа: модель обуви определенного размера."""
    def __init__(self, id_product, product_name, id_size, size_text, amount, price, stock_amount=None,
                 producer_name=None, id_order_item=None):
        self.id_product = id_product
        self.product_name = product_name
        self.id_size = id_size
        self.size_text = size_text
        self.amount = amount
        self.price = price
        # Остаток размера в БД на момент добавления: больше этого количества заказать нельзя
        self.stock_amount = stock_amount
        # Заполняются для позиций уже оформленного заказа, загруженных из БД
        self.producer_name = producer_name
        self.id_order_item = id_order_item

    def get_sum(self):
        return self.price * self.amount
