import os
import sys
import glob
import shutil
import subprocess
from datetime import datetime
from sqlalchemy.engine.url import make_url
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QLabel,
    QPushButton, QListWidget, QMessageBox, QFileDialog
)
from config import DATABASE_URL
from database import engine

if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

CARPETA_COPIAS = os.path.join(BASE_DIR, "copias_seguridad")


def _buscar_binario_pg(nombre_exe: str) -> str | None:
    en_path = shutil.which(nombre_exe)
    if en_path:
        return en_path

    rutas = sorted(
        glob.glob(rf"C:\Program Files\PostgreSQL\*\bin\{nombre_exe}"),
        reverse=True
    )
    return rutas[0] if rutas else None


class CopiasView(QWidget):
    def __init__(self, status_callback=None):
        super().__init__()
        self.status_callback = status_callback
        os.makedirs(CARPETA_COPIAS, exist_ok=True)
        self._construir_interfaz()
        self.recargar_lista()

    def _construir_interfaz(self):
        layout = QVBoxLayout(self)

        lbl_banner = QLabel("Copias de Seguridad (PostgreSQL)")
        lbl_banner.setStyleSheet(
            "background-color: #4a4563; color: white; font-weight: bold; "
            "padding: 6px 12px; font-size: 13px;"
        )
        layout.addWidget(lbl_banner)

        # Bloque de acciones principales
        grp_acciones = QGroupBox("Acciones")
        barra = QHBoxLayout(grp_acciones)

        btn_crear = QPushButton("Crear copia de seguridad ahora")
        btn_crear.setMinimumHeight(40)
        btn_crear.setStyleSheet(
            "background-color: #1f3b5c; color: white; font-weight: bold; padding: 0 16px;"
        )
        btn_crear.clicked.connect(self.crear_copia)

        btn_restaurar = QPushButton("Restaurar copia seleccionada")
        btn_restaurar.setMinimumHeight(40)
        btn_restaurar.setStyleSheet(
            "background-color: #7a2e2e; color: white; font-weight: bold; padding: 0 16px;"
        )
        btn_restaurar.clicked.connect(self.restaurar_copia)

        btn_abrir = QPushButton("Abrir carpeta de copias")
        btn_abrir.setMinimumHeight(40)
        btn_abrir.clicked.connect(lambda: os.startfile(CARPETA_COPIAS))

        barra.addWidget(btn_crear)
        barra.addWidget(btn_restaurar)
        barra.addWidget(btn_abrir)
        barra.addStretch()
        layout.addWidget(grp_acciones)

        # Lista de copias existentes
        grp_lista = QGroupBox(f"Copias guardadas en: {CARPETA_COPIAS}")
        layout_lista = QVBoxLayout(grp_lista)
        self.lista_archivos = QListWidget()
        layout_lista.addWidget(self.lista_archivos)
        layout.addWidget(grp_lista, stretch=1)

    def _notificar(self, mensaje: str):
        if self.status_callback:
            self.status_callback(mensaje)

    def recargar_lista(self):
        self.lista_archivos.clear()
        os.makedirs(CARPETA_COPIAS, exist_ok=True)
        archivos = sorted(
            [f for f in os.listdir(CARPETA_COPIAS) if f.endswith(".sql")],
            reverse=True
        )
        for nombre in archivos:
            ruta = os.path.join(CARPETA_COPIAS, nombre)
            kb = os.path.getsize(ruta) / 1024
            self.lista_archivos.addItem(f"{nombre}   ({kb:.1f} KB)")

    def _datos_conexion(self):
        url = make_url(DATABASE_URL)
        env = os.environ.copy()
        env["PGPASSWORD"] = url.password or ""
        return url, env

    def crear_copia(self):
        pg_dump = _buscar_binario_pg("pg_dump.exe")
        if not pg_dump:
            QMessageBox.warning(
                self, "pg_dump no encontrado",
                "No se encontró pg_dump.exe en C:\\Program Files\\PostgreSQL."
            )
            return

        url, env = self._datos_conexion()
        marca_tiempo = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        nombre_archivo = f"backup_{url.database}_{marca_tiempo}.sql"
        ruta_destino = os.path.join(CARPETA_COPIAS, nombre_archivo)

        comando = [
            pg_dump,
            "-h", url.host or "localhost",
            "-p", str(url.port or 5432),
            "-U", url.username or "postgres",
            "--clean",
            "--if-exists",
            "--no-owner",
            "--no-privileges",
            "-f", ruta_destino,
            url.database,
        ]

        res = subprocess.run(
            comando, env=env, capture_output=True, text=True,
            creationflags=subprocess.CREATE_NO_WINDOW
        )

        if res.returncode == 0:
            self.recargar_lista()
            self._notificar(f"Copia creada correctamente: {nombre_archivo}")
            QMessageBox.information(
                self, "Copia completada",
                f"Copia de seguridad guardada en:\n{ruta_destino}"
            )
        else:
            QMessageBox.critical(self, "Error al crear copia", res.stderr or "Error desconocido")

    def restaurar_copia(self):
        psql = _buscar_binario_pg("psql.exe")
        if not psql:
            QMessageBox.warning(
                self, "psql no encontrado",
                "No se encontró psql.exe en C:\\Program Files\\PostgreSQL."
            )
            return

        item = self.lista_archivos.currentItem()
        if item:
            nombre = item.text().split("   (")[0]
            ruta_sql = os.path.join(CARPETA_COPIAS, nombre)
        else:
            ruta_sql, _ = QFileDialog.getOpenFileName(
                self, "Seleccionar archivo de copia (.sql)", CARPETA_COPIAS, "Archivos SQL (*.sql)"
            )
            if not ruta_sql:
                return

        resp = QMessageBox.warning(
            self, "Confirmar restauración",
            f"¿Seguro que quieres restaurar la base de datos desde:\n{os.path.basename(ruta_sql)}?\n\n"
            "Los datos actuales serán reemplazados por los de esa copia.",
            QMessageBox.Yes | QMessageBox.No
        )
        if resp != QMessageBox.Yes:
            return

        # Liberar conexiones abiertas de la app para evitar bloqueos al restaurar
        engine.dispose()

        url, env = self._datos_conexion()
        comando = [
            psql,
            "-h", url.host or "localhost",
            "-p", str(url.port or 5432),
            "-U", url.username or "postgres",
            "-d", url.database,
            "-f", ruta_sql,
        ]

        res = subprocess.run(
            comando, env=env, capture_output=True, text=True,
            creationflags=subprocess.CREATE_NO_WINDOW
        )

        if res.returncode == 0:
            self._notificar("Base de datos restaurada correctamente")
            QMessageBox.information(
                self, "Restauración completada",
                "La base de datos se ha restaurado correctamente.\n"
                "Cambia de pestaña o reinicia el programa para ver los datos actualizados."
            )
        else:
            QMessageBox.critical(self, "Error al restaurar", res.stderr or "Error desconocido")


