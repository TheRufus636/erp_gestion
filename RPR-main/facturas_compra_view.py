from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QGroupBox,
    QLabel, QLineEdit, QDateEdit, QComboBox, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox, QInputDialog
)
from PySide6.QtCore import Qt, QDate
from sqlalchemy import func, or_
from database import SessionLocal, Proveedor, FacturaCompra, FacturaCompraLinea
from config import SERIE_DEFECTO

ESTILO_RO = "background-color: #252526; color: #d4d4d4; border: 1px solid #444;"
ESTILO_TOTAL = (
    "background-color: #1f3b5c; color: #ffffff; font-size: 15px; "
    "font-weight: bold; border: 1px solid #3a6ea5;"
)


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


def fmt_euro(valor: Decimal) -> str:
    return f"{redondear(valor):.2f}".replace(".", ",")


class FacturasCompraView(QWidget):
    def __init__(self, status_callback=None):
        super().__init__()
        self.status_callback = status_callback
        self.factura_actual_id = None
        self.proveedor_actual_id = None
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
        self.lbl_banner = QLabel("Factura Compra: (Nueva)")
        self.lbl_banner.setStyleSheet(
            "background-color: #4a4563; color: white; font-weight: bold; "
            "padding: 6px 12px; font-size: 13px;"
        )
        layout_principal.addWidget(self.lbl_banner)

        # --- CABECERA: IDENTIFICACIÓN ---
        grp_ident = QGroupBox("Identificación")
        grid = QGridLayout(grp_ident)

        # Fila 0: Serie, Nº interno, Fecha Contab., RECC, Nº Factura Prov., Fecha Fac.
        self.txt_serie = QLineEdit("SERIE_DEFECTO")
        self.txt_serie.setMaximumWidth(65)
        self.txt_numero = QLineEdit()
        self.txt_numero.setMaximumWidth(80)

        self.date_contable = QDateEdit(QDate.currentDate())
        self.date_contable.setCalendarPopup(True)
        self.date_contable.setDisplayFormat("dd-MM-yyyy")

        self.cmb_recc = QComboBox()
        self.cmb_recc.addItems(["NO", "SI"])
        self.cmb_recc.setMaximumWidth(65)

        self.txt_num_prov = QLineEdit()
        self.txt_num_prov.setPlaceholderText("Ej. 3225")

        self.date_factura = QDateEdit(QDate.currentDate())
        self.date_factura.setCalendarPopup(True)
        self.date_factura.setDisplayFormat("dd-MM-yyyy")

        box_num = QHBoxLayout()
        box_num.addWidget(self.txt_serie)
        box_num.addWidget(self.txt_numero)

        grid.addWidget(QLabel("Nº Interno:"), 0, 0)
        grid.addLayout(box_num, 0, 1)
        grid.addWidget(QLabel("Fecha Contab.:"), 0, 2)
        grid.addWidget(self.date_contable, 0, 3)
        grid.addWidget(QLabel("RECC:"), 0, 4)
        grid.addWidget(self.cmb_recc, 0, 5)
        grid.addWidget(QLabel("Nº Factura Prov.:"), 0, 6)
        grid.addWidget(self.txt_num_prov, 0, 7)
        grid.addWidget(QLabel("Fecha Fac.:"), 0, 8)
        grid.addWidget(self.date_factura, 0, 9)

        # Fila 1: Proveedor (Código + lupa + Razón Social + CIF)
        self.txt_cod_prov = QLineEdit()
        self.txt_cod_prov.setMaximumWidth(70)
        self.txt_cod_prov.editingFinished.connect(self._cargar_proveedor_por_codigo)
        btn_buscar_prov = QPushButton("🔍")
        btn_buscar_prov.setMaximumWidth(32)
        btn_buscar_prov.setToolTip("Seleccionar proveedor")
        btn_buscar_prov.clicked.connect(self._seleccionar_proveedor)

        self.txt_nombre_prov = QLineEdit()
        self.txt_cif = QLineEdit()
        self.txt_domicilio = QLineEdit()
        self.txt_cp = QLineEdit()
        self.txt_cp.setMaximumWidth(85)
        self.txt_poblacion = QLineEdit()
        self.txt_provincia = QLineEdit()

        for campo_ro in [
            self.txt_nombre_prov, self.txt_cif, self.txt_domicilio,
            self.txt_cp, self.txt_poblacion, self.txt_provincia
        ]:
            campo_ro.setReadOnly(True)
            campo_ro.setStyleSheet(ESTILO_RO)

        box_prov = QHBoxLayout()
        box_prov.addWidget(btn_buscar_prov)
        box_prov.addWidget(self.txt_cod_prov)

        grid.addWidget(QLabel("Proveedor:"), 1, 0)
        grid.addLayout(box_prov, 1, 1)
        grid.addWidget(self.txt_nombre_prov, 1, 2, 1, 6)
        grid.addWidget(QLabel("DNI/CIF:"), 1, 8)
        grid.addWidget(self.txt_cif, 1, 9)

        # Fila 2: Domicilio + Forma Pago
        self.cmb_forma_pago = QComboBox()
        self.cmb_forma_pago.setEditable(True)
        self.cmb_forma_pago.addItems(["GIRO", "TRANSFERENCIA", "RECIBO DOMICILIADO", "CONTADO", "PAGARÉ"])

        grid.addWidget(QLabel("Domicilio:"), 2, 0)
        grid.addWidget(self.txt_domicilio, 2, 1, 1, 7)
        grid.addWidget(QLabel("Forma Pago:"), 2, 8)
        grid.addWidget(self.cmb_forma_pago, 2, 9)

        # Fila 3: CP, Población, Provincia + Plazo
        self.cmb_plazo_pago = QComboBox()
        self.cmb_plazo_pago.setEditable(True)
        self.cmb_plazo_pago.addItems(["AL CONTADO", "15 DIAS", "30 DIAS", "60 DIAS", "90 DIAS"])

        grid.addWidget(QLabel("C. Postal:"), 3, 0)
        grid.addWidget(self.txt_cp, 3, 1)
        grid.addWidget(QLabel("Población:"), 3, 2)
        grid.addWidget(self.txt_poblacion, 3, 3, 1, 2)
        grid.addWidget(QLabel("Provincia:"), 3, 5)
        grid.addWidget(self.txt_provincia, 3, 6, 1, 2)
        grid.addWidget(QLabel("Plazo:"), 3, 8)
        grid.addWidget(self.cmb_plazo_pago, 3, 9)

        layout_principal.addWidget(grp_ident)

        # --- BARRA DE LÍNEAS ---
        barra_lineas = QHBoxLayout()
        btn_add = QPushButton("+ Añadir línea")
        btn_add.clicked.connect(lambda: self.agregar_linea())
        btn_del = QPushButton("- Quitar línea")
        btn_del.clicked.connect(self.quitar_linea)
        barra_lineas.addWidget(btn_add)
        barra_lineas.addWidget(btn_del)
        barra_lineas.addStretch()
        layout_principal.addLayout(barra_lineas)

        # --- TABLA DE LÍNEAS (Artículo, Descripción, Cant., Precio, %Dto, Total, %IVA, %RE) ---
        self.tabla = QTableWidget(0, 8)
        self.tabla.setHorizontalHeaderLabels([
            "Artículo", "Descripción", "Cantidad", "Precio", "%Dto.", "Total", "%IVA", "%RE"
        ])
        header = self.tabla.horizontalHeader()
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        for col, ancho in [(0, 85), (2, 80), (3, 95), (4, 65), (5, 95), (6, 65), (7, 65)]:
            header.setSectionResizeMode(col, QHeaderView.Fixed)
            self.tabla.setColumnWidth(col, ancho)
        self.tabla.cellChanged.connect(self._on_celda_cambiada)
        layout_principal.addWidget(self.tabla, stretch=1)

        # --- PIE FISCAL ---
        grp_pie = QGroupBox("Resumen e impuestos")
        grid_pie = QGridLayout(grp_pie)

        self.txt_pct_dto = QLineEdit("0,00")
        self.txt_retencion = QLineEdit("0,00")
        for ed in [self.txt_pct_dto, self.txt_retencion]:
            ed.setAlignment(Qt.AlignRight)
            ed.setMaximumWidth(110)
            ed.editingFinished.connect(self.recalcular_totales)

        self.txt_base_exenta = self._crear_campo_ro()
        self.txt_base_imp = self._crear_campo_ro()
        self.txt_imp_dto = self._crear_campo_ro()
        self.txt_iva_4 = self._crear_campo_ro()
        self.txt_iva_10 = self._crear_campo_ro()
        self.txt_iva_21 = self._crear_campo_ro()
        self.txt_iva_5 = self._crear_campo_ro()
        self.txt_total_re = self._crear_campo_ro()
        self.txt_total_factura = self._crear_campo_ro(estilo=ESTILO_TOTAL)

        grid_pie.addWidget(QLabel("Base Exenta:"), 0, 0)
        grid_pie.addWidget(self.txt_base_exenta, 0, 1)
        grid_pie.addWidget(QLabel("Base Imponible:"), 1, 0)
        grid_pie.addWidget(self.txt_base_imp, 1, 1)
        grid_pie.addWidget(QLabel("% Dto. P.P.:"), 2, 0)
        grid_pie.addWidget(self.txt_pct_dto, 2, 1)
        grid_pie.addWidget(QLabel("Descuento:"), 3, 0)
        grid_pie.addWidget(self.txt_imp_dto, 3, 1)

        grid_pie.addWidget(QLabel("IVA 21%:"), 0, 2)
        grid_pie.addWidget(self.txt_iva_21, 0, 3)
        grid_pie.addWidget(QLabel("IVA 10%:"), 1, 2)
        grid_pie.addWidget(self.txt_iva_10, 1, 3)
        grid_pie.addWidget(QLabel("IVA 4%:"), 2, 2)
        grid_pie.addWidget(self.txt_iva_4, 2, 3)
        grid_pie.addWidget(QLabel("IVA 5%:"), 3, 2)
        grid_pie.addWidget(self.txt_iva_5, 3, 3)

        grid_pie.addWidget(QLabel("Total Cuotas R.E.:"), 0, 4)
        grid_pie.addWidget(self.txt_total_re, 0, 5)
        grid_pie.addWidget(QLabel("Retención (€):"), 1, 4)
        grid_pie.addWidget(self.txt_retencion, 1, 5)
        grid_pie.addWidget(QLabel("TOTAL FACTURA:"), 3, 4)
        grid_pie.addWidget(self.txt_total_factura, 3, 5)

        layout_principal.addWidget(grp_pie)

    def _crear_campo_ro(self, estilo: str = ESTILO_RO) -> QLineEdit:
        campo = QLineEdit("0,00")
        campo.setReadOnly(True)
        campo.setAlignment(Qt.AlignRight)
        campo.setMaximumWidth(120)
        campo.setStyleSheet(estilo)
        return campo

    def _notificar(self, mensaje: str):
        if self.status_callback:
            self.status_callback(mensaje)

    # --- PROVEEDOR ---

    def _rellenar_datos_proveedor(self, p: Proveedor | None):
        if not p:
            self.proveedor_actual_id = None
            for f in [
                self.txt_nombre_prov, self.txt_cif, self.txt_domicilio,
                self.txt_cp, self.txt_poblacion, self.txt_provincia
            ]:
                f.clear()
            return
        self.proveedor_actual_id = p.codigo
        self.txt_cod_prov.setText(str(p.codigo))
        self.txt_nombre_prov.setText(p.razon_social or "")
        self.txt_cif.setText(p.cif or "")
        self.txt_domicilio.setText(p.domicilio or "")
        self.txt_cp.setText(p.codigo_postal or "")
        self.txt_poblacion.setText(p.poblacion or "")
        self.txt_provincia.setText(p.provincia or "")

    def _cargar_proveedor_por_codigo(self):
        texto = self.txt_cod_prov.text().strip()
        if not texto.isdigit():
            return
        with SessionLocal() as db:
            p = db.get(Proveedor, int(texto))
        if p:
            self._rellenar_datos_proveedor(p)
        else:
            self._notificar(f"No existe el proveedor con código {texto}")

    def _seleccionar_proveedor(self):
        with SessionLocal() as db:
            proveedores = db.query(Proveedor).order_by(Proveedor.razon_social.asc()).all()
        if not proveedores:
            QMessageBox.information(self, "Sin proveedores", "Crea primero algún proveedor en el módulo Proveedores.")
            return
        opciones = [f"{p.codigo} - {p.razon_social} ({p.cif})" for p in proveedores]
        eleccion, ok = QInputDialog.getItem(self, "Seleccionar proveedor", "Proveedor:", opciones, 0, False)
        if ok and eleccion:
            codigo = int(eleccion.split(" - ")[0])
            with SessionLocal() as db:
                p = db.get(Proveedor, codigo)
            self._rellenar_datos_proveedor(p)

    # --- LÍNEAS Y CÁLCULOS ---

    def agregar_linea(self, art="MAT", desc="", cant="1.00", precio="0.00", dto="0.00", iva="21.00", re="0.00"):
        self.tabla.blockSignals(True)
        try:
            fila = self.tabla.rowCount()
            self.tabla.insertRow(fila)

            it_art = QTableWidgetItem(art)
            it_desc = QTableWidgetItem(desc)
            it_cant = QTableWidgetItem(cant)
            it_precio = QTableWidgetItem(precio)
            it_dto = QTableWidgetItem(dto)

            bruto = a_decimal(cant) * a_decimal(precio)
            tot = redondear(bruto * (Decimal("1") - a_decimal(dto) / Decimal("100")))
            it_tot = QTableWidgetItem(f"{tot:.2f}")
            it_tot.setFlags(it_tot.flags() & ~Qt.ItemIsEditable)

            it_iva = QTableWidgetItem(iva)
            it_re = QTableWidgetItem(re)

            for it in [it_cant, it_precio, it_dto, it_tot, it_iva, it_re]:
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

            self.tabla.setItem(fila, 0, it_art)
            self.tabla.setItem(fila, 1, it_desc)
            self.tabla.setItem(fila, 2, it_cant)
            self.tabla.setItem(fila, 3, it_precio)
            self.tabla.setItem(fila, 4, it_dto)
            self.tabla.setItem(fila, 5, it_tot)
            self.tabla.setItem(fila, 6, it_iva)
            self.tabla.setItem(fila, 7, it_re)
        finally:
            self.tabla.blockSignals(False)
        self.recalcular_totales()

    def quitar_linea(self):
        fila = self.tabla.currentRow()
        if fila >= 0:
            self.tabla.removeRow(fila)
            self.recalcular_totales()

    def _on_celda_cambiada(self, fila: int, col: int):
        if col in (2, 3, 4, 6, 7):
            self.recalcular_totales()

    def recalcular_totales(self) -> dict:
        pct_dto_pp = a_decimal(self.txt_pct_dto.text())
        factor_pp = Decimal("1") - (pct_dto_pp / Decimal("100"))

        suma_lineas = Decimal("0.00")
        base_imponible = Decimal("0.00")
        base_exenta = Decimal("0.00")
        cuotas_iva = {
            Decimal("4"): Decimal("0.00"),
            Decimal("5"): Decimal("0.00"),
            Decimal("10"): Decimal("0.00"),
            Decimal("21"): Decimal("0.00"),
        }
        total_iva = Decimal("0.00")
        total_re = Decimal("0.00")

        self.tabla.blockSignals(True)
        try:
            for fila in range(self.tabla.rowCount()):
                cant = a_decimal(self.tabla.item(fila, 2).text() if self.tabla.item(fila, 2) else "0")
                precio = a_decimal(self.tabla.item(fila, 3).text() if self.tabla.item(fila, 3) else "0")
                pct_dto = a_decimal(self.tabla.item(fila, 4).text() if self.tabla.item(fila, 4) else "0")
                pct_iva = a_decimal(self.tabla.item(fila, 6).text() if self.tabla.item(fila, 6) else "21")
                pct_re = a_decimal(self.tabla.item(fila, 7).text() if self.tabla.item(fila, 7) else "0")

                tot_linea = redondear(cant * precio * (Decimal("1") - pct_dto / Decimal("100")))
                suma_lineas += tot_linea

                item_tot = self.tabla.item(fila, 5)
                if item_tot:
                    item_tot.setText(f"{tot_linea:.2f}")

                base_linea = redondear(tot_linea * factor_pp)
                if pct_iva == Decimal("0"):
                    base_exenta += base_linea
                else:
                    base_imponible += base_linea
                    iva_linea = redondear(base_linea * pct_iva / Decimal("100"))
                    total_iva += iva_linea
                    clave_iva = pct_iva.normalize()
                    if clave_iva in cuotas_iva:
                        cuotas_iva[clave_iva] += iva_linea

                if pct_re > Decimal("0"):
                    total_re += redondear(base_linea * pct_re / Decimal("100"))
        finally:
            self.tabla.blockSignals(False)

        importe_dto_pp = redondear(suma_lineas - (base_imponible + base_exenta))
        retencion = redondear(a_decimal(self.txt_retencion.text()))
        total_factura = redondear(base_imponible + base_exenta + total_iva + total_re - retencion)

        self.txt_base_exenta.setText(fmt_euro(base_exenta))
        self.txt_base_imp.setText(fmt_euro(base_imponible))
        self.txt_imp_dto.setText(fmt_euro(importe_dto_pp))
        self.txt_iva_4.setText(fmt_euro(cuotas_iva[Decimal("4")]))
        self.txt_iva_5.setText(fmt_euro(cuotas_iva[Decimal("5")]))
        self.txt_iva_10.setText(fmt_euro(cuotas_iva[Decimal("10")]))
        self.txt_iva_21.setText(fmt_euro(cuotas_iva[Decimal("21")]))
        self.txt_total_re.setText(fmt_euro(total_re))
        self.txt_total_factura.setText(fmt_euro(total_factura))

        return {
            "pct_dto_pp": pct_dto_pp,
            "importe_dto_pp": importe_dto_pp,
            "base_exenta": base_exenta,
            "base_imponible": base_imponible,
            "total_iva": total_iva,
            "total_re": total_re,
            "retencion": retencion,
            "total_factura": total_factura,
        }

    # --- CRUD POSTGRESQL ---

    def recargar_lista(self):
        with SessionLocal() as db:
            filas = db.query(FacturaCompra.id).order_by(FacturaCompra.id.asc()).all()
            self.lista_ids = [f[0] for f in filas]

    def cargar_por_indice(self, indice: int):
        if not self.lista_ids or indice < 0 or indice >= len(self.lista_ids):
            return
        self.indice_actual = indice
        fac_id = self.lista_ids[indice]

        with SessionLocal() as db:
            f = db.get(FacturaCompra, fac_id)
            if not f:
                return
            self.factura_actual_id = f.id
            self.txt_serie.setText(f.serie)
            self.txt_numero.setText(str(f.numero))
            self.date_contable.setDate(QDate(f.fecha_contable.year, f.fecha_contable.month, f.fecha_contable.day))
            self.cmb_recc.setCurrentText("SI" if f.recc else "NO")
            self.txt_num_prov.setText(f.num_factura_proveedor or "")
            self.date_factura.setDate(QDate(f.fecha_factura.year, f.fecha_factura.month, f.fecha_factura.day))
            self.cmb_forma_pago.setCurrentText(f.forma_pago or "GIRO")
            self.cmb_plazo_pago.setCurrentText(f.plazo_pago or "60 DIAS")
            self.txt_pct_dto.setText(fmt_euro(f.pct_dto_pp or Decimal("0")))
            self.txt_retencion.setText(fmt_euro(f.retencion or Decimal("0")))

            self._rellenar_datos_proveedor(f.proveedor)

            self.tabla.setRowCount(0)
            for l in f.lineas:
                self.agregar_linea(
                    art=l.articulo or "",
                    desc=l.descripcion,
                    cant=f"{l.cantidad:.2f}",
                    precio=f"{l.precio:.2f}",
                    dto=f"{l.porcentaje_dto:.2f}",
                    iva=f"{l.porcentaje_iva:.2f}",
                    re=f"{l.porcentaje_re:.2f}"
                )

            nombre = f.proveedor.razon_social if f.proveedor else "Sin proveedor"
            self.lbl_banner.setText(f"Factura Compra {f.serie} {f.numero:08d}: {nombre}")
            self._notificar(f"Factura de compra {indice + 1} de {len(self.lista_ids)}")

    def anterior(self):
        if self.indice_actual > 0:
            self.cargar_por_indice(self.indice_actual - 1)

    def siguiente(self):
        if self.indice_actual < len(self.lista_ids) - 1:
            self.cargar_por_indice(self.indice_actual + 1)

    def nuevo(self):
        self.factura_actual_id = None
        serie = SERIE_DEFECTO
        with SessionLocal() as db:
            ultimo = db.query(func.max(FacturaCompra.numero)).filter(FacturaCompra.serie == serie).scalar()
        siguiente_num = (ultimo or 0) + 1

        self.txt_serie.setText(serie)
        self.txt_numero.setText(str(siguiente_num))
        self.date_contable.setDate(QDate.currentDate())
        self.cmb_recc.setCurrentText("NO")
        self.txt_num_prov.clear()
        self.date_factura.setDate(QDate.currentDate())
        self.cmb_forma_pago.setCurrentText("GIRO")
        self.cmb_plazo_pago.setCurrentText("60 DIAS")
        self.txt_pct_dto.setText("0,00")
        self.txt_retencion.setText("0,00")
        self.txt_cod_prov.clear()
        self._rellenar_datos_proveedor(None)
        self.tabla.setRowCount(0)
        self.agregar_linea()
        self.lbl_banner.setText(f"Factura Compra {serie} {siguiente_num:08d}: (Nueva)")
        self._notificar("Nueva factura de compra lista. Selecciona un proveedor y pulsa Guardar.")

    def guardar(self):
        if not self.proveedor_actual_id:
            QMessageBox.warning(self, "Falta proveedor", "Selecciona un proveedor con 🔍 antes de guardar.")
            return
        if not self.txt_numero.text().strip().isdigit():
            QMessageBox.warning(self, "Número inválido", "El número interno debe ser un entero.")
            return

        tot = self.recalcular_totales()

        with SessionLocal() as db:
            if self.factura_actual_id is None:
                f = FacturaCompra()
                db.add(f)
            else:
                f = db.get(FacturaCompra, self.factura_actual_id)

            f.serie = self.txt_serie.text().strip() or "SERIE_DEFECTO"
            f.numero = int(self.txt_numero.text().strip())
            f.fecha_contable = self.date_contable.date().toPython()
            f.recc = (self.cmb_recc.currentText().strip().upper() == "SI")
            f.num_factura_proveedor = self.txt_num_prov.text().strip()
            f.fecha_factura = self.date_factura.date().toPython()
            f.proveedor_id = self.proveedor_actual_id
            f.forma_pago = self.cmb_forma_pago.currentText().strip()
            f.plazo_pago = self.cmb_plazo_pago.currentText().strip()

            for clave, valor in tot.items():
                setattr(f, clave, valor)

            f.lineas.clear()
            for fila in range(self.tabla.rowCount()):
                desc = (self.tabla.item(fila, 1).text() if self.tabla.item(fila, 1) else "").strip()
                if not desc:
                    continue
                art = (self.tabla.item(fila, 0).text() if self.tabla.item(fila, 0) else "").strip()
                cant = a_decimal(self.tabla.item(fila, 2).text() if self.tabla.item(fila, 2) else "1")
                precio = a_decimal(self.tabla.item(fila, 3).text() if self.tabla.item(fila, 3) else "0")
                pct_dto = a_decimal(self.tabla.item(fila, 4).text() if self.tabla.item(fila, 4) else "0")
                pct_iva = a_decimal(self.tabla.item(fila, 6).text() if self.tabla.item(fila, 6) else "21")
                pct_re = a_decimal(self.tabla.item(fila, 7).text() if self.tabla.item(fila, 7) else "0")
                tot_linea = redondear(cant * precio * (Decimal("1") - pct_dto / Decimal("100")))

                f.lineas.append(FacturaCompraLinea(
                    orden=fila + 1,
                    articulo=art,
                    descripcion=desc,
                    cantidad=cant,
                    precio=precio,
                    porcentaje_dto=pct_dto,
                    porcentaje_iva=pct_iva,
                    porcentaje_re=pct_re,
                    total_linea=tot_linea
                ))

            db.commit()
            db.refresh(f)
            guardado_id = f.id

        self.recargar_lista()
        self.cargar_por_indice(self.lista_ids.index(guardado_id))
        self._notificar(f"Factura de compra {f.serie}/{f.numero} guardada correctamente")

    def borrar(self):
        if self.factura_actual_id is None:
            return
        resp = QMessageBox.question(
            self, "Confirmar borrado", "¿Seguro que quieres borrar esta factura de compra?",
            QMessageBox.Yes | QMessageBox.No
        )
        if resp != QMessageBox.Yes:
            return
        with SessionLocal() as db:
            f = db.get(FacturaCompra, self.factura_actual_id)
            if f:
                db.delete(f)
                db.commit()
        self.recargar_lista()
        if self.lista_ids:
            self.cargar_por_indice(min(self.indice_actual, len(self.lista_ids) - 1))
        else:
            self.nuevo()
        self._notificar("Factura de compra eliminada")

    def buscar(self):
        texto, ok = QInputDialog.getText(
            self, "Buscar factura de compra", "Introduce Nº interno o Nº factura del proveedor:"
        )
        if not ok or not texto.strip():
            return
        t = texto.strip()
        with SessionLocal() as db:
            filtro = FacturaCompra.num_factura_proveedor.ilike(f"%{t}%")
            if t.isdigit():
                filtro = or_(filtro, FacturaCompra.numero == int(t))
            f = db.query(FacturaCompra).filter(filtro).first()

        if f and f.id in self.lista_ids:
            self.cargar_por_indice(self.lista_ids.index(f.id))
        else:
            QMessageBox.information(self, "Sin resultados", f"No se encontró ninguna factura de compra con '{t}'.")