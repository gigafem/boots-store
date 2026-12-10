ROLE_ADMIN = "Администратор"
ROLE_MANAGER = "Менеджер"


class User:
    def __init__(self, id, last_name, first_name, patronymic, login, role_name):
        self.id = id
        self.last_name = last_name
        self.first_name = first_name
        self.patronymic = patronymic
        self.login = login
        self.role_name = role_name

    def get_full_name(self):
        return " ".join(part for part in (self.last_name, self.first_name, self.patronymic) if part)

    def is_admin(self):
        return self.role_name == ROLE_ADMIN

    def can_manage_orders(self):
        return self.role_name in (ROLE_ADMIN, ROLE_MANAGER)