MAX_COPIAS_AUTOMATICAS = 30


def crear_copia_automatica() -> tuple[bool, str]:
    """Crea una copia de la base de datos sin mostrar ventanas.

    Devuelve (ok, mensaje). Conserva solo las últimas MAX_COPIAS_AUTOMATICAS
    copias automáticas (archivos auto_*.sql) para no llenar el disco.
    """
    os.makedirs(CARPETA_COPIAS, exist_ok=True)
    pg_dump = _buscar_binario_pg("pg_dump.exe")
    if not pg_dump:
        return False, "No se encontró pg_dump.exe en C:\\Program Files\\PostgreSQL."

    url = make_url(DATABASE_URL)
    env = os.environ.copy()
    env["PGPASSWORD"] = url.password or ""

    marca_tiempo = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    nombre_archivo = f"auto_{url.database}_{marca_tiempo}.sql"
    ruta_destino = os.path.join(CARPETA_COPIAS, nombre_archivo)

    comando = [
        pg_dump,
        "-h", url.host or "localhost",
        "-p", str(url.port or 5432),
        "-U", url.username or "postgres",
        "--clean",
        "--if-exists",
        "--no-owner",
        "--no-privileges",
        "-f", ruta_destino,
        url.database,
    ]
    res = subprocess.run(
        comando, env=env, capture_output=True, text=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
    )
    if res.returncode != 0:
        return False, res.stderr or "Error desconocido al crear la copia automática."

    # Limpieza: conservar solo las más recientes
    automaticas = sorted(
        [f for f in os.listdir(CARPETA_COPIAS) if f.startswith("auto_") and f.endswith(".sql")],
        reverse=True
    )
    for antigua in automaticas[MAX_COPIAS_AUTOMATICAS:]:
        try:
            os.remove(os.path.join(CARPETA_COPIAS, antigua))
        except OSError:
            pass

    return True, nombre_archivo
