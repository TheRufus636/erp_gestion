from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QTabWidget,
    QGroupBox, QLabel, QLineEdit, QTextEdit, QCheckBox, QComboBox,
    QMessageBox, QInputDialog
)
from sqlalchemy import or_
from database import SessionLocal, Cliente


class ClientesView(QWidget):
    def __init__(self, status_callback=None):
        super().__init__()
        self.status_callback = status_callback
        self.cliente_actual_id = None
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

        # Cabecera visual tipo banner superior
        self.lbl_banner = QLabel("Cliente: (Nuevo registro)")
        self.lbl_banner.setStyleSheet(
            "background-color: #4a4563; color: white; font-weight: bold; "
            "padding: 6px 12px; font-size: 13px;"
        )
        layout_principal.addWidget(self.lbl_banner)

        # Pestañas de la ficha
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
        self.txt_codigo.setStyleSheet("background-color: #252526; color: #d4d4d4; border: 1px solid #444;")

        self.txt_razon_social = QLineEdit()
        self.txt_dni_cif = QLineEdit()
        self.txt_dni_cif.setMaximumWidth(180)
        self.txt_domicilio = QLineEdit()
        self.txt_cp = QLineEdit()
        self.txt_cp.setMaximumWidth(100)
        self.txt_poblacion = QLineEdit()
        self.txt_provincia = QLineEdit()

        grid_fiscal.addWidget(QLabel("Código:"), 0, 0)
        grid_fiscal.addWidget(self.txt_codigo, 0, 1)
        grid_fiscal.addWidget(QLabel("R. Social:"), 0, 2)
        grid_fiscal.addWidget(self.txt_razon_social, 0, 3, 1, 3)
        grid_fiscal.addWidget(QLabel("DNI/CIF:"), 0, 6)
        grid_fiscal.addWidget(self.txt_dni_cif, 0, 7)

        grid_fiscal.addWidget(QLabel("Domicilio:"), 1, 0)
        grid_fiscal.addWidget(self.txt_domicilio, 1, 1, 1, 7)

        grid_fiscal.addWidget(QLabel("C. Postal:"), 2, 0)
        grid_fiscal.addWidget(self.txt_cp, 2, 1)
        grid_fiscal.addWidget(QLabel("Población:"), 2, 2)
        grid_fiscal.addWidget(self.txt_poblacion, 2, 3, 1, 2)
        grid_fiscal.addWidget(QLabel("Provincia:"), 2, 5)
        grid_fiscal.addWidget(self.txt_provincia, 2, 6, 1, 2)

        layout_ident.addWidget(grp_fiscal)

        # Bloque 2: Dirección de envío
        grp_envio = QGroupBox("Dirección de envío")
        layout_envio = QHBoxLayout(grp_envio)

        self.txt_dir_envio = QTextEdit()
        self.txt_dir_envio.setMaximumHeight(85)
        self.chk_envio_distinto = QCheckBox("Esta dirección es distinta del domicilio fiscal")
        self.chk_envio_distinto.toggled.connect(self.txt_dir_envio.setEnabled)
        self.txt_dir_envio.setEnabled(False)

        layout_envio.addWidget(self.txt_dir_envio, stretch=2)
        layout_envio.addWidget(self.chk_envio_distinto, stretch=1)
        layout_ident.addWidget(grp_envio)

        # Bloque 3: Contacto
        grp_contacto = QGroupBox("Contacto")
        grid_contacto = QGridLayout(grp_contacto)

        self.txt_tel1 = QLineEdit()
        self.txt_tel2 = QLineEdit()
        self.txt_fax = QLineEdit()
        self.txt_web = QLineEdit()
        self.txt_email = QLineEdit()
        self.txt_email_docs = QLineEdit()

        grid_contacto.addWidget(QLabel("Teléfono 1:"), 0, 0)
        grid_contacto.addWidget(self.txt_tel1, 0, 1)
        grid_contacto.addWidget(QLabel("Web:"), 0, 2)
        grid_contacto.addWidget(self.txt_web, 0, 3)

        grid_contacto.addWidget(QLabel("Teléfono 2:"), 1, 0)
        grid_contacto.addWidget(self.txt_tel2, 1, 1)
        grid_contacto.addWidget(QLabel("Email:"), 1, 2)
        grid_contacto.addWidget(self.txt_email, 1, 3)

        grid_contacto.addWidget(QLabel("Fax:"), 2, 0)
        grid_contacto.addWidget(self.txt_fax, 2, 1)
        grid_contacto.addWidget(QLabel("Email documentación:"), 2, 2)
        grid_contacto.addWidget(self.txt_email_docs, 2, 3)

        layout_ident.addWidget(grp_contacto)
        layout_ident.addStretch()

        tabs.addTab(tab_ident, "Identificación")

        # --- PESTAÑA 2: DATOS DE COBRO ---
        tab_cobro = QWidget()
        grid_cobro = QGridLayout(tab_cobro)

        self.cmb_forma_cobro = QComboBox()
        self.cmb_forma_cobro.setEditable(True)
        self.cmb_forma_cobro.addItems(["TRANSFERENCIA", "GIRO", "RECIBO DOMICILIADO", "CONTADO", "PAGARÉ"])

        self.cmb_plazo_cobro = QComboBox()
        self.cmb_plazo_cobro.setEditable(True)
        self.cmb_plazo_cobro.addItems(["AL CONTADO", "15 DIAS", "30 DIAS", "60 DIAS", "90 DIAS"])

        grid_cobro.addWidget(QLabel("Forma de cobro por defecto:"), 0, 0)
        grid_cobro.addWidget(self.cmb_forma_cobro, 0, 1)
        grid_cobro.addWidget(QLabel("Plazo de cobro por defecto:"), 1, 0)
        grid_cobro.addWidget(self.cmb_plazo_cobro, 1, 1)
        grid_cobro.setRowStretch(2, 1)
        grid_cobro.setColumnStretch(2, 1)

        tabs.addTab(tab_cobro, "Datos de cobro")

    def _notificar(self, mensaje: str):
        if self.status_callback:
            self.status_callback(mensaje)

    def recargar_lista(self):
        with SessionLocal() as db:
            filas = db.query(Cliente.codigo).order_by(Cliente.codigo.asc()).all()
            self.lista_ids = [f[0] for f in filas]

    def cargar_por_indice(self, indice: int):
        if not self.lista_ids or indice < 0 or indice >= len(self.lista_ids):
            return
        self.indice_actual = indice
        codigo = self.lista_ids[indice]

        with SessionLocal() as db:
            c = db.get(Cliente, codigo)
            if not c:
                return
            self.cliente_actual_id = c.codigo
            self.txt_codigo.setText(str(c.codigo))
            self.txt_razon_social.setText(c.razon_social or "")
            self.txt_dni_cif.setText(c.dni_cif or "")
            self.txt_domicilio.setText(c.domicilio or "")
            self.txt_cp.setText(c.codigo_postal or "")
            self.txt_poblacion.setText(c.poblacion or "")
            self.txt_provincia.setText(c.provincia or "")
            self.chk_envio_distinto.setChecked(bool(c.envio_distinto))
            self.txt_dir_envio.setPlainText(c.direccion_envio or "")
            self.txt_tel1.setText(c.telefono1 or "")
            self.txt_tel2.setText(c.telefono2 or "")
            self.txt_fax.setText(c.fax or "")
            self.txt_web.setText(c.web or "")
            self.txt_email.setText(c.email or "")
            self.txt_email_docs.setText(c.email_documentos or "")
            self.cmb_forma_cobro.setCurrentText(c.forma_cobro_defecto or "TRANSFERENCIA")
            self.cmb_plazo_cobro.setCurrentText(c.plazo_cobro_defecto or "15 DIAS")

            self.lbl_banner.setText(f"Cliente {c.codigo}: {c.razon_social}")
            self._notificar(f"Mostrando cliente {indice + 1} de {len(self.lista_ids)}")

    # --- ACCIONES CONECTADAS A LA BARRA INFERIOR ---

    def anterior(self):
        if self.indice_actual > 0:
            self.cargar_por_indice(self.indice_actual - 1)

    def siguiente(self):
        if self.indice_actual < len(self.lista_ids) - 1:
            self.cargar_por_indice(self.indice_actual + 1)

    def nuevo(self):
        self.cliente_actual_id = None
        self.txt_codigo.clear()
        for campo in [
            self.txt_razon_social, self.txt_dni_cif, self.txt_domicilio,
            self.txt_cp, self.txt_poblacion, self.txt_provincia,
            self.txt_tel1, self.txt_tel2, self.txt_fax,
            self.txt_web, self.txt_email, self.txt_email_docs
        ]:
            campo.clear()
        self.txt_dir_envio.clear()
        self.chk_envio_distinto.setChecked(False)
        self.cmb_forma_cobro.setCurrentText("TRANSFERENCIA")
        self.cmb_plazo_cobro.setCurrentText("15 DIAS")
        self.lbl_banner.setText("Cliente: (Nuevo registro)")
        self.txt_razon_social.setFocus()
        self._notificar("Rellena los datos y pulsa Guardar para crear el cliente")

    def guardar(self):
        razon = self.txt_razon_social.text().strip()
        dni = self.txt_dni_cif.text().strip()
        if not razon or not dni:
            QMessageBox.warning(self, "Campos obligatorios", "Debes rellenar al menos R. Social y DNI/CIF.")
            return

        with SessionLocal() as db:
            if self.cliente_actual_id is None:
                c = Cliente()
                db.add(c)
            else:
                c = db.get(Cliente, self.cliente_actual_id)

            c.razon_social = razon
            c.dni_cif = dni
            c.domicilio = self.txt_domicilio.text().strip()
            c.codigo_postal = self.txt_cp.text().strip()
            c.poblacion = self.txt_poblacion.text().strip()
            c.provincia = self.txt_provincia.text().strip()
            c.envio_distinto = self.chk_envio_distinto.isChecked()
            c.direccion_envio = self.txt_dir_envio.toPlainText().strip()
            c.telefono1 = self.txt_tel1.text().strip()
            c.telefono2 = self.txt_tel2.text().strip()
            c.fax = self.txt_fax.text().strip()
            c.web = self.txt_web.text().strip()
            c.email = self.txt_email.text().strip()
            c.email_documentos = self.txt_email_docs.text().strip()
            c.forma_cobro_defecto = self.cmb_forma_cobro.currentText().strip()
            c.plazo_cobro_defecto = self.cmb_plazo_cobro.currentText().strip()

            db.commit()
            db.refresh(c)
            codigo_guardado = c.codigo

        self.recargar_lista()
        nuevo_indice = self.lista_ids.index(codigo_guardado)
        self.cargar_por_indice(nuevo_indice)
        self._notificar(f"Cliente {codigo_guardado} guardado correctamente en PostgreSQL")

    def borrar(self):
        if self.cliente_actual_id is None:
            return
        resp = QMessageBox.question(
            self, "Confirmar borrado",
            f"¿Seguro que quieres borrar el cliente {self.cliente_actual_id}?",
            QMessageBox.Yes | QMessageBox.No
        )
        if resp != QMessageBox.Yes:
            return

        with SessionLocal() as db:
            c = db.get(Cliente, self.cliente_actual_id)
            if c:
                db.delete(c)
                db.commit()

        self.recargar_lista()
        if self.lista_ids:
            self.cargar_por_indice(min(self.indice_actual, len(self.lista_ids) - 1))
        else:
            self.nuevo()
        self._notificar("Cliente borrado")

    def buscar(self):
        texto, ok = QInputDialog.getText(self, "Buscar cliente", "Introduce Razón Social o DNI/CIF:")
        if not ok or not texto.strip():
            return

        patron = f"%{texto.strip()}%"
        with SessionLocal() as db:
            encontrado = db.query(Cliente).filter(
                or_(Cliente.razon_social.ilike(patron), Cliente.dni_cif.ilike(patron))
            ).first()

        if encontrado and encontrado.codigo in self.lista_ids:
            self.cargar_por_indice(self.lista_ids.index(encontrado.codigo))
        else:
            QMessageBox.information(self, "Sin resultados", f"No se encontró ningún cliente con '{texto}'.")