import sys
from PyQt6.QtCore import Qt, QTranslator, QLibraryInfo
from PyQt6.QtWidgets import QApplication
from service.app_config import STYLE_SHEET
from service.auth_window_service import AuthWindowService

app = QApplication(sys.argv)
app.styleHints().setColorScheme(Qt.ColorScheme.Light)
app.setStyleSheet(STYLE_SHEET)

translator = QTranslator()
if translator.load("qtbase_ru", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
    app.installTranslator(translator)

window = AuthWindowService()
window.show()
sys.exit(app.exec())
