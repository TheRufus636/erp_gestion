import os
import sys
from sqlalchemy import text
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QToolBar, QStackedWidget, QLabel, QPushButton, QStatusBar,
    QSizePolicy, QLineEdit, QTextEdit, QComboBox, QDateEdit,
    QTableWidget, QMessageBox
)
from PySide6.QtGui import QAction, QActionGroup, QPixmap, QIcon
from PySide6.QtCore import Qt, QSettings

from config import EMPRESA
from database import engine, Base
from themes import TEMA_CLARO, TEMA_OSCURO
from buscador_dialog import abrir_buscador_para_vista
from clientes_view import ClientesView
from presupuestos_view import PresupuestosView
from valoraciones_view import ValoracionesView
from facturas_venta_view import FacturasVentaView
from proveedores_view import ProveedoresView
from albaranes_compra_view import AlbaranesCompraView
from facturas_compra_view import FacturasCompraView
from copias_view import CopiasView, crear_copia_automatica

if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def probar_conexion() -> tuple[bool, str]:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True, "Conectado correctamente a PostgreSQL (erp_gestion)"
    except Exception as e:
        return False, f"Error de conexión a PostgreSQL: {e}"


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("RP Revestimientos - Gestión de Empresa")
        self.resize(1320, 780)

        self.settings = QSettings("RPRevestimientos", "GestionEmpresa")
        self.tema_actual = self.settings.value("tema", "claro")

        self.status = QStatusBar()
        self.setStatusBar(self.status)

        # --- BARRA SUPERIOR CON LOGO Y MÓDULOS ---
        toolbar = QToolBar("Módulos")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        self._agregar_logo_toolbar(toolbar)

        self.paginas = QStackedWidget()
        modulos = [
            ("Clientes", ClientesView(status_callback=self.status.showMessage)),
            ("Presupuestos", PresupuestosView(status_callback=self.status.showMessage)),
            ("Valoraciones", ValoracionesView(status_callback=self.status.showMessage)),
            ("Facturas Venta", FacturasVentaView(status_callback=self.status.showMessage)),
            ("Proveedores", ProveedoresView(status_callback=self.status.showMessage)),
            ("Albaranes Compra", AlbaranesCompraView(status_callback=self.status.showMessage)),
            ("Facturas Compra", FacturasCompraView(status_callback=self.status.showMessage)),
            ("Copias", CopiasView(status_callback=self.status.showMessage)),
        ]

        # Grupo exclusivo para marcar siempre la pestaña activa
        self.grupo_modulos = QActionGroup(self)
        self.grupo_modulos.setExclusive(True)
        self.acciones_modulos = []

        for idx, (nombre, vista) in enumerate(modulos):
            accion = QAction(nombre, self)
            accion.setCheckable(True)
            accion.triggered.connect(lambda checked, i=idx: self._cambiar_modulo(i))
            self.grupo_modulos.addAction(accion)
            self.acciones_modulos.append(accion)
            toolbar.addAction(accion)
            self.paginas.addWidget(vista)

        self.acciones_modulos[0].setChecked(True)

        # Espaciador + Botón de cambio de tema a la derecha
        espaciador = QWidget()
        espaciador.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        espaciador.setStyleSheet("background: transparent;")
        toolbar.addWidget(espaciador)

        self.btn_tema = QPushButton()
        self.btn_tema.setCursor(Qt.PointingHandCursor)
        self.btn_tema.clicked.connect(self.alternar_tema)
        toolbar.addWidget(self.btn_tema)

        # --- BARRA INFERIOR CRUD ---
        barra_inferior = QHBoxLayout()
        self.botones_crud = {}
        acciones_crud = [
            ("Anterior", "anterior"),
            ("Siguiente", "siguiente"),
            ("Nuevo", "nuevo"),
            ("Guardar", "guardar"),
            ("Borrar", "borrar"),
            ("Buscar", "buscar"),
            ("Imprimir", "imprimir"),
        ]
        for texto, metodo in acciones_crud:
            btn = QPushButton(texto)
            btn.setMinimumHeight(34)
            btn.clicked.connect(lambda checked, m=metodo: self._ejecutar_en_vista(m))
            barra_inferior.addWidget(btn)
            self.botones_crud[metodo] = btn
        barra_inferior.addStretch()

        contenedor = QWidget()
        layout = QVBoxLayout(contenedor)
        layout.addWidget(self.paginas, stretch=1)
        layout.addLayout(barra_inferior)
        self.setCentralWidget(contenedor)

        # Preparar estilos de todas las vistas, aplicar tema y guardar estado inicial
        self._preparar_widgets_para_temas()
        self.aplicar_tema(self.tema_actual)
        self._registrar_estado_todas_las_vistas()
        self._actualizar_botones_crud()

        ok, mensaje = probar_conexion()
        self.status.showMessage(mensaje)
        if not ok:
            self.status.setStyleSheet("color: #EF4444; font-weight: bold;")

    def _agregar_logo_toolbar(self, toolbar: QToolBar):
        nombre_logo = EMPRESA.get("logo", "logo.png")
        ruta_logo = nombre_logo if os.path.isabs(nombre_logo) else os.path.join(BASE_DIR, nombre_logo)
        if not os.path.exists(ruta_logo):
            return

        pixmap = QPixmap(ruta_logo)
        if pixmap.isNull():
            return

        lbl_logo = QLabel()
        lbl_logo.setPixmap(pixmap.scaledToHeight(30, Qt.SmoothTransformation))
        lbl_logo.setStyleSheet(
            "background-color: #FFFFFF; border-radius: 6px; padding: 3px 8px; "
            "margin-right: 10px; border: 1px solid #CBD5E1;"
        )
        toolbar.addWidget(lbl_logo)

    def _preparar_widgets_para_temas(self):
        for lbl in self.paginas.findChildren(QLabel):
            if "#4a4563" in lbl.styleSheet():
                lbl.setProperty("tipo", "banner")
                lbl.setStyleSheet("")

        for edit in self.paginas.findChildren(QLineEdit):
            estilo = edit.styleSheet()
            if "#1f3b5c" in estilo or "#e8eef7" in estilo:
                edit.setProperty("tipo", "total")
                edit.setStyleSheet("")
            elif edit.isReadOnly():
                edit.setStyleSheet("")

    def aplicar_tema(self, tema: str):
        self.tema_actual = tema
        app = QApplication.instance()

        if tema == "oscuro":
            app.setStyleSheet(TEMA_OSCURO)
            self.btn_tema.setText("☀️ Modo Claro")
        else:
            app.setStyleSheet(TEMA_CLARO)
            self.btn_tema.setText("🌙 Modo Oscuro")

        for w in self.paginas.findChildren(QWidget):
            if w.property("tipo"):
                w.style().unpolish(w)
                w.style().polish(w)

        self.settings.setValue("tema", tema)

    def alternar_tema(self):
        nuevo = "claro" if self.tema_actual == "oscuro" else "oscuro"
        self.aplicar_tema(nuevo)

    # --- DETECCIÓN AUTOMÁTICA DE CAMBIOS SIN GUARDAR ---

    def _capturar_estado(self, vista: QWidget) -> tuple:
        if vista.__class__.__name__ == "CopiasView":
            return ()
        datos = []
        for w in vista.findChildren(QLineEdit):
            datos.append(("LE", w.text()))
        for w in vista.findChildren(QTextEdit):
            datos.append(("TE", w.toPlainText()))
        for w in vista.findChildren(QComboBox):
            datos.append(("CB", w.currentText()))
        for w in vista.findChildren(QDateEdit):
            datos.append(("DE", w.date().toString("yyyy-MM-dd")))
        for t in vista.findChildren(QTableWidget):
            filas = tuple(
                tuple((t.item(r, c).text() if t.item(r, c) else "") for c in range(t.columnCount()))
                for r in range(t.rowCount())
            )
            datos.append(("TB", filas))
        return tuple(datos)

    def _registrar_estado(self, vista: QWidget):
        vista._snapshot_guardado = self._capturar_estado(vista)

    def _registrar_estado_todas_las_vistas(self):
        for i in range(self.paginas.count()):
            self._registrar_estado(self.paginas.widget(i))

    def _tiene_cambios_sin_guardar(self, vista: QWidget) -> bool:
        snapshot = getattr(vista, "_snapshot_guardado", None)
        if snapshot is None:
            return False
        return self._capturar_estado(vista) != snapshot

    def _confirmar_cambios_pendientes(self) -> bool:
        """Devuelve True si se puede continuar, False si el usuario cancela."""
        vista = self.paginas.currentWidget()
        if not self._tiene_cambios_sin_guardar(vista):
            return True

        msg = QMessageBox(self)
        msg.setIcon(QMessageBox.Warning)
        msg.setWindowTitle("Cambios sin guardar")
        msg.setText("Hay cambios sin guardar en esta ficha.")
        msg.setInformativeText("¿Qué quieres hacer antes de continuar?")
        btn_guardar = msg.addButton("Guardar", QMessageBox.AcceptRole)
        btn_descartar = msg.addButton("Descartar", QMessageBox.DestructiveRole)
        btn_cancelar = msg.addButton("Cancelar", QMessageBox.RejectRole)
        msg.setDefaultButton(btn_guardar)
        msg.exec()

        pulsado = msg.clickedButton()
        if pulsado == btn_cancelar:
            return False
        if pulsado == btn_guardar and hasattr(vista, "guardar"):
            vista.guardar()
            self._registrar_estado(vista)
        return True

    # --- NAVEGACIÓN Y ACCIONES ---

    def _actualizar_botones_crud(self):
        vista = self.paginas.currentWidget()
        clase = vista.__class__.__name__

        es_copias = (clase == "CopiasView")
        puede_imprimir = clase in ("PresupuestosView", "ValoracionesView", "FacturasVentaView")

        for metodo, btn in self.botones_crud.items():
            if es_copias:
                btn.setVisible(False)
            elif metodo == "imprimir":
                btn.setVisible(puede_imprimir)
            else:
                btn.setVisible(True)

    def _cambiar_modulo(self, indice: int):
        indice_anterior = self.paginas.currentIndex()
        if indice == indice_anterior:
            self.acciones_modulos[indice].setChecked(True)
            return

        if not self._confirmar_cambios_pendientes():
            # Restaurar el indicador en la pestaña que sigue abierta
            self.acciones_modulos[indice_anterior].setChecked(True)
            return

        self.paginas.setCurrentIndex(indice)
        self.acciones_modulos[indice].setChecked(True)
        vista = self.paginas.currentWidget()

        if hasattr(vista, "recargar_lista"):
            vista.recargar_lista()
            if getattr(vista, "lista_ids", None) and getattr(vista, "indice_actual", -1) >= 0:
                idx = min(vista.indice_actual, len(vista.lista_ids) - 1)
                vista.cargar_por_indice(idx)
            elif hasattr(vista, "nuevo") and not getattr(vista, "lista_ids", None):
                vista.nuevo()

        self._registrar_estado(vista)
        self._actualizar_botones_crud()

    def _ejecutar_en_vista(self, nombre_metodo: str):
        vista_actual = self.paginas.currentWidget()

        if nombre_metodo == "buscar":
            if not self._confirmar_cambios_pendientes():
                return
            reg_id = abrir_buscador_para_vista(self, vista_actual)
            if reg_id is not None and hasattr(vista_actual, "recargar_lista"):
                vista_actual.recargar_lista()
                if reg_id in vista_actual.lista_ids:
                    vista_actual.cargar_por_indice(vista_actual.lista_ids.index(reg_id))
                    self._registrar_estado(vista_actual)
            return

        if nombre_metodo in ("anterior", "siguiente", "nuevo"):
            if not self._confirmar_cambios_pendientes():
                return

        if hasattr(vista_actual, nombre_metodo):
            getattr(vista_actual, nombre_metodo)()
            if nombre_metodo in ("anterior", "siguiente", "nuevo", "guardar", "borrar"):
                self._registrar_estado(vista_actual)

    def closeEvent(self, event):
        if not self._confirmar_cambios_pendientes():
            event.ignore()
            return

        # Copia de seguridad automática antes de cerrar
        ok, mensaje = crear_copia_automatica()
        if not ok:
            QMessageBox.warning(
                self, "Copia automática no creada",
                "No se pudo crear la copia de seguridad al cerrar:\n\n" + mensaje
            )
        event.accept()


def crear_tablas_si_faltan() -> tuple[bool, str]:
    """Crea las tablas que no existan. No modifica ni borra datos existentes."""
    try:
        Base.metadata.create_all(engine)
        return True, ""
    except Exception as e:
        return False, f"No se pudieron crear las tablas de la base de datos: {e}"


if __name__ == "__main__":
    # Que Windows agrupe la ventana con el icono de la aplicación en la barra de tareas
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("RPRevestimientos.GestionEmpresa")
    except Exception:
        pass

    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    # Icono de ventana y barra de tareas: el logo de la empresa
    ruta_logo_icono = os.path.join(BASE_DIR, "icono.png")  # cuadrado, para que no se deforme
    if os.path.exists(ruta_logo_icono):
        app.setWindowIcon(QIcon(ruta_logo_icono))

    ok_tablas, error_tablas = crear_tablas_si_faltan()
    if not ok_tablas:
        QMessageBox.critical(None, "Error de base de datos", error_tablas)
        sys.exit(1)

    ventana = MainWindow()
    ventana.show()
    sys.exit(app.exec())