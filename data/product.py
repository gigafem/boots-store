class Product:
    def __init__(self, id, name, id_category, category_name, producer_name, composition, description, price, photo,
                 total_amount, discount_percent, price_with_discount):
        self.id = id
        self.name = name
        self.id_category = id_category
        self.category_name = category_name
        self.producer_name = producer_name
        self.composition = composition
        self.description = description
        self.price = price
        self.photo = photo
        self.total_amount = total_amount
        self.discount_percent = discount_percent
        self.price_with_discount = price_with_discount
