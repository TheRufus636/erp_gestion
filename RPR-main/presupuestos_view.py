from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QGroupBox,
    QLabel, QLineEdit, QTextEdit, QDateEdit, QComboBox, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox, QInputDialog
)
from PySide6.QtCore import Qt, QDate
from sqlalchemy import func
from database import SessionLocal, Cliente, Presupuesto, PresupuestoLinea
from pdf_generator import generar_pdf_presupuesto
from config import SERIE_DEFECTO

def a_decimal(texto: str, defecto: str = "0") -> Decimal:
    limpio = (texto or "").strip().replace(",", ".")
    if not limpio:
        return Decimal(defecto)
    try:
        return Decimal(limpio)
    except InvalidOperation:
        return Decimal(defecto)


def redondear(valor: Decimal) -> Decimal:
    return valor.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class PresupuestosView(QWidget):
    def __init__(self, status_callback=None):
        super().__init__()
        self.status_callback = status_callback
        self.presupuesto_actual_id = None
        self.cliente_actual_id = None
        self.lista_ids = []
        self.indice_actual = -1

        self._construir_interfaz()
        self.recargar_lista()
        if self.lista_ids:
            self.cargar_por_indice(len(self.lista_ids) - 1)
        else:
            self.nuevo()

    def _construir_interfaz(self):
        layout_principal = QVBoxLayout(self)

        # Banner superior
        self.lbl_banner = QLabel("Presupuesto: (Nuevo)")
        self.lbl_banner.setStyleSheet(
            "background-color: #4a4563; color: white; font-weight: bold; "
            "padding: 6px 12px; font-size: 13px;"
        )
        layout_principal.addWidget(self.lbl_banner)

        # --- CABECERA (Izquierda: Datos doc + cliente / Derecha: Entrega) ---
        layout_cabecera = QHBoxLayout()

        grp_izq = QGroupBox()
        grid_izq = QGridLayout(grp_izq)

        self.txt_serie = QLineEdit("SERIE_DEFECTO")
        self.txt_serie.setMaximumWidth(70)
        self.txt_numero = QLineEdit()
        self.txt_numero.setMaximumWidth(90)
        self.date_fecha = QDateEdit(QDate.currentDate())
        self.date_fecha.setCalendarPopup(True)
        self.date_fecha.setDisplayFormat("dd-MM-yyyy")

        self.txt_cod_cliente = QLineEdit()
        self.txt_cod_cliente.setMaximumWidth(70)
        self.txt_cod_cliente.editingFinished.connect(self._cargar_cliente_por_codigo)
        btn_buscar_cli = QPushButton("🔍")
        btn_buscar_cli.setMaximumWidth(32)
        btn_buscar_cli.setToolTip("Seleccionar cliente")
        btn_buscar_cli.clicked.connect(self._seleccionar_cliente)

        self.txt_nombre_cli = QLineEdit()
        self.txt_nombre_cli.setReadOnly(True)
        self.txt_domicilio = QLineEdit()
        self.txt_domicilio.setReadOnly(True)
        self.txt_cp = QLineEdit()
        self.txt_cp.setReadOnly(True)
        self.txt_cp.setMaximumWidth(80)
        self.txt_poblacion = QLineEdit()
        self.txt_poblacion.setReadOnly(True)
        self.txt_provincia = QLineEdit()
        self.txt_provincia.setReadOnly(True)
        self.txt_dni = QLineEdit()
        self.txt_dni.setReadOnly(True)

        for campo_ro in [
            self.txt_nombre_cli, self.txt_domicilio, self.txt_cp,
            self.txt_poblacion, self.txt_provincia, self.txt_dni
        ]:
            campo_ro.setStyleSheet("background-color: #252526; color: #d4d4d4; border: 1px solid #444;")

        # Fila 0: Serie, Número, Fecha
        grid_izq.addWidget(QLabel("Serie:"), 0, 0)
        grid_izq.addWidget(self.txt_serie, 0, 1)
        grid_izq.addWidget(QLabel("Número:"), 0, 2)
        grid_izq.addWidget(self.txt_numero, 0, 3)
        grid_izq.addWidget(QLabel("Fecha:"), 0, 4)
        grid_izq.addWidget(self.date_fecha, 0, 5)

        # Fila 1: Código + lupa + Nombre cliente
        box_cod = QHBoxLayout()
        box_cod.addWidget(btn_buscar_cli)
        box_cod.addWidget(self.txt_cod_cliente)
        grid_izq.addWidget(QLabel("Código:"), 1, 0)
        grid_izq.addLayout(box_cod, 1, 1)
        grid_izq.addWidget(QLabel("Cliente:"), 1, 2)
        grid_izq.addWidget(self.txt_nombre_cli, 1, 3, 1, 5)

        # Fila 2: Domicilio
        grid_izq.addWidget(QLabel("Domicilio:"), 2, 0)
        grid_izq.addWidget(self.txt_domicilio, 2, 1, 1, 7)

        # Fila 3: CP, Población, Provincia, DNI/CIF
        grid_izq.addWidget(QLabel("C. Postal:"), 3, 0)
        grid_izq.addWidget(self.txt_cp, 3, 1)
        grid_izq.addWidget(QLabel("Población:"), 3, 2)
        grid_izq.addWidget(self.txt_poblacion, 3, 3)
        grid_izq.addWidget(QLabel("Provincia:"), 3, 4)
        grid_izq.addWidget(self.txt_provincia, 3, 5)
        grid_izq.addWidget(QLabel("DNI/CIF:"), 3, 6)
        grid_izq.addWidget(self.txt_dni, 3, 7)

        # Bloque derecho: Entrega
        grp_der = QGroupBox()
        layout_der = QVBoxLayout(grp_der)
        self.txt_entrega = QLineEdit()

        layout_der.addWidget(QLabel("Entrega:"))
        layout_der.addWidget(self.txt_entrega)
        layout_der.addStretch()

        layout_cabecera.addWidget(grp_izq, stretch=3)
        layout_cabecera.addWidget(grp_der, stretch=1)
        layout_principal.addLayout(layout_cabecera)

        # --- TABLA DE LÍNEAS ---
        barra_lineas = QHBoxLayout()
        btn_add_linea = QPushButton("+ Añadir línea")
        btn_add_linea.clicked.connect(lambda: self.agregar_linea())
        btn_del_linea = QPushButton("- Quitar línea")
        btn_del_linea.clicked.connect(self.quitar_linea)
        barra_lineas.addWidget(btn_add_linea)
        barra_lineas.addWidget(btn_del_linea)
        barra_lineas.addStretch()
        layout_principal.addLayout(barra_lineas)

        self.tabla = QTableWidget(0, 5)
        self.tabla.setHorizontalHeaderLabels(["Descripción", "Cantidad", "Precio", "Total", "%IVA"])
        header = self.tabla.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        for col in [1, 2, 3, 4]:
            header.setSectionResizeMode(col, QHeaderView.Fixed)
            self.tabla.setColumnWidth(col, 105)
        self.tabla.cellChanged.connect(self._on_celda_cambiada)
        layout_principal.addWidget(self.tabla, stretch=1)

        # --- PIE (Izquierda: Importes / Derecha: Pie del presupuesto) ---
        layout_pie = QHBoxLayout()

        grp_importes = QGroupBox("Importes")
        grid_imp = QGridLayout(grp_importes)

        self.txt_base = QLineEdit("0,00")
        self.txt_iva = QLineEdit("0,00")
        self.txt_total = QLineEdit("0,00")
        for campo in [self.txt_base, self.txt_iva, self.txt_total]:
            campo.setReadOnly(True)
            campo.setAlignment(Qt.AlignRight)
            campo.setStyleSheet("background-color: #252526; color: #e0e0e0; font-size: 14px; border: 1px solid #444;")
        self.txt_total.setStyleSheet(
            "background-color: #1f3b5c; color: #ffffff; font-size: 15px; font-weight: bold; border: 1px solid #3a6ea5;"
        )

        grid_imp.addWidget(QLabel("Base Imponible"), 0, 0)
        grid_imp.addWidget(self.txt_base, 1, 0)
        grid_imp.addWidget(QLabel("Cuotas I.V.A."), 2, 0)
        grid_imp.addWidget(self.txt_iva, 3, 0)
        grid_imp.addWidget(QLabel("Total Presupuesto"), 2, 1)
        grid_imp.addWidget(self.txt_total, 3, 1)

        grp_obs = QGroupBox("Pie del presupuesto")
        layout_obs = QVBoxLayout(grp_obs)
        self.txt_pie = QTextEdit()
        self.txt_pie.setMaximumHeight(95)
        layout_obs.addWidget(self.txt_pie)

        layout_pie.addWidget(grp_importes, stretch=1)
        layout_pie.addWidget(grp_obs, stretch=2)
        layout_principal.addLayout(layout_pie)

    def _notificar(self, mensaje: str):
        if self.status_callback:
            self.status_callback(mensaje)

    # --- GESTIÓN DE CLIENTE ---

    def _rellenar_datos_cliente(self, c: Cliente | None):
        if not c:
            self.cliente_actual_id = None
            for f in [
                self.txt_nombre_cli, self.txt_domicilio, self.txt_cp,
                self.txt_poblacion, self.txt_provincia, self.txt_dni
            ]:
                f.clear()
            return
        self.cliente_actual_id = c.codigo
        self.txt_cod_cliente.setText(str(c.codigo))
        self.txt_nombre_cli.setText(c.razon_social or "")
        self.txt_domicilio.setText(c.domicilio or "")
        self.txt_cp.setText(c.codigo_postal or "")
        self.txt_poblacion.setText(c.poblacion or "")
        self.txt_provincia.setText(c.provincia or "")
        self.txt_dni.setText(c.dni_cif or "")

    def _cargar_cliente_por_codigo(self):
        texto = self.txt_cod_cliente.text().strip()
        if not texto.isdigit():
            return
        with SessionLocal() as db:
            c = db.get(Cliente, int(texto))
        if c:
            self._rellenar_datos_cliente(c)
        else:
            self._notificar(f"No existe el cliente con código {texto}")

    def _seleccionar_cliente(self):
        with SessionLocal() as db:
            clientes = db.query(Cliente).order_by(Cliente.razon_social.asc()).all()
        if not clientes:
            QMessageBox.information(self, "Sin clientes", "Crea primero algún cliente en el módulo Clientes.")
            return

        opciones = [f"{c.codigo} - {c.razon_social} ({c.dni_cif})" for c in clientes]
        eleccion, ok = QInputDialog.getItem(self, "Seleccionar cliente", "Cliente:", opciones, 0, False)
        if ok and eleccion:
            codigo = int(eleccion.split(" - ")[0])
            with SessionLocal() as db:
                c = db.get(Cliente, codigo)
            self._rellenar_datos_cliente(c)

    # --- LÍNEAS Y CÁLCULOS ---

    def agregar_linea(self, desc="", cant="1.00", precio="0.00", iva="21.00"):
        self.tabla.blockSignals(True)
        try:
            fila = self.tabla.rowCount()
            self.tabla.insertRow(fila)

            item_desc = QTableWidgetItem(desc)
            item_cant = QTableWidgetItem(cant)
            item_precio = QTableWidgetItem(precio)
            total = redondear(a_decimal(cant) * a_decimal(precio))
            item_total = QTableWidgetItem(f"{total:.2f}")
            item_total.setFlags(item_total.flags() & ~Qt.ItemIsEditable)
            item_iva = QTableWidgetItem(iva)

            for it in [item_cant, item_precio, item_total, item_iva]:
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

            self.tabla.setItem(fila, 0, item_desc)
            self.tabla.setItem(fila, 1, item_cant)
            self.tabla.setItem(fila, 2, item_precio)
            self.tabla.setItem(fila, 3, item_total)
            self.tabla.setItem(fila, 4, item_iva)
        finally:
            self.tabla.blockSignals(False)
        self.recalcular_totales()

    def quitar_linea(self):
        fila = self.tabla.currentRow()
        if fila >= 0:
            self.tabla.removeRow(fila)
            self.recalcular_totales()

    def _on_celda_cambiada(self, fila: int, col: int):
        if col in (1, 2, 4):
            self.recalcular_totales()

    def recalcular_totales(self) -> tuple[Decimal, Decimal, Decimal]:
        base = Decimal("0.00")
        cuota_iva = Decimal("0.00")

        self.tabla.blockSignals(True)
        try:
            for fila in range(self.tabla.rowCount()):
                cant = a_decimal(self.tabla.item(fila, 1).text() if self.tabla.item(fila, 1) else "0")
                precio = a_decimal(self.tabla.item(fila, 2).text() if self.tabla.item(fila, 2) else "0")
                pct_iva = a_decimal(self.tabla.item(fila, 4).text() if self.tabla.item(fila, 4) else "21")

                total_linea = redondear(cant * precio)
                iva_linea = redondear(total_linea * pct_iva / Decimal("100"))

                base += total_linea
                cuota_iva += iva_linea

                item_total = self.tabla.item(fila, 3)
                if item_total:
                    item_total.setText(f"{total_linea:.2f}")
        finally:
            self.tabla.blockSignals(False)

        total_pres = redondear(base + cuota_iva)
        self.txt_base.setText(f"{base:.2f}".replace(".", ","))
        self.txt_iva.setText(f"{cuota_iva:.2f}".replace(".", ","))
        self.txt_total.setText(f"{total_pres:.2f}".replace(".", ","))
        return base, cuota_iva, total_pres

    # --- CRUD CON POSTGRESQL ---

    def recargar_lista(self):
        with SessionLocal() as db:
            filas = db.query(Presupuesto.id).order_by(Presupuesto.id.asc()).all()
            self.lista_ids = [f[0] for f in filas]

    def cargar_por_indice(self, indice: int):
        if not self.lista_ids or indice < 0 or indice >= len(self.lista_ids):
            return
        self.indice_actual = indice
        pres_id = self.lista_ids[indice]

        with SessionLocal() as db:
            p = db.get(Presupuesto, pres_id)
            if not p:
                return
            self.presupuesto_actual_id = p.id
            self.txt_serie.setText(p.serie)
            self.txt_numero.setText(str(p.numero))
            self.date_fecha.setDate(QDate(p.fecha.year, p.fecha.month, p.fecha.day))
            self.txt_entrega.setText(p.entrega or "")
            self.txt_pie.setPlainText(p.pie_presupuesto or "")

            self._rellenar_datos_cliente(p.cliente)

            self.tabla.setRowCount(0)
            for l in p.lineas:
                self.agregar_linea(
                    desc=l.descripcion,
                    cant=f"{l.cantidad:.2f}",
                    precio=f"{l.precio:.2f}",
                    iva=f"{l.porcentaje_iva:.2f}"
                )

            nombre = p.cliente.razon_social if p.cliente else "Sin cliente"
            self.lbl_banner.setText(f"Presupuesto {p.serie} {p.numero:08d}: {nombre}")
            self._notificar(f"Presupuesto {indice + 1} de {len(self.lista_ids)}")

    def anterior(self):
        if self.indice_actual > 0:
            self.cargar_por_indice(self.indice_actual - 1)

    def siguiente(self):
        if self.indice_actual < len(self.lista_ids) - 1:
            self.cargar_por_indice(self.indice_actual + 1)

    def nuevo(self):
        self.presupuesto_actual_id = None
        serie = SERIE_DEFECTO
        with SessionLocal() as db:
            ultimo = db.query(func.max(Presupuesto.numero)).filter(Presupuesto.serie == serie).scalar()
        siguiente_num = (ultimo or 0) + 1

        self.txt_serie.setText(serie)
        self.txt_numero.setText(str(siguiente_num))
        self.date_fecha.setDate(QDate.currentDate())
        self.txt_entrega.clear()
        self.txt_pie.setPlainText(
            "*El presupuesto podrá verse modificado según las variaciones de los precios de mercado."
        )
        self.txt_cod_cliente.clear()
        self._rellenar_datos_cliente(None)
        self.tabla.setRowCount(0)
        self.agregar_linea()
        self.lbl_banner.setText(f"Presupuesto {serie} {siguiente_num:08d}: (Nuevo)")
        self._notificar("Nuevo presupuesto listo. Selecciona un cliente, añade líneas y pulsa Guardar.")

    def guardar(self):
        if not self.cliente_actual_id:
            QMessageBox.warning(self, "Falta cliente", "Selecciona un cliente con el botón 🔍 antes de guardar.")
            return
        if not self.txt_numero.text().strip().isdigit():
            QMessageBox.warning(self, "Número inválido", "El número de presupuesto debe ser un número entero.")
            return

        base, iva, total = self.recalcular_totales()
        qdate = self.date_fecha.date()

        with SessionLocal() as db:
            if self.presupuesto_actual_id is None:
                p = Presupuesto()
                db.add(p)
            else:
                p = db.get(Presupuesto, self.presupuesto_actual_id)

            p.serie = self.txt_serie.text().strip() or "SERIE_DEFECTO"
            p.numero = int(self.txt_numero.text().strip())
            p.fecha = qdate.toPython()
            p.cliente_id = self.cliente_actual_id
            p.entrega = self.txt_entrega.text().strip()
            p.pie_presupuesto = self.txt_pie.toPlainText().strip()
            p.base_imponible = base
            p.total_iva = iva
            p.total_presupuesto = total

            # Reemplazar líneas guardadas por las actuales de la tabla
            p.lineas.clear()
            for fila in range(self.tabla.rowCount()):
                desc = (self.tabla.item(fila, 0).text() if self.tabla.item(fila, 0) else "").strip()
                if not desc:
                    continue
                cant = a_decimal(self.tabla.item(fila, 1).text() if self.tabla.item(fila, 1) else "1")
                precio = a_decimal(self.tabla.item(fila, 2).text() if self.tabla.item(fila, 2) else "0")
                pct_iva = a_decimal(self.tabla.item(fila, 4).text() if self.tabla.item(fila, 4) else "21")
                p.lineas.append(PresupuestoLinea(
                    orden=fila + 1,
                    descripcion=desc,
                    cantidad=cant,
                    precio=precio,
                    porcentaje_iva=pct_iva,
                    total_linea=redondear(cant * precio)
                ))

            db.commit()
            db.refresh(p)
            guardado_id = p.id

        self.recargar_lista()
        self.cargar_por_indice(self.lista_ids.index(guardado_id))
        self._notificar(f"Presupuesto {p.serie}/{p.numero} guardado correctamente en PostgreSQL")

    def borrar(self):
        if self.presupuesto_actual_id is None:
            return
        resp = QMessageBox.question(
            self, "Confirmar borrado", "¿Seguro que quieres borrar este presupuesto?",
            QMessageBox.Yes | QMessageBox.No
        )
        if resp != QMessageBox.Yes:
            return
        with SessionLocal() as db:
            p = db.get(Presupuesto, self.presupuesto_actual_id)
            if p:
                db.delete(p)
                db.commit()
        self.recargar_lista()
        if self.lista_ids:
            self.cargar_por_indice(min(self.indice_actual, len(self.lista_ids) - 1))
        else:
            self.nuevo()
        self._notificar("Presupuesto borrado")

    def buscar(self):
        texto, ok = QInputDialog.getText(self, "Buscar presupuesto", "Introduce el número de presupuesto:")
        if not ok or not texto.strip().isdigit():
            return
        with SessionLocal() as db:
            p = db.query(Presupuesto).filter(Presupuesto.numero == int(texto.strip())).first()
        if p and p.id in self.lista_ids:
            self.cargar_por_indice(self.lista_ids.index(p.id))
        else:
            QMessageBox.information(self, "Sin resultados", f"No existe el presupuesto nº {texto}.")
    def imprimir(self):
        if self.presupuesto_actual_id is None:
            QMessageBox.warning(self, "Sin guardar", "Guarda primero el presupuesto antes de imprimir.")
            return
        with SessionLocal() as db:
            p = db.get(Presupuesto, self.presupuesto_actual_id)
            if p:
                ruta = generar_pdf_presupuesto(p)
                self._notificar(f"PDF generado: {ruta}")