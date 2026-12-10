from PyQt6.QtCore import QRegularExpression
from PyQt6.QtGui import QRegularExpressionValidator
from PyQt6.QtWidgets import QWidget, QMessageBox

from service.app_config import COMPANY_NAME
from service.db_service import DBService
from service.window_helper import setup_window
from view.auth_window_ui import Ui_AuthWindow

LOGIN_HINT = "Пароль не требуется"


class AuthWindowService(QWidget, Ui_AuthWindow):
    """Вход в систему только по логину из списка пользователей."""
    def __init__(self):
        super().__init__()
        self.setupUi(self)
        setup_window(self, "Авторизация")
        self.company_l.setText(f"{COMPANY_NAME}\nВход в систему")

        # Валидатор не дает ввести символы, которых не бывает в логинах (кириллицу, пробелы и т.п.)
        self.login_le.setValidator(QRegularExpressionValidator(QRegularExpression(r"[A-Za-z0-9._-]*")))
        self.login_le.inputRejected.connect(lambda: self.show_login_hint(
            "Недопустимый символ: логин вводится только латинскими буквами, цифрами и знаками «.», «_», «-». "
            "Проверьте раскладку клавиатуры.", True))
        self.login_le.textEdited.connect(lambda: self.show_login_hint(LOGIN_HINT, False))
        self.login_le.returnPressed.connect(lambda: self.login())
        self.login_btn.clicked.connect(lambda: self.login())
        self.exit_btn.clicked.connect(lambda: self.close())

    def show_login_hint(self, text, is_error):
        self.hint_l.setText(text)
        self.hint_l.setStyleSheet("color: #CC0000" if is_error else "")

    def login(self):
        login = self.login_le.text().strip()
        if not login:
            QMessageBox.warning(self, "Ошибка авторизации",
                                "Поле «Логин» не заполнено.\nВведите логин из списка пользователей системы "
                                "и нажмите «Войти».")
            self.login_le.setFocus()
            return

        user = DBService().get_user_by_login(login)
        # False - ошибка БД, сообщение о ней уже показано
        if user is False:
            return
        if user is None:
            QMessageBox.warning(self, "Ошибка авторизации",
                                f"Пользователь с логином «{login}» не найден.\n"
                                "Проверьте правильность ввода логина и повторите попытку. "
                                "Если логин забыт, обратитесь к администратору.")
            self.login_le.selectAll()
            self.login_le.setFocus()
            return

        from service.catalog_window_service import CatalogWindowService
        self.window = CatalogWindowService(user)
        self.window.show()
        self.close()
