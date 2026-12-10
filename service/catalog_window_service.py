from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QMessageBox

from data.cart import Cart
from service.app_config import COMPANY_NAME, FONT_FAMILY, MAIN_COLOR, LOW_STOCK_COLOR, ACCENT_COLOR
from service.db_service import DBService
from service.price_service import get_amount_text, is_low_stock
from service.window_helper import setup_window, format_price, format_pairs
from view.catalog_window_ui import Ui_CatalogWindow

SORT_PRICE_ASC = 1
SORT_PRICE_DESC = 2


class CatalogWindowService(QWidget, Ui_CatalogWindow):
    """Главная форма: каталог моделей обуви с поиском, фильтром по категории и сортировкой по цене."""
    def __init__(self, user):
        super().__init__()
        self.setupUi(self)
        setup_window(self, "Каталог обуви", user)
        self.company_l.setText(f"{COMPANY_NAME} - каталог обуви")
        self.user = user
        self.cart = Cart()
        self.exit_confirmed = False
        self.child_window = None

        self.fill_categories()
        self.products_list = DBService().get_products_info() or []
        self.apply_filters()

        # Поиск, фильтр и сортировка срабатывают сразу при изменении, без отдельной кнопки
        self.search_le.textChanged.connect(lambda: self.apply_filters())
        self.category_cb.currentIndexChanged.connect(lambda: self.apply_filters())
        self.sort_cb.currentIndexChanged.connect(lambda: self.apply_filters())
        # Список заказов клиентов доступен только менеджеру и администратору
        self.orders_btn.setVisible(user.can_manage_orders())
        self.orders_btn.clicked.connect(lambda: self.open_orders_window())
        self.order_btn.clicked.connect(lambda: self.open_order_form())
        self.back_btn.clicked.connect(lambda: self.go_back())

    def fill_categories(self):
        # У первого элемента нет id категории - он отключает фильтр
        self.category_cb.addItem("Все категории", None)
        for id_category, name in DBService().get_categories():
            self.category_cb.addItem(name, id_category)

    def get_available_amount(self, product):
        """Пары, доступные для заказа: остаток на складе минус пары, уже добавленные в текущий заказ."""
        return product.total_amount - self.cart.get_reserved_amount(product.id)

    def apply_filters(self):
        """Совместно применяет фильтр по категории и поиск, затем выбранную сортировку."""
        products = list(self.products_list)

        id_category = self.category_cb.currentData()
        if id_category is not None:
            products = [product for product in products if product.id_category == id_category]

        # Каждое слово запроса должно встречаться в наименовании или описании товара
        search_words = self.search_le.text().lower().split()
        if search_words:
            products = [product for product in products
                        if all(word in f"{product.name} {product.description or ''}".lower()
                               for word in search_words)]

        if self.sort_cb.currentIndex() == SORT_PRICE_ASC:
            products.sort(key=lambda product: product.price_with_discount)
        elif self.sort_cb.currentIndex() == SORT_PRICE_DESC:
            products.sort(key=lambda product: product.price_with_discount, reverse=True)

        self.count_l.setText(f"Показано товаров: {len(products)} из {len(self.products_list)}")
        self.display_products(products)
        self.update_order_button()

    def update_order_button(self):
        if self.cart.is_empty():
            self.order_btn.setText("Заказ (пусто)")
        else:
            self.order_btn.setText(f"Заказ ({format_pairs(self.cart.get_pairs_count())}, "
                                   f"{format_price(self.cart.get_total_sum())})")

    def make_font(self, size, bold=False):
        font = QFont(FONT_FAMILY, size)
        font.setBold(bold)
        return font

    def display_products(self, products_list):
        self.scrollWidget.deleteLater()
        self.scrollWidget = QWidget()
        self.products_layout = QVBoxLayout()
        self.products_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scrollWidget.setLayout(self.products_layout)

        if not products_list:
            empty_l = QLabel("Товары не найдены.\nИзмените строку поиска или выберите «Все категории».")
            empty_l.setFont(self.make_font(12))
            empty_l.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.products_layout.addWidget(empty_l)

        for product in products_list:
            self.products_layout.addWidget(self.create_product_card(product))

        # Виджет помещается в scrollArea уже заполненным, чтобы строки не сжимались
        self.scrollArea.setWidget(self.scrollWidget)

    def create_product_card(self, product):
        """Карточка товара по макету: фото | производство, наименование, категория, количество, состав | цена."""
        available_amount = self.get_available_amount(product)
        card = QFrame()
        card.setObjectName("product_card")
        background = LOW_STOCK_COLOR if is_low_stock(available_amount) else MAIN_COLOR
        card.setStyleSheet(f"#product_card {{background-color: {background}; border: 1px solid black}}"
                           "QLabel {background: transparent}")
        card.setCursor(Qt.CursorShape.PointingHandCursor)
        card.setToolTip("Нажмите, чтобы открыть товар и добавить его в заказ")
        # Клики по меткам внутри карточки передаются карточке, поэтому товар открывается при нажатии в любом месте
        card.mousePressEvent = lambda event, id_product=product.id: self.open_product_form(id_product)
        card_layout = QHBoxLayout()
        card.setLayout(card_layout)

        photo_l = QLabel()
        photo_l.setFixedSize(150, 110)
        photo_l.setAlignment(Qt.AlignmentFlag.AlignCenter)
        photo_l.setPixmap(product.photo.scaled(photo_l.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                               Qt.TransformationMode.SmoothTransformation))
        card_layout.addWidget(photo_l)

        info_layout = QVBoxLayout()
        title_l = QLabel(f"{product.producer_name} | {product.name}")
        title_l.setFont(self.make_font(14, True))
        title_l.setWordWrap(True)
        title_l.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        info_layout.addWidget(title_l)

        category_l = QLabel(f"Категория: {product.category_name}")
        category_l.setFont(self.make_font(12))
        info_layout.addWidget(category_l)

        amount_l = QLabel(f"Количество: {get_amount_text(available_amount)}")
        amount_l.setFont(self.make_font(12))
        info_layout.addWidget(amount_l)

        composition_l = QLabel(f"Состав: {product.composition or 'не указан'}")
        composition_l.setFont(self.make_font(10))
        composition_l.setWordWrap(True)
        info_layout.addWidget(composition_l)
        card_layout.addLayout(info_layout, 1)

        if product.discount_percent > 0:
            # Под итоговой ценой показывается исходная цена и размер скидки.
            # На подсвеченной карточке акцентный цвет плохо читается, поэтому скидка выводится черным
            discount_color = "#000000" if is_low_stock(available_amount) else ACCENT_COLOR
            price_text = (f"<span style='font-size:20pt'>{format_price(product.price_with_discount)}</span><br>"
                          f"<s>{format_price(product.price)}</s> "
                          f"<span style='color:{discount_color}'>−{product.discount_percent}%</span>")
        else:
            price_text = f"<span style='font-size:20pt'>{format_price(product.price_with_discount)}</span>"
        price_l = QLabel(price_text)
        price_l.setFont(self.make_font(12))
        price_l.setFixedWidth(160)
        price_l.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(price_l)
        return card

    def open_product_form(self, id_product):
        from service.product_form_service import ProductFormService
        form = ProductFormService(self, id_product)
        # Если товар не загрузился из БД, пользователь уже получил сообщение и остается в каталоге
        if form.product is None:
            form.deleteLater()
            return
        self.child_window = form
        form.show()
        self.hide()

    def open_order_form(self):
        if self.cart.is_empty():
            QMessageBox.information(self, "Заказ пуст",
                                    "В заказе пока нет товаров.\nНажмите на товар в каталоге, выберите размер "
                                    "и количество пар и нажмите «Добавить в заказ».")
            return
        from service.order_form_service import OrderFormService
        self.child_window = OrderFormService(self)
        self.child_window.show()
        self.hide()

    def open_orders_window(self):
        from service.orders_window_service import OrdersWindowService
        self.child_window = OrdersWindowService(self)
        self.child_window.show()
        self.hide()

    def return_from_orders(self):
        """Возврат из списка заказов: остатки могли измениться, поэтому товары загружаются из БД заново."""
        self.reload_products()
        self.show()

    def return_to_catalog(self):
        """Возврат из формы товара или заказа: количество пересчитывается с учетом текущего заказа."""
        self.apply_filters()
        self.show()

    def reload_products(self):
        """Повторно загружает товары из БД (после оформления заказа остатки изменились)."""
        self.products_list = DBService().get_products_info() or []
        self.apply_filters()

    def confirm_losing_order(self, action_text):
        if self.cart.is_empty():
            return True
        answer = QMessageBox.question(self, "Заказ не подтвержден",
                                      f"В заказе {format_pairs(self.cart.get_pairs_count())} на сумму "
                                      f"{format_price(self.cart.get_total_sum())}, но заказ не подтвержден.\n"
                                      f"{action_text} заказ будет удален без возможности восстановления.\n\n"
                                      "Продолжить?",
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        return answer == QMessageBox.StandardButton.Yes

    def go_back(self):
        """Выход из системы и возврат к окну авторизации."""
        if not self.confirm_losing_order("При выходе из системы"):
            return
        self.exit_confirmed = True
        from service.auth_window_service import AuthWindowService
        self.window = AuthWindowService()
        self.window.show()
        self.close()

    def closeEvent(self, event):
        if not self.exit_confirmed and not self.confirm_losing_order("При закрытии приложения"):
            event.ignore()
            return
        super().closeEvent(event)
