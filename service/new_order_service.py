from PyQt6.QtCore import QDate
from PyQt6.QtWidgets import QWidget, QMessageBox, QTableWidgetItem, QSpinBox, QHeaderView

from data.cart import Cart
from service.app_config import COMPANY_NAME
from service.db_service import DBService
from service.window_helper import setup_window, format_price, format_pairs, format_date
from view.new_order_ui import Ui_NewOrderForm

COLUMN_AMOUNT = 3
COLUMN_SUM = 4


class NewOrderService(QWidget, Ui_NewOrderForm):
    """Добавление заказа менеджером или администратором: выбор клиента и товаров из каталога с поиском."""
    def __init__(self, orders_window):
        super().__init__()
        self.setupUi(self)
        setup_window(self, "Новый заказ", orders_window.user)
        self.company_l.setText(f"{COMPANY_NAME} - новый заказ")
        self.orders_window = orders_window
        self.user = orders_window.user
        self.cart = Cart()
        self.child_window = None
        self.saved = False

        db = DBService()
        clients = db.get_clients()
        self.products_list = db.get_products_info()
        self.is_loaded = clients is not None and self.products_list is not None
        if not self.is_loaded:
            return

        # У первого элемента нет id: так видно, что клиент еще не выбран
        self.client_cb.addItem("Выберите клиента", None)
        for id_user, full_name, login in clients:
            self.client_cb.addItem(f"{full_name} ({login})", id_user)
        self.date_de.setMaximumDate(QDate.currentDate())
        self.date_de.setDate(QDate.currentDate())
        self.date_de.setToolTip("Дата заказа не может быть позже сегодняшней")

        for table in (self.products_tw, self.items_tw):
            header = table.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
            header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
            header.setMinimumSectionSize(100)
            table.verticalHeader().setVisible(False)
        self.products_tw.setToolTip("Дважды щелкните по товару, чтобы выбрать размер и количество пар")
        self.fill_products()
        self.fill_items()

        self.search_le.textChanged.connect(lambda: self.fill_products())
        self.products_tw.cellDoubleClicked.connect(lambda: self.select_product())
        self.select_btn.clicked.connect(lambda: self.select_product())
        self.remove_btn.clicked.connect(lambda: self.remove_item())
        self.save_btn.clicked.connect(lambda: self.save_order())
        self.back_btn.clicked.connect(lambda: self.close())

    def fill_products(self):
        """Каталог для выбора товара: поиск по наименованию срабатывает сразу при вводе."""
        search_text = self.search_le.text().strip().lower()
        self.shown_products = [product for product in self.products_list if search_text in product.name.lower()]
        self.products_tw.setRowCount(len(self.shown_products))
        for row, product in enumerate(self.shown_products):
            available_amount = product.total_amount - self.cart.get_reserved_amount(product.id)
            values = [product.name, product.producer_name, format_price(product.price_with_discount),
                      format_pairs(available_amount)]
            for column, value in enumerate(values):
                self.products_tw.setItem(row, column, QTableWidgetItem(value))
        self.products_count_l.setText(f"Найдено товаров: {len(self.shown_products)} из {len(self.products_list)}")
        self.select_btn.setEnabled(bool(self.shown_products))

    def fill_items(self):
        self.items_tw.setRowCount(len(self.cart.items))
        for row, item in enumerate(self.cart.items):
            self.items_tw.setItem(row, 0, QTableWidgetItem(item.product_name))
            self.items_tw.setItem(row, 1, QTableWidgetItem(item.size_text))
            self.items_tw.setItem(row, 2, QTableWidgetItem(format_price(item.price)))
            # Счетчик ограничен остатком размера, поэтому ввести недопустимое количество нельзя
            amount_sb = QSpinBox()
            amount_sb.setRange(1, item.stock_amount)
            amount_sb.setValue(item.amount)
            amount_sb.setToolTip(f"Можно заказать от 1 до {format_pairs(item.stock_amount)}")
            amount_sb.valueChanged.connect(lambda value, order_item=item: self.change_amount(order_item, value))
            self.items_tw.setCellWidget(row, COLUMN_AMOUNT, amount_sb)
            self.items_tw.setItem(row, COLUMN_SUM, QTableWidgetItem(format_price(item.get_sum())))
        self.update_total()

    def update_total(self):
        self.total_l.setText(f"Итого: {format_pairs(self.cart.get_pairs_count())} на сумму "
                             f"{format_price(self.cart.get_total_sum())}")
        self.remove_btn.setEnabled(not self.cart.is_empty())
        self.save_btn.setEnabled(not self.cart.is_empty())

    def change_amount(self, item, value):
        item.amount = value
        row = self.cart.items.index(item)
        self.items_tw.item(row, COLUMN_SUM).setText(format_price(item.get_sum()))
        self.update_total()
        # Доступное количество в каталоге зависит от количества пар в заказе
        self.fill_products()

    def select_product(self):
        row = self.products_tw.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Товар не выбран",
                                "Выделите товар в таблице «Каталог товаров» и нажмите «Выбрать товар» "
                                "или дважды щелкните по нему.")
            return
        from service.product_form_service import ProductFormService
        form = ProductFormService(self, self.shown_products[row].id)
        if form.product is None:
            form.deleteLater()
            return
        self.child_window = form
        form.show()
        self.hide()

    def return_to_catalog(self):
        """Возврат из формы товара: обновляются доступное количество и состав заказа."""
        self.fill_products()
        self.fill_items()
        self.show()

    def open_order_form(self):
        # Состав нового заказа показан в этом же окне, поэтому «Перейти к заказу» просто возвращает сюда
        self.return_to_catalog()

    def remove_item(self):
        row = self.items_tw.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Позиция не выбрана",
                                "Выделите в таблице «Состав нового заказа» строку с товаром, который нужно "
                                "удалить, и нажмите «Удалить позицию».")
            return
        item = self.cart.items[row]
        answer = QMessageBox.question(self, "Удаление позиции",
                                      f"Удалить из заказа «{item.product_name}», размер {item.size_text}, "
                                      f"{format_pairs(item.amount)}?",
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.cart.remove_item(row)
        self.fill_items()
        self.fill_products()

    def save_order(self):
        id_client = self.client_cb.currentData()
        if id_client is None:
            QMessageBox.warning(self, "Клиент не выбран",
                                "Выберите клиента в списке «Клиент», затем нажмите «Оформить заказ».")
            self.client_cb.setFocus()
            return
        if self.cart.is_empty():
            QMessageBox.warning(self, "Заказ пуст",
                                "В заказе нет товаров. Выберите товар в каталоге, укажите размер и количество пар "
                                "и нажмите «Добавить в заказ».")
            return
        date_order = self.date_de.date().toPyDate()
        total_text = f"{format_pairs(self.cart.get_pairs_count())} на сумму {format_price(self.cart.get_total_sum())}"
        answer = QMessageBox.question(self, "Оформление заказа",
                                      f"Оформить заказ от {format_date(date_order)} для клиента "
                                      f"{self.client_cb.currentText()}: {total_text}?",
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        id_order = DBService().create_order(id_client, self.cart.items, date_order)
        if id_order is None:
            return
        self.saved = True
        QMessageBox.information(self, "Заказ оформлен",
                                f"Заказ № {id_order} оформлен: {total_text}.\n"
                                "Количество товаров на складе обновлено.")
        self.close()

    def closeEvent(self, event):
        if not self.saved and not self.cart.is_empty():
            answer = QMessageBox.question(self, "Заказ не оформлен",
                                          f"В новом заказе {format_pairs(self.cart.get_pairs_count())}, "
                                          "но заказ не оформлен.\nВернуться к списку заказов без сохранения? "
                                          "Выбранные позиции будут удалены.",
                                          QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                          QMessageBox.StandardButton.No)
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        self.orders_window.return_to_orders()
        super().closeEvent(event)
