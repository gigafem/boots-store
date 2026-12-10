from PyQt6.QtWidgets import QWidget, QMessageBox, QTableWidgetItem, QHeaderView

from service.app_config import COMPANY_NAME
from service.db_service import DBService
from service.window_helper import setup_window, format_price, format_pairs, format_date
from view.orders_window_ui import Ui_OrdersWindow


class OrdersWindowService(QWidget, Ui_OrdersWindow):
    """Список заказов клиентов для менеджера и администратора: просмотр состава, добавление и удаление."""
    def __init__(self, catalog):
        super().__init__()
        self.setupUi(self)
        setup_window(self, "Заказы клиентов", catalog.user)
        self.company_l.setText(f"{COMPANY_NAME} - заказы клиентов")
        self.catalog = catalog
        self.user = catalog.user
        self.child_window = None
        self.orders_list = []

        if self.user.is_admin():
            self.open_btn.setText("Состав и редактирование")
            self.hint_l.setText("Чтобы посмотреть или изменить заказ, дважды щелкните по строке или выделите ее "
                                "и нажмите «Состав и редактирование».")

        header = self.orders_tw.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.orders_tw.verticalHeader().setVisible(False)
        self.load_orders()

        self.orders_tw.cellDoubleClicked.connect(lambda: self.open_order())
        self.open_btn.clicked.connect(lambda: self.open_order())
        self.add_btn.clicked.connect(lambda: self.add_order())
        self.delete_btn.clicked.connect(lambda: self.delete_order())
        self.back_btn.clicked.connect(lambda: self.close())

    def load_orders(self):
        self.orders_list = DBService().get_orders() or []
        self.orders_tw.setRowCount(len(self.orders_list))
        for row, order in enumerate(self.orders_list):
            values = [str(order.id), format_date(order.date_order), order.client_name,
                      format_pairs(order.pairs_count), format_price(order.total_sum)]
            for column, value in enumerate(values):
                self.orders_tw.setItem(row, column, QTableWidgetItem(value))
        self.count_l.setText(f"Всего заказов: {len(self.orders_list)}")
        has_orders = bool(self.orders_list)
        self.open_btn.setEnabled(has_orders)
        self.delete_btn.setEnabled(has_orders)

    def get_selected_order(self, action_text):
        row = self.orders_tw.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Заказ не выбран",
                                f"Выделите в таблице строку с заказом, который нужно {action_text}, "
                                "и повторите действие.")
            return None
        return self.orders_list[row]

    def open_order(self):
        order = self.get_selected_order("открыть")
        if order is None:
            return
        from service.order_details_service import OrderDetailsService
        form = OrderDetailsService(self, order.id)
        # Если заказ не загрузился, сообщение уже показано, а список обновляется
        if form.order is None:
            form.deleteLater()
            self.load_orders()
            return
        self.child_window = form
        form.show()
        self.hide()

    def add_order(self):
        from service.new_order_service import NewOrderService
        form = NewOrderService(self)
        if not form.is_loaded:
            form.deleteLater()
            return
        self.child_window = form
        form.show()
        self.hide()

    def delete_order(self):
        order = self.get_selected_order("удалить")
        if order is None:
            return
        answer = QMessageBox.question(self, "Удаление заказа",
                                      f"Удалить заказ № {order.id} от {format_date(order.date_order)}, "
                                      f"клиент: {order.client_name} ({format_pairs(order.pairs_count)} на сумму "
                                      f"{format_price(order.total_sum)})?\n\n"
                                      "Заказанные пары вернутся на склад. Восстановить заказ будет нельзя.",
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        if DBService().delete_order(order.id):
            QMessageBox.information(self, "Заказ удален",
                                    f"Заказ № {order.id} удален, количество товаров на складе обновлено.")
        self.load_orders()

    def return_to_orders(self):
        """Возврат из формы заказа: список загружается из БД заново, чтобы показать изменения."""
        self.load_orders()
        self.show()

    def closeEvent(self, event):
        self.catalog.return_from_orders()
        super().closeEvent(event)
