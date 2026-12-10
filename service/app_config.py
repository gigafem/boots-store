# Название компании заказчика входит в название приложения и заголовки окон
COMPANY_NAME = "ООО «Обувь»"
APP_NAME = f"{COMPANY_NAME} - оформление заказа обуви"

DB_HOST = "127.0.1.30"
DB_USER = "root"
DB_PASSWORD = ""
DB_NAME = "boots_order"

MAIN_COLOR = "#FFFFFF"
SECONDARY_COLOR = "#D2F6E7"
ACCENT_COLOR = "#70B2AF"
LOW_STOCK_COLOR = "#ff8080"
FONT_FAMILY = "Calibri"

PHOTO_DIR = "data"
PLACEHOLDER_PHOTO = "data/picture.png"
ICON_PATH = "data/Icon.png"

# Общий стиль приложения по руководству по стилю: шрифт Calibri, основной, дополнительный и акцентный цвета
STYLE_SHEET = f"""
QWidget {{background-color: {MAIN_COLOR}; color: #000000; font-family: {FONT_FAMILY};}}
#header_frame {{background-color: {SECONDARY_COLOR};}}
#header_frame QLabel {{background: transparent;}}
QPushButton {{background-color: {ACCENT_COLOR}; border: None; border-radius: 4px; padding: 6px 14px;}}
QPushButton:hover {{background-color: {SECONDARY_COLOR};}}
QPushButton:disabled {{background-color: #DDDDDD; color: #808080;}}
QLineEdit, QComboBox {{border: 1px solid {ACCENT_COLOR}; border-radius: 4px; padding: 4px;}}
QHeaderView::section {{background-color: {SECONDARY_COLOR}; padding: 4px; border: 1px solid {ACCENT_COLOR};}}
QGroupBox {{border: 1px solid {ACCENT_COLOR}; border-radius: 4px; margin-top: 12px; padding-top: 8px;}}
QGroupBox::title {{subcontrol-origin: margin; left: 10px;}}
"""
