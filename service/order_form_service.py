from PyQt6.QtWidgets import QWidget, QMessageBox, QTableWidgetItem, QSpinBox, QHeaderView

from service.app_config import COMPANY_NAME
from service.db_service import DBService
from service.window_helper import setup_window, format_price, format_pairs
from view.order_form_ui import Ui_OrderForm

COLUMN_AMOUNT = 3
COLUMN_SUM = 4


class OrderFormService(QWidget, Ui_OrderForm):
    """Просмотр сформированного заказа: изменение количества, удаление позиций, подтверждение или отказ."""
    def __init__(self, catalog):
        super().__init__()
        self.setupUi(self)
        setup_window(self, "Оформление заказа", catalog.user)
        self.company_l.setText(f"{COMPANY_NAME} - оформление заказа")
        self.catalog = catalog
        self.cart = catalog.cart

        header = self.items_tw.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setMinimumSectionSize(120)
        self.items_tw.verticalHeader().setVisible(False)
        self.fill_table()

        self.remove_btn.clicked.connect(lambda: self.remove_item())
        self.cancel_btn.clicked.connect(lambda: self.cancel_order())
        self.confirm_btn.clicked.connect(lambda: self.confirm_order())
        self.back_btn.clicked.connect(lambda: self.close())

    def fill_table(self):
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
        is_empty = self.cart.is_empty()
        self.total_l.setText(f"Итого: {format_pairs(self.cart.get_pairs_count())} на сумму "
                             f"{format_price(self.cart.get_total_sum())}")
        self.remove_btn.setEnabled(not is_empty)
        self.cancel_btn.setEnabled(not is_empty)
        self.confirm_btn.setEnabled(not is_empty)

    def change_amount(self, item, value):
        # Пересчитываются только сумма строки и итог: таблица не перестраивается, пока пользователь меняет значение
        item.amount = value
        row = self.cart.items.index(item)
        self.items_tw.item(row, COLUMN_SUM).setText(format_price(item.get_sum()))
        self.update_total()

    def remove_item(self):
        row = self.items_tw.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Позиция не выбрана",
                                "Выделите в таблице строку с товаром, который нужно удалить, "
                                "и нажмите «Удалить позицию».")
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
        self.fill_table()

    def cancel_order(self):
        answer = QMessageBox.question(self, "Отказ от заказа",
                                      f"Все позиции заказа ({format_pairs(self.cart.get_pairs_count())} на сумму "
                                      f"{format_price(self.cart.get_total_sum())}) будут удалены.\n"
                                      "Это действие нельзя отменить. Отказаться от заказа?",
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.cart.clear()
        QMessageBox.information(self, "Заказ отменен", "Заказ отменен, все позиции удалены.\n"
                                                       "Вы можете сформировать новый заказ в каталоге.")
        self.close()

    def confirm_order(self):
        if self.cart.is_empty():
            QMessageBox.warning(self, "Заказ пуст", "В заказе нет товаров. Вернитесь в каталог и добавьте товары.")
            return
        total_text = f"{format_pairs(self.cart.get_pairs_count())} на сумму {format_price(self.cart.get_total_sum())}"
        answer = QMessageBox.question(self, "Подтверждение заказа",
                                      f"Подтвердить заказ: {total_text}?\n"
                                      "После подтверждения заказ будет оформлен и изменить его будет нельзя.",
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return

        id_order = DBService().create_order(self.catalog.user.id, self.cart.items)
        if id_order is None:
            return
        self.cart.clear()
        QMessageBox.information(self, "Заказ оформлен",
                                f"Заказ № {id_order} успешно оформлен: {total_text}.\n"
                                "Дата заказа сохранена, количество товаров в каталоге обновлено.")
        # Остатки по размерам изменились, поэтому каталог загружается из БД заново
        self.catalog.reload_products()
        self.close()

    def closeEvent(self, event):
        self.catalog.return_to_catalog()
        super().closeEvent(event)
