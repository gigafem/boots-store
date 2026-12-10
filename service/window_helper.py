from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon, QPixmap

from service.app_config import APP_NAME, ICON_PATH


def setup_window(window, title, user=None):
    """Заголовок окна с названием приложения, иконка, логотип и ФИО пользователя в правом верхнем углу."""
    window.setWindowTitle(f"{APP_NAME} - {title}")
    window.setWindowIcon(QIcon(ICON_PATH))
    # Логотип масштабируется с сохранением пропорций, чтобы не искажать изображение
    logo_size = window.logo_l.minimumSize()
    window.logo_l.setPixmap(QPixmap(ICON_PATH).scaled(logo_size.height(), logo_size.height(),
                                                      Qt.AspectRatioMode.KeepAspectRatio,
                                                      Qt.TransformationMode.SmoothTransformation))
    if user is not None:
        window.user_name_l.setText(user.get_full_name())


def format_price(value):
    return f"{value:.2f} ₽"


def format_date(value):
    return value.strftime("%d.%m.%Y")


def format_size(value):
    # Размеры хранятся как DECIMAL: 37.0 выводится как «37», а 37.5 - как «37.5»
    return f"{float(value):g}"


def format_pairs(count):
    """Число пар с правильным окончанием: 1 пара, 3 пары, 5 пар, 21 пара."""
    if count % 10 == 1 and count % 100 != 11:
        word = "пара"
    elif 2 <= count % 10 <= 4 and not 12 <= count % 100 <= 14:
        word = "пары"
    else:
        word = "пар"
    return f"{count} {word}"
