import os
from datetime import date

import pymysql
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QMessageBox

from data.order import Order
from data.order_item import OrderItem
from data.product import Product
from data.user import User
from service.app_config import DB_HOST, DB_USER, DB_PASSWORD, DB_NAME, PHOTO_DIR, PLACEHOLDER_PHOTO
from service.price_service import get_previous_month_period, get_discount_percent, calculate_price_with_discount
from service.window_helper import format_size


class DBService:
    def __init__(self):
        self.conn = None
        try:
            self.conn = pymysql.connect(host=DB_HOST, user=DB_USER, password=DB_PASSWORD, database=DB_NAME)
        except Exception as e:
            QMessageBox.critical(None, "Ошибка подключения к БД",
                                 f"Не удалось подключиться к базе данных «{DB_NAME}».\n"
                                 f"Проверьте, что Open Server Panel и модуль MySQL запущены, "
                                 f"и повторите действие.\n\nОшибка: {e}")

    def get_user_by_login(self, login):
        """Возвращает пользователя по логину, none - если логин не найден, False - если произошла ошибка."""
        if not self.conn:
            return False
        try:
            with self.conn.cursor() as cur:
                cur.execute("""select u.id_user, u.last_name, u.first_name, u.patronymic, u.login, r.name
                            from users u
                            join roles r on r.id_role = u.id_role
                            where u.login = %s""", (login,))
                row = cur.fetchone()
                return User(*row) if row else None
        except Exception as e:
            QMessageBox.critical(None, "Ошибка получения данных", f"Не удалось проверить логин.\nОшибка: {e}")
            return False

    def get_categories(self):
        """Возвращает список (id, название) всех категорий для фильтра."""
        if not self.conn:
            return []
        try:
            with self.conn.cursor() as cur:
                cur.execute("select id_category, name from categories order by name")
                return list(cur.fetchall())
        except Exception as e:
            QMessageBox.critical(None, "Ошибка получения данных", f"Не удалось загрузить категории.\nОшибка: {e}")
            return []

    def get_ordered_product_ids(self, date_from, date_to):
        """Возвращает множество id товаров, которые заказывали в указанный период."""
        with self.conn.cursor() as cur:
            cur.execute("""select distinct oi.id_product from order_items oi
                        join orders o on o.id_order = oi.id_order
                        where o.date_order between %s and %s""", (date_from, date_to))
            return {row[0] for row in cur.fetchall()}

    def get_products_info(self, calc_date=None, id_product=None):
        """Возвращает список товаров с количеством пар по всем размерам и ценой со скидкой.
        Если указан id_product, в списке будет только этот товар."""
        if not self.conn:
            return None
        calc_date = calc_date or date.today()
        try:
            date_from, date_to = get_previous_month_period(calc_date)
            ordered_ids = self.get_ordered_product_ids(date_from, date_to)

            with self.conn.cursor() as cur:
                cur.execute("""select p.id_product, p.name, p.id_category, c.name, pr.name, p.composition,
                            p.description, p.price, p.photo, coalesce(sum(ps.amount), 0) from products p
                            join categories c on c.id_category = p.id_category
                            join producers pr on pr.id_producer = p.id_producer
                            left join product_sizes ps on ps.id_product = p.id_product
                            where %s is null or p.id_product = %s
                            group by p.id_product
                            order by p.id_product""", (id_product, id_product))
                result = cur.fetchall()

            if not result:
                if id_product is None:
                    QMessageBox.information(None, "Каталог товаров", "В базе данных пока нет товаров.")
                else:
                    QMessageBox.warning(None, "Товар не найден",
                                        "Выбранный товар не найден в базе данных. Возможно, он был удален.\n"
                                        "Вернитесь в каталог и выберите другой товар.")
                return []

            products_list = []
            for (id_product, name, id_category, category, producer, composition, description, price, photo,
                 total_amount) in result:
                photo_path = os.path.join(PHOTO_DIR, photo) if photo else ""
                if not photo or not os.path.isfile(photo_path):
                    photo_path = PLACEHOLDER_PHOTO
                discount_percent = get_discount_percent(id_product in ordered_ids)
                products_list.append(Product(id_product, name, id_category, category, producer, composition,
                                             description, price, QPixmap(photo_path), int(total_amount),
                                             discount_percent, calculate_price_with_discount(price, discount_percent)))
            return products_list
        except Exception as e:
            QMessageBox.critical(None, "Ошибка получения данных", f"Не удалось загрузить товары.\nОшибка: {e}")
            return None

    def get_product_sizes(self, id_product):
        """Возвращает размерный ряд модели: список (id размера, размер, остаток пар)."""
        if not self.conn:
            return None
        try:
            with self.conn.cursor() as cur:
                cur.execute("""select s.id_size, s.size_value, ps.amount from product_sizes ps
                            join sizes s on s.id_size = ps.id_size
                            where ps.id_product = %s
                            order by s.size_value""", (id_product,))
                return list(cur.fetchall())
        except Exception as e:
            QMessageBox.critical(None, "Ошибка получения данных",
                                 f"Не удалось загрузить размеры товара.\nОшибка: {e}")
            return None

    def create_order(self, id_user, items, date_order=None):
        """Сохраняет заказ и уменьшает остатки по размерам. Возвращает номер заказа или none.
        Все изменения выполняются в одной транзакции: при ошибке заказ не сохраняется совсем."""
        if not self.conn:
            return None
        try:
            with self.conn.cursor() as cur:
                cur.execute("insert into orders (date_order, id_user) values (%s, %s)",
                            (date_order or date.today(), id_user))
                id_order = cur.lastrowid
                for item in items:
                    # Условие amount >= %s не дает списать больше, чем осталось (например, если
                    # пока формировался заказ, эти пары успел заказать другой пользователь)
                    cur.execute("""update product_sizes set amount = amount - %s
                                where id_product = %s and id_size = %s and amount >= %s""",
                                (item.amount, item.id_product, item.id_size, item.amount))
                    if cur.rowcount == 0:
                        self.conn.rollback()
                        QMessageBox.warning(None, "Недостаточно товара",
                                            f"Товара «{item.product_name}» размера {item.size_text} осталось "
                                            f"меньше, чем {item.amount} пар.\nЗаказ не оформлен. Удалите эту "
                                            f"позицию из заказа или уменьшите количество и подтвердите заказ снова.")
                        return None
                    cur.execute("""insert into order_items (id_order, id_product, id_size, amount, price)
                                values (%s, %s, %s, %s, %s)""",
                                (id_order, item.id_product, item.id_size, item.amount, item.price))
            self.conn.commit()
            return id_order
        except Exception as e:
            self.conn.rollback()
            QMessageBox.critical(None, "Ошибка сохранения заказа",
                                 f"Заказ не был оформлен, остатки товаров не изменились.\n"
                                 f"Повторите попытку позже.\nОшибка: {e}")
            return None

    def get_orders(self):
        """Возвращает список заказов (новые сверху) с ФИО клиента, количеством пар и суммой."""
        if not self.conn:
            return None
        try:
            with self.conn.cursor() as cur:
                cur.execute("""select o.id_order, o.date_order, o.id_user,
                            concat_ws(' ', u.last_name, u.first_name, u.patronymic),
                            coalesce(sum(oi.amount), 0), coalesce(sum(oi.amount * oi.price), 0)
                            from orders o
                            join users u on u.id_user = o.id_user
                            left join order_items oi on oi.id_order = o.id_order
                            group by o.id_order
                            order by o.date_order desc, o.id_order desc""")
                return [Order(id_order, date_order, id_user, client_name, int(pairs_count), total_sum)
                        for id_order, date_order, id_user, client_name, pairs_count, total_sum in cur.fetchall()]
        except Exception as e:
            QMessageBox.critical(None, "Ошибка получения данных", f"Не удалось загрузить список заказов.\nОшибка: {e}")
            return None

    def get_order(self, id_order):
        """Возвращает заказ по номеру, none - если заказ не найден или произошла ошибка."""
        orders = self.get_orders()
        if orders is None:
            return None
        order = next((order for order in orders if order.id == id_order), None)
        if order is None:
            QMessageBox.warning(None, "Заказ не найден",
                                f"Заказ № {id_order} не найден в базе данных. Возможно, он уже удален.\n"
                                "Список заказов будет обновлен.")
        return order

    def get_order_items(self, id_order):
        """Возвращает позиции заказа: модель, производство, размер, количество и цену за единицу."""
        if not self.conn:
            return None
        try:
            with self.conn.cursor() as cur:
                cur.execute("""select oi.id_order_item, oi.id_product, p.name, pr.name, oi.id_size, s.size_value,
                            oi.amount, oi.price
                            from order_items oi
                            join products p on p.id_product = oi.id_product
                            join producers pr on pr.id_producer = p.id_producer
                            join sizes s on s.id_size = oi.id_size
                            where oi.id_order = %s
                            order by oi.id_order_item""", (id_order,))
                return [OrderItem(id_product, name, id_size, format_size(size_value), amount, price,
                                  producer_name=producer, id_order_item=id_order_item)
                        for id_order_item, id_product, name, producer, id_size, size_value, amount, price
                        in cur.fetchall()]
        except Exception as e:
            QMessageBox.critical(None, "Ошибка получения данных", f"Не удалось загрузить состав заказа.\nОшибка: {e}")
            return None

    def get_clients(self):
        """Возвращает список (id, ФИО, логин) пользователей, на которых можно оформить заказ."""
        if not self.conn:
            return None
        try:
            with self.conn.cursor() as cur:
                cur.execute("""select id_user, concat_ws(' ', last_name, first_name, patronymic), login from users
                            order by last_name, first_name, patronymic""")
                return list(cur.fetchall())
        except Exception as e:
            QMessageBox.critical(None, "Ошибка получения данных", f"Не удалось загрузить список клиентов.\nОшибка: {e}")
            return None

    def update_order(self, id_order, date_order, removed_items):
        """Сохраняет новую дату заказа и удаляет выбранные позиции, возвращая их пары на склад."""
        if not self.conn:
            return False
        try:
            with self.conn.cursor() as cur:
                cur.execute("update orders set date_order = %s where id_order = %s", (date_order, id_order))
                for item in removed_items:
                    cur.execute("delete from order_items where id_order_item = %s and id_order = %s",
                                (item.id_order_item, id_order))
                    # Остаток увеличивается, только если позиция действительно была удалена,
                    # иначе при повторном сохранении пары вернулись бы на склад дважды
                    if cur.rowcount:
                        cur.execute("""update product_sizes set amount = amount + %s
                                    where id_product = %s and id_size = %s""",
                                    (item.amount, item.id_product, item.id_size))
            self.conn.commit()
            return True
        except Exception as e:
            self.conn.rollback()
            QMessageBox.critical(None, "Ошибка сохранения заказа",
                                 f"Изменения заказа № {id_order} не сохранены, заказ остался прежним.\n"
                                 f"Повторите попытку позже.\nОшибка: {e}")
            return False

    def delete_order(self, id_order):
        """Удаляет заказ вместе с позициями и возвращает заказанные пары на склад."""
        if not self.conn:
            return False
        try:
            with self.conn.cursor() as cur:
                # Пары суммируются заранее: в multi-table update MySQL строка остатка
                # обновляется только один раз, даже если в заказе несколько позиций этого размера
                cur.execute("""update product_sizes ps
                            join (select id_product, id_size, sum(amount) as amount from order_items
                                  where id_order = %s group by id_product, id_size) oi
                              on oi.id_product = ps.id_product and oi.id_size = ps.id_size
                            set ps.amount = ps.amount + oi.amount""", (id_order,))
                cur.execute("delete from orders where id_order = %s", (id_order,))
                if cur.rowcount == 0:
                    self.conn.rollback()
                    QMessageBox.warning(None, "Заказ не найден",
                                        f"Заказ № {id_order} не найден в базе данных. Возможно, он уже удален.\n"
                                        "Список заказов будет обновлен.")
                    return False
            self.conn.commit()
            return True
        except Exception as e:
            self.conn.rollback()
            QMessageBox.critical(None, "Ошибка удаления заказа",
                                 f"Заказ № {id_order} не удален, данные не изменились.\n"
                                 f"Повторите попытку позже.\nОшибка: {e}")
            return False
