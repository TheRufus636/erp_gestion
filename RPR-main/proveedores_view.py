from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QGridLayout, QTabWidget,
    QGroupBox, QLabel, QLineEdit, QMessageBox, QInputDialog
)
from sqlalchemy import or_
from database import SessionLocal, Proveedor

ESTILO_RO = "background-color: #252526; color: #d4d4d4; border: 1px solid #444;"


class ProveedoresView(QWidget):
    def __init__(self, status_callback=None):
        super().__init__()
        self.status_callback = status_callback
        self.proveedor_actual_id = None
        self.lista_ids = []
        self.indice_actual = -1

        self._construir_interfaz()
        self.recargar_lista()
        if self.lista_ids:
            self.cargar_por_indice(0)
        else:
            self.nuevo()

    def _construir_interfaz(self):
        layout_principal = QVBoxLayout(self)

        # Banner superior
        self.lbl_banner = QLabel("Proveedor: (Nuevo registro)")
        self.lbl_banner.setStyleSheet(
            "background-color: #4a4563; color: white; font-weight: bold; "
            "padding: 6px 12px; font-size: 13px;"
        )
        layout_principal.addWidget(self.lbl_banner)

        tabs = QTabWidget()
        layout_principal.addWidget(tabs)

        # --- PESTAÑA 1: IDENTIFICACIÓN ---
        tab_ident = QWidget()
        layout_ident = QVBoxLayout(tab_ident)

        # Bloque 1: Datos fiscales
        grp_fiscal = QGroupBox("Datos fiscales")
        grid_fiscal = QGridLayout(grp_fiscal)

        self.txt_codigo = QLineEdit()
        self.txt_codigo.setReadOnly(True)
        self.txt_codigo.setMaximumWidth(100)
        self.txt_codigo.setStyleSheet(ESTILO_RO)

        self.txt_razon_social = QLineEdit()
        self.txt_cif = QLineEdit()
        self.txt_cif.setMaximumWidth(180)
        self.txt_domicilio = QLineEdit()
        self.txt_cp = QLineEdit()
        self.txt_cp.setMaximumWidth(100)
        self.txt_poblacion = QLineEdit()
        self.txt_provincia = QLineEdit()

        grid_fiscal.addWidget(QLabel("Código:"), 0, 0)
        grid_fiscal.addWidget(self.txt_codigo, 0, 1)
        grid_fiscal.addWidget(QLabel("R. Social:"), 0, 2)
        grid_fiscal.addWidget(self.txt_razon_social, 0, 3, 1, 3)
        grid_fiscal.addWidget(QLabel("CIF:"), 0, 6)
        grid_fiscal.addWidget(self.txt_cif, 0, 7)

        grid_fiscal.addWidget(QLabel("Domicilio:"), 1, 0)
        grid_fiscal.addWidget(self.txt_domicilio, 1, 1, 1, 7)

        grid_fiscal.addWidget(QLabel("C. Postal:"), 2, 0)
        grid_fiscal.addWidget(self.txt_cp, 2, 1)
        grid_fiscal.addWidget(QLabel("Población:"), 2, 2)
        grid_fiscal.addWidget(self.txt_poblacion, 2, 3, 1, 2)
        grid_fiscal.addWidget(QLabel("Provincia:"), 2, 5)
        grid_fiscal.addWidget(self.txt_provincia, 2, 6, 1, 2)

        layout_ident.addWidget(grp_fiscal)

        # Bloque 2: Datos de contacto
        grp_contacto = QGroupBox("Datos de contacto")
        grid_contacto = QGridLayout(grp_contacto)

        self.txt_tel1 = QLineEdit()
        self.txt_tel2 = QLineEdit()
        self.txt_fax = QLineEdit()
        self.txt_email = QLineEdit()
        self.txt_web = QLineEdit()
        self.txt_email_docs = QLineEdit()

        grid_contacto.addWidget(QLabel("Teléfono 1:"), 0, 0)
        grid_contacto.addWidget(self.txt_tel1, 0, 1)
        grid_contacto.addWidget(QLabel("Fax:"), 0, 2)
        grid_contacto.addWidget(self.txt_fax, 0, 3)

        grid_contacto.addWidget(QLabel("Teléfono 2:"), 1, 0)
        grid_contacto.addWidget(self.txt_tel2, 1, 1)
        grid_contacto.addWidget(QLabel("Web:"), 1, 2)
        grid_contacto.addWidget(self.txt_web, 1, 3)

        grid_contacto.addWidget(QLabel("Email:"), 2, 0)
        grid_contacto.addWidget(self.txt_email, 2, 1)
        grid_contacto.addWidget(QLabel("Enviar documentos a email:"), 2, 2)
        grid_contacto.addWidget(self.txt_email_docs, 2, 3)

        layout_ident.addWidget(grp_contacto)
        layout_ident.addStretch()

        tabs.addTab(tab_ident, "Identificación")

    def _notificar(self, mensaje: str):
        if self.status_callback:
            self.status_callback(mensaje)

    def recargar_lista(self):
        with SessionLocal() as db:
            filas = db.query(Proveedor.codigo).order_by(Proveedor.codigo.asc()).all()
            self.lista_ids = [f[0] for f in filas]

    def cargar_por_indice(self, indice: int):
        if not self.lista_ids or indice < 0 or indice >= len(self.lista_ids):
            return
        self.indice_actual = indice
        codigo = self.lista_ids[indice]

        with SessionLocal() as db:
            p = db.get(Proveedor, codigo)
            if not p:
                return
            self.proveedor_actual_id = p.codigo
            self.txt_codigo.setText(str(p.codigo))
            self.txt_razon_social.setText(p.razon_social or "")
            self.txt_cif.setText(p.cif or "")
            self.txt_domicilio.setText(p.domicilio or "")
            self.txt_cp.setText(p.codigo_postal or "")
            self.txt_poblacion.setText(p.poblacion or "")
            self.txt_provincia.setText(p.provincia or "")
            self.txt_tel1.setText(p.telefono1 or "")
            self.txt_tel2.setText(p.telefono2 or "")
            self.txt_fax.setText(p.fax or "")
            self.txt_email.setText(p.email or "")
            self.txt_web.setText(p.web or "")
            self.txt_email_docs.setText(p.email_documentos or "")

            self.lbl_banner.setText(f"Proveedor {p.codigo}: {p.razon_social}")
            self._notificar(f"Mostrando proveedor {indice + 1} de {len(self.lista_ids)}")

    # --- ACCIONES CRUD ---

    def anterior(self):
        if self.indice_actual > 0:
            self.cargar_por_indice(self.indice_actual - 1)

    def siguiente(self):
        if self.indice_actual < len(self.lista_ids) - 1:
            self.cargar_por_indice(self.indice_actual + 1)

    def nuevo(self):
        self.proveedor_actual_id = None
        self.txt_codigo.clear()
        for campo in [
            self.txt_razon_social, self.txt_cif, self.txt_domicilio,
            self.txt_cp, self.txt_poblacion, self.txt_provincia,
            self.txt_tel1, self.txt_tel2, self.txt_fax,
            self.txt_email, self.txt_web, self.txt_email_docs
        ]:
            campo.clear()
        self.lbl_banner.setText("Proveedor: (Nuevo registro)")
        self.txt_razon_social.setFocus()
        self._notificar("Rellena los datos y pulsa Guardar para crear el proveedor")

    def guardar(self):
        razon = self.txt_razon_social.text().strip()
        cif = self.txt_cif.text().strip()
        if not razon or not cif:
            QMessageBox.warning(self, "Campos obligatorios", "Debes rellenar al menos R. Social y CIF.")
            return

        with SessionLocal() as db:
            if self.proveedor_actual_id is None:
                p = Proveedor()
                db.add(p)
            else:
                p = db.get(Proveedor, self.proveedor_actual_id)

            p.razon_social = razon
            p.cif = cif
            p.domicilio = self.txt_domicilio.text().strip()
            p.codigo_postal = self.txt_cp.text().strip()
            p.poblacion = self.txt_poblacion.text().strip()
            p.provincia = self.txt_provincia.text().strip()
            p.telefono1 = self.txt_tel1.text().strip()
            p.telefono2 = self.txt_tel2.text().strip()
            p.fax = self.txt_fax.text().strip()
            p.email = self.txt_email.text().strip()
            p.web = self.txt_web.text().strip()
            p.email_documentos = self.txt_email_docs.text().strip()

            db.commit()
            db.refresh(p)
            codigo_guardado = p.codigo

        self.recargar_lista()
        self.cargar_por_indice(self.lista_ids.index(codigo_guardado))
        self._notificar(f"Proveedor {codigo_guardado} guardado correctamente en PostgreSQL")

    def borrar(self):
        if self.proveedor_actual_id is None:
            return
        resp = QMessageBox.question(
            self, "Confirmar borrado",
            f"¿Seguro que quieres borrar el proveedor {self.proveedor_actual_id}?",
            QMessageBox.Yes | QMessageBox.No
        )
        if resp != QMessageBox.Yes:
            return

        with SessionLocal() as db:
            p = db.get(Proveedor, self.proveedor_actual_id)
            if p:
                db.delete(p)
                db.commit()

        self.recargar_lista()
        if self.lista_ids:
            self.cargar_por_indice(min(self.indice_actual, len(self.lista_ids) - 1))
        else:
            self.nuevo()
        self._notificar("Proveedor borrado")

    def buscar(self):
        texto, ok = QInputDialog.getText(self, "Buscar proveedor", "Introduce Razón Social o CIF:")
        if not ok or not texto.strip():
            return

        patron = f"%{texto.strip()}%"
        with SessionLocal() as db:
            encontrado = db.query(Proveedor).filter(
                or_(Proveedor.razon_social.ilike(patron), Proveedor.cif.ilike(patron))
            ).first()

        if encontrado and encontrado.codigo in self.lista_ids:
            self.cargar_por_indice(self.lista_ids.index(encontrado.codigo))
        else:
            QMessageBox.information(self, "Sin resultados", f"No se encontró ningún proveedor con '{texto}'.")