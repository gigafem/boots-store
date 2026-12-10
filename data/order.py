class Order:
    """Строка списка заказов: номер, дата, клиент и итоги по составу заказа."""
    def __init__(self, id, date_order, id_user, client_name, pairs_count, total_sum):
        self.id = id
        self.date_order = date_order
        self.id_user = id_user
        self.client_name = client_name
        self.pairs_count = pairs_count
        self.total_sum = total_sum
