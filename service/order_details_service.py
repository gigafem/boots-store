from PyQt6.QtCore import QDate
from PyQt6.QtWidgets import QWidget, QMessageBox, QTableWidgetItem, QHeaderView

from service.app_config import COMPANY_NAME
from service.db_service import DBService
from service.window_helper import setup_window, format_price, format_pairs, format_date
from view.order_details_ui import Ui_OrderDetailsForm


class OrderDetailsService(QWidget, Ui_OrderDetailsForm):
    """Состав заказа. Менеджер только просматривает его, администратор может изменить дату и удалить позиции."""
    def __init__(self, orders_window, id_order):
        super().__init__()
        self.setupUi(self)
        self.orders_window = orders_window
        self.can_edit = orders_window.user.is_admin()
        title = "Редактирование заказа" if self.can_edit else "Состав заказа"
        setup_window(self, title, orders_window.user)
        self.company_l.setText(f"{COMPANY_NAME} - {title.lower()}")
        self.removed_items = []
        self.saved = False

        db = DBService()
        self.order = db.get_order(id_order)
        self.items = db.get_order_items(id_order) if self.order else None
        if self.order is None or self.items is None:
            self.order = None
            return

        self.info_l.setText(f"Заказ № {self.order.id}, клиент: {self.order.client_name}")
        # Граница задается до даты заказа, иначе QDateEdit незаметно изменил бы дату, оказавшуюся за границей
        self.date_de.setMaximumDate(max(QDate.currentDate(), QDate(self.order.date_order)))
        self.date_de.setDate(QDate(self.order.date_order))
        self.date_de.setReadOnly(not self.can_edit)
        self.remove_btn.setVisible(self.can_edit)
        self.save_btn.setVisible(self.can_edit)
        if self.can_edit:
            self.date_hint_l.setText("Дата не может быть позже сегодняшней.")
            self.hint_l.setText("Измените дату заказа или удалите лишние позиции (выделите строку и нажмите "
                                "«Удалить позицию»), затем нажмите «Сохранить изменения». "
                                "Пары из удаленных позиций вернутся на склад.")
        else:
            self.hint_l.setText("Состав заказа доступен только для просмотра. "
                                "Изменять заказы может только администратор.")

        header = self.items_tw.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setMinimumSectionSize(120)
        self.items_tw.verticalHeader().setVisible(False)
        self.fill_table()

        self.remove_btn.clicked.connect(lambda: self.remove_item())
        self.save_btn.clicked.connect(lambda: self.save_changes())
        self.back_btn.clicked.connect(lambda: self.close())

    def fill_table(self):
        self.items_tw.setRowCount(len(self.items))
        for row, item in enumerate(self.items):
            values = [f"{item.product_name} ({item.producer_name})", item.size_text, format_pairs(item.amount),
                      format_price(item.price), format_price(item.get_sum())]
            for column, value in enumerate(values):
                self.items_tw.setItem(row, column, QTableWidgetItem(value))
        total_sum = sum(item.get_sum() for item in self.items)
        pairs_count = sum(item.amount for item in self.items)
        self.total_l.setText(f"Итоговая сумма по заказу: {format_price(total_sum)} ({format_pairs(pairs_count)})")

    def get_new_date(self):
        return self.date_de.date().toPyDate()

    def has_changes(self):
        return bool(self.removed_items) or self.get_new_date() != self.order.date_order

    def remove_item(self):
        row = self.items_tw.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Позиция не выбрана",
                                "Выделите в таблице строку с товаром, который нужно удалить из заказа, "
                                "и нажмите «Удалить позицию».")
            return
        if len(self.items) == 1:
            QMessageBox.warning(self, "Удаление невозможно",
                                "В заказе должна остаться хотя бы одна позиция.\n"
                                "Чтобы удалить заказ целиком, вернитесь к списку заказов, выделите заказ "
                                "и нажмите «Удалить заказ».")
            return
        item = self.items[row]
        answer = QMessageBox.question(self, "Удаление позиции",
                                      f"Удалить из заказа «{item.product_name}», размер {item.size_text}, "
                                      f"{format_pairs(item.amount)}?\n"
                                      "Позиция будет удалена из заказа после нажатия «Сохранить изменения».",
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.removed_items.append(self.items.pop(row))
        self.fill_table()

    def save_changes(self):
        if not self.has_changes():
            QMessageBox.information(self, "Нет изменений",
                                    "Дата заказа и состав заказа не изменились, сохранять нечего.")
            return
        changes = []
        if self.get_new_date() != self.order.date_order:
            changes.append(f"дата заказа: {format_date(self.order.date_order)} → {format_date(self.get_new_date())}")
        if self.removed_items:
            changes.append(f"удаляемых позиций: {len(self.removed_items)} "
                           f"({format_pairs(sum(item.amount for item in self.removed_items))} вернутся на склад)")
        answer = QMessageBox.question(self, "Сохранение изменений",
                                      f"Сохранить изменения заказа № {self.order.id}?\n- " + "\n- ".join(changes),
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        if not DBService().update_order(self.order.id, self.get_new_date(), self.removed_items):
            return
        self.saved = True
        QMessageBox.information(self, "Заказ изменен", f"Изменения заказа № {self.order.id} сохранены.")
        self.close()

    def closeEvent(self, event):
        if self.can_edit and not self.saved and self.has_changes():
            answer = QMessageBox.question(self, "Изменения не сохранены",
                                          "Изменения заказа не сохранены и будут потеряны.\n"
                                          "Вернуться к списку заказов без сохранения?",
                                          QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                          QMessageBox.StandardButton.No)
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        self.orders_window.return_to_orders()
        super().closeEvent(event)
