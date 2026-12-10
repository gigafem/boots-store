from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QWidget, QMessageBox

from data.order_item import OrderItem
from service.app_config import COMPANY_NAME
from service.db_service import DBService
from service.window_helper import setup_window, format_price, format_size, format_pairs
from view.product_form_ui import Ui_ProductForm


class ProductFormService(QWidget, Ui_ProductForm):
    """Просмотр данных выбранного товара и добавление выбранного размера в заказ.
    catalog - окно, из которого выбран товар: каталог пользователя или форма нового заказа менеджера."""
    def __init__(self, catalog, id_product):
        super().__init__()
        self.setupUi(self)
        setup_window(self, "Просмотр товара", catalog.user)
        self.company_l.setText(f"{COMPANY_NAME} - просмотр товара")
        self.catalog = catalog
        self.cart = catalog.cart
        # True - если пользователь переходит к заказу, а не возвращается в каталог
        self.going_to_order = False

        # Данные товара и размерный ряд загружаются из БД при каждом открытии формы
        db = DBService()
        products = db.get_products_info(id_product=id_product)
        self.product = products[0] if products else None
        self.sizes = db.get_product_sizes(id_product) if self.product else None
        if self.product is None or self.sizes is None:
            self.product = None
            return

        self.fill_fields()
        self.fill_sizes()

        self.size_cb.currentIndexChanged.connect(lambda: self.update_amount_limit())
        self.add_btn.clicked.connect(lambda: self.add_to_order())
        self.back_btn.clicked.connect(lambda: self.close())
        self.order_btn.clicked.connect(lambda: self.open_order_form())

    def fill_fields(self):
        product = self.product
        self.photo_l.setPixmap(product.photo.scaled(self.photo_l.minimumSize(), Qt.AspectRatioMode.KeepAspectRatio,
                                                    Qt.TransformationMode.SmoothTransformation))
        self.name_l.setText(product.name)
        self.producer_l.setText(f"Производство: {product.producer_name}")
        self.category_l.setText(f"Категория: {product.category_name}")
        if product.discount_percent > 0:
            self.price_l.setText(f"Цена со скидкой: <b>{format_price(product.price_with_discount)}</b> "
                                 f"(без скидки <s>{format_price(product.price)}</s>, "
                                 f"скидка {product.discount_percent}%)")
        else:
            self.price_l.setText(f"Цена со скидкой: <b>{format_price(product.price_with_discount)}</b> "
                                 f"(скидка на товар не действует)")
        self.composition_l.setText(f"Состав: {product.composition or 'не указан'}")
        self.description_l.setText(f"Описание: {product.description or 'не указано'}")
        size_range = ", ".join(format_size(size_value) for _, size_value, _ in self.sizes)
        self.size_range_l.setText(f"Размерный ряд: {size_range or 'не указан'}")

    def get_available_amount(self, id_size, stock_amount):
        return stock_amount - self.cart.get_reserved_amount(self.product.id, id_size)

    def fill_sizes(self):
        """В список попадают только размеры, которые еще можно заказать с учетом текущего заказа."""
        self.size_cb.clear()
        for id_size, size_value, stock_amount in self.sizes:
            available_amount = self.get_available_amount(id_size, stock_amount)
            if available_amount > 0:
                self.size_cb.addItem(f"{format_size(size_value)} (доступно: {format_pairs(available_amount)})",
                                     (id_size, size_value, stock_amount))

        has_sizes = self.size_cb.count() > 0
        self.size_cb.setEnabled(has_sizes)
        self.amount_sb.setEnabled(has_sizes)
        self.add_btn.setEnabled(has_sizes)
        if has_sizes:
            self.update_amount_limit()
        else:
            self.available_l.setText("Нет размеров, доступных для заказа: товар закончился на складе "
                                     "или все оставшиеся пары уже добавлены в заказ.")

    def update_amount_limit(self):
        size_data = self.size_cb.currentData()
        if size_data is None:
            return
        id_size, size_value, stock_amount = size_data
        available_amount = self.get_available_amount(id_size, stock_amount)
        # Ограничение счетчика не дает указать больше пар, чем есть в наличии
        self.amount_sb.setMaximum(available_amount)
        self.available_l.setText(f"Размер {format_size(size_value)}: можно заказать от 1 до "
                                 f"{format_pairs(available_amount)}.")

    def add_to_order(self):
        size_data = self.size_cb.currentData()
        if size_data is None:
            QMessageBox.warning(self, "Размер не выбран",
                                "Выберите размер в списке «Доступные размеры», затем нажмите «Добавить в заказ».")
            return
        id_size, size_value, stock_amount = size_data
        amount = self.amount_sb.value()
        available_amount = self.get_available_amount(id_size, stock_amount)
        if amount < 1 or amount > available_amount:
            QMessageBox.warning(self, "Неверное количество",
                                f"Для размера {format_size(size_value)} можно заказать от 1 до "
                                f"{format_pairs(available_amount)}. Измените количество и повторите попытку.")
            return

        self.cart.add_item(OrderItem(self.product.id, self.product.name, id_size, format_size(size_value),
                                     amount, self.product.price_with_discount, stock_amount))
        QMessageBox.information(self, "Товар добавлен в заказ",
                                f"В заказ добавлено: «{self.product.name}», размер {format_size(size_value)}, "
                                f"{format_pairs(amount)}.\n"
                                f"Всего в заказе: {format_pairs(self.cart.get_pairs_count())} на сумму "
                                f"{format_price(self.cart.get_total_sum())}.\n\n"
                                "Можно добавить другой размер, вернуться в каталог за другими товарами "
                                "или нажать «Перейти к заказу», чтобы подтвердить заказ.")
        self.fill_sizes()
        self.amount_sb.setValue(1)

    def open_order_form(self):
        if self.cart.is_empty():
            QMessageBox.information(self, "Заказ пуст",
                                    "В заказе пока нет товаров.\nВыберите размер и количество пар "
                                    "и нажмите «Добавить в заказ».")
            return
        self.going_to_order = True
        self.catalog.open_order_form()
        self.close()

    def closeEvent(self, event):
        # Закрытие формы крестиком или кнопкой «Назад» возвращает пользователя в каталог
        if not self.going_to_order:
            self.catalog.return_to_catalog()
        super().closeEvent(event)
