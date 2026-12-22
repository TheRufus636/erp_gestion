from config import SERIE_DEFECTO
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QGroupBox,
    QLabel, QLineEdit, QDateEdit, QComboBox, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox, QInputDialog
)
from PySide6.QtCore import Qt, QDate
from sqlalchemy import func, or_
from database import (
    SessionLocal, Proveedor, AlbaranCompra, AlbaranCompraLinea,
    FacturaCompra, FacturaCompraLinea
)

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


class AlbaranesCompraView(QWidget):
    def __init__(self, status_callback=None):
        super().__init__()
        self.status_callback = status_callback
        self.albaran_actual_id = None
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
        self.lbl_banner = QLabel("Albarán Compra: (Nuevo)")
        self.lbl_banner.setStyleSheet(
            "background-color: #4a4563; color: white; font-weight: bold; "
            "padding: 6px 12px; font-size: 13px;"
        )
        layout_principal.addWidget(self.lbl_banner)

        # --- CABECERA ---
        layout_cab = QHBoxLayout()

        grp_izq = QGroupBox()
        grid_izq = QGridLayout(grp_izq)

        self.txt_serie = QLineEdit("SERIE_DEFECTO")
        self.txt_serie.setMaximumWidth(70)
        self.txt_numero = QLineEdit()
        self.txt_numero.setMaximumWidth(90)
        self.date_fecha = QDateEdit(QDate.currentDate())
        self.date_fecha.setCalendarPopup(True)
        self.date_fecha.setDisplayFormat("dd-MM-yyyy")
        self.txt_num_doc = QLineEdit()
        self.txt_num_doc.setPlaceholderText("Nº albarán proveedor")

        self.txt_cod_prov = QLineEdit()
        self.txt_cod_prov.setMaximumWidth(70)
        self.txt_cod_prov.editingFinished.connect(self._cargar_proveedor_por_codigo)
        btn_buscar_prov = QPushButton("🔍")
        btn_buscar_prov.setMaximumWidth(32)
        btn_buscar_prov.setToolTip("Seleccionar proveedor")
        btn_buscar_prov.clicked.connect(self._seleccionar_proveedor)

        self.txt_nombre_prov = QLineEdit()
        self.txt_domicilio = QLineEdit()
        self.txt_cp = QLineEdit()
        self.txt_cp.setMaximumWidth(85)
        self.txt_poblacion = QLineEdit()
        self.txt_provincia = QLineEdit()
        self.txt_cif = QLineEdit()

        for campo_ro in [
            self.txt_nombre_prov, self.txt_domicilio, self.txt_cp,
            self.txt_poblacion, self.txt_provincia, self.txt_cif
        ]:
            campo_ro.setReadOnly(True)
            campo_ro.setStyleSheet(ESTILO_RO)

        # Fila 0: Serie, Número, Fecha, Nº del documento
        grid_izq.addWidget(QLabel("Serie:"), 0, 0)
        grid_izq.addWidget(self.txt_serie, 0, 1)
        grid_izq.addWidget(QLabel("Número:"), 0, 2)
        grid_izq.addWidget(self.txt_numero, 0, 3)
        grid_izq.addWidget(QLabel("Fecha:"), 0, 4)
        grid_izq.addWidget(self.date_fecha, 0, 5)
        grid_izq.addWidget(QLabel("Nº del documento:"), 0, 6)
        grid_izq.addWidget(self.txt_num_doc, 0, 7)

        # Fila 1: Código + lupa + Nombre proveedor
        box_prov = QHBoxLayout()
        box_prov.addWidget(btn_buscar_prov)
        box_prov.addWidget(self.txt_cod_prov)
        grid_izq.addWidget(QLabel("Código:"), 1, 0)
        grid_izq.addLayout(box_prov, 1, 1)
        grid_izq.addWidget(QLabel("Proveedor:"), 1, 2)
        grid_izq.addWidget(self.txt_nombre_prov, 1, 3, 1, 5)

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
        grid_izq.addWidget(self.txt_cif, 3, 7)

        # Bloque derecho: ¿Facturar?
        grp_der = QGroupBox()
        layout_der = QVBoxLayout(grp_der)
        self.cmb_facturar = QComboBox()
        self.cmb_facturar.addItems(["SI", "NO"])
        layout_der.addWidget(QLabel("¿Facturar?:"))
        layout_der.addWidget(self.cmb_facturar)
        layout_der.addStretch()

        layout_cab.addWidget(grp_izq, stretch=4)
        layout_cab.addWidget(grp_der, stretch=1)
        layout_principal.addLayout(layout_cab)

        # --- BARRA DE LÍNEAS + HACER FACTURA ---
        barra_lineas = QHBoxLayout()
        btn_add = QPushButton("+ Añadir línea")
        btn_add.clicked.connect(lambda: self.agregar_linea())
        btn_del = QPushButton("- Quitar línea")
        btn_del.clicked.connect(self.quitar_linea)
        btn_hacer_fra = QPushButton("Hacer factura")
        btn_hacer_fra.setStyleSheet(
            "background-color: #2e6b3e; color: white; font-weight: bold; padding: 4px 12px;"
        )
        btn_hacer_fra.clicked.connect(self.hacer_factura)

        barra_lineas.addWidget(btn_add)
        barra_lineas.addWidget(btn_del)
        barra_lineas.addSpacing(20)
        barra_lineas.addWidget(btn_hacer_fra)
        barra_lineas.addStretch()
        layout_principal.addLayout(barra_lineas)

        # --- TABLA DE LÍNEAS ---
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

        self.txt_base_exenta = self._crear_campo_ro()
        self.txt_base_imp = self._crear_campo_ro()
        self.txt_iva_4 = self._crear_campo_ro()
        self.txt_iva_10 = self._crear_campo_ro()
        self.txt_iva_21 = self._crear_campo_ro()
        self.txt_iva_5 = self._crear_campo_ro()
        self.txt_total_re = self._crear_campo_ro()
        self.txt_total_albaran = self._crear_campo_ro(estilo=ESTILO_TOTAL)

        grid_pie.addWidget(QLabel("Base Exenta:"), 0, 0)
        grid_pie.addWidget(self.txt_base_exenta, 0, 1)
        grid_pie.addWidget(QLabel("Base Imponible:"), 1, 0)
        grid_pie.addWidget(self.txt_base_imp, 1, 1)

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
        grid_pie.addWidget(QLabel("TOTAL ALBARÁN:"), 3, 4)
        grid_pie.addWidget(self.txt_total_albaran, 3, 5)

        layout_principal.addWidget(grp_pie)

        # Barra de trazabilidad (replicando la franja verde "Factura nº 657/24A")
        self.lbl_factura_vinculada = QLabel("Sin facturar")
        self.lbl_factura_vinculada.setAlignment(Qt.AlignCenter)
        self.lbl_factura_vinculada.setStyleSheet(
            "background-color: #252526; color: #aaa; padding: 5px; border: 1px solid #444;"
        )
        layout_principal.addWidget(self.lbl_factura_vinculada)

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
                self.txt_nombre_prov, self.txt_domicilio, self.txt_cp,
                self.txt_poblacion, self.txt_provincia, self.txt_cif
            ]:
                f.clear()
            return
        self.proveedor_actual_id = p.codigo
        self.txt_cod_prov.setText(str(p.codigo))
        self.txt_nombre_prov.setText(p.razon_social or "")
        self.txt_domicilio.setText(p.domicilio or "")
        self.txt_cp.setText(p.codigo_postal or "")
        self.txt_poblacion.setText(p.poblacion or "")
        self.txt_provincia.setText(p.provincia or "")
        self.txt_cif.setText(p.cif or "")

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

    # --- CONVERSIÓN A FACTURA DE COMPRA ---

    def hacer_factura(self):
        if self.albaran_actual_id is None:
            QMessageBox.warning(self, "Sin guardar", "Guarda primero el albarán antes de convertirlo en factura.")
            return

        with SessionLocal() as db:
            a = db.get(AlbaranCompra, self.albaran_actual_id)
            if not a or not a.proveedor_id:
                QMessageBox.warning(self, "Falta proveedor", "El albarán debe tener un proveedor asignado.")
                return
            if a.factura_id:
                QMessageBox.information(
                    self, "Ya facturado",
                    f"Este albarán ya generó la factura de compra nº {a.factura.numero}/{a.factura.serie}."
                )
                return

            num_fac_prov, ok = QInputDialog.getText(
                self, "Nº Factura del Proveedor",
                "Introduce el nº de factura del proveedor (opcional):",
                text=a.num_documento or ""
            )
            if not ok:
                return

            ultimo = db.query(func.max(FacturaCompra.numero)).filter(FacturaCompra.serie == a.serie).scalar()
            siguiente_num = (ultimo or 0) + 1

            f = FacturaCompra(
                serie=a.serie,
                numero=siguiente_num,
                fecha_contable=QDate.currentDate().toPython(),
                recc=False,
                num_factura_proveedor=num_fac_prov.strip(),
                fecha_factura=a.fecha,
                proveedor_id=a.proveedor_id,
                forma_pago="GIRO",
                plazo_pago="60 DIAS",
                base_exenta=a.base_exenta,
                base_imponible=a.base_imponible,
                total_iva=a.total_iva,
                total_re=a.total_re,
                total_factura=a.total_albaran,
            )

            for l in a.lineas:
                f.lineas.append(FacturaCompraLinea(
                    orden=l.orden,
                    articulo=l.articulo,
                    descripcion=l.descripcion,
                    cantidad=l.cantidad,
                    precio=l.precio,
                    porcentaje_dto=l.porcentaje_dto,
                    porcentaje_iva=l.porcentaje_iva,
                    porcentaje_re=l.porcentaje_re,
                    total_linea=l.total_linea
                ))

            db.add(f)
            db.flush()
            a.factura_id = f.id
            a.facturar = False
            db.commit()
            num_generado = f"{f.numero}/{f.serie}"

        self.cargar_por_indice(self.indice_actual)
        QMessageBox.information(
            self, "Factura de compra generada",
            f"Se ha creado la factura de compra nº {num_generado}.\n"
            "Ya puedes consultarla en el módulo Facturas Compra."
        )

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

            tot = redondear(a_decimal(cant) * a_decimal(precio) * (Decimal("1") - a_decimal(dto) / Decimal("100")))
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
                item_tot = self.tabla.item(fila, 5)
                if item_tot:
                    item_tot.setText(f"{tot_linea:.2f}")

                if pct_iva == Decimal("0"):
                    base_exenta += tot_linea
                else:
                    base_imponible += tot_linea
                    iva_linea = redondear(tot_linea * pct_iva / Decimal("100"))
                    total_iva += iva_linea
                    clave = pct_iva.normalize()
                    if clave in cuotas_iva:
                        cuotas_iva[clave] += iva_linea

                if pct_re > Decimal("0"):
                    total_re += redondear(tot_linea * pct_re / Decimal("100"))
        finally:
            self.tabla.blockSignals(False)

        total_albaran = redondear(base_imponible + base_exenta + total_iva + total_re)

        self.txt_base_exenta.setText(fmt_euro(base_exenta))
        self.txt_base_imp.setText(fmt_euro(base_imponible))
        self.txt_iva_4.setText(fmt_euro(cuotas_iva[Decimal("4")]))
        self.txt_iva_5.setText(fmt_euro(cuotas_iva[Decimal("5")]))
        self.txt_iva_10.setText(fmt_euro(cuotas_iva[Decimal("10")]))
        self.txt_iva_21.setText(fmt_euro(cuotas_iva[Decimal("21")]))
        self.txt_total_re.setText(fmt_euro(total_re))
        self.txt_total_albaran.setText(fmt_euro(total_albaran))

        return {
            "base_exenta": base_exenta,
            "base_imponible": base_imponible,
            "total_iva": total_iva,
            "total_re": total_re,
            "total_albaran": total_albaran,
        }

    # --- CRUD POSTGRESQL ---

    def recargar_lista(self):
        with SessionLocal() as db:
            filas = db.query(AlbaranCompra.id).order_by(AlbaranCompra.id.asc()).all()
            self.lista_ids = [f[0] for f in filas]

    def cargar_por_indice(self, indice: int):
        if not self.lista_ids or indice < 0 or indice >= len(self.lista_ids):
            return
        self.indice_actual = indice
        alb_id = self.lista_ids[indice]

        with SessionLocal() as db:
            a = db.get(AlbaranCompra, alb_id)
            if not a:
                return
            self.albaran_actual_id = a.id
            self.txt_serie.setText(a.serie)
            self.txt_numero.setText(str(a.numero))
            self.date_fecha.setDate(QDate(a.fecha.year, a.fecha.month, a.fecha.day))
            self.txt_num_doc.setText(a.num_documento or "")
            self.cmb_facturar.setCurrentText("SI" if a.facturar else "NO")

            if a.factura:
                self.lbl_factura_vinculada.setText(f"Factura nº {a.factura.numero}/{a.factura.serie}")
                self.lbl_factura_vinculada.setStyleSheet(
                    "background-color: #1f4d2e; color: #c8f7d6; font-weight: bold; padding: 5px; border: 1px solid #2e7d47;"
                )
            else:
                self.lbl_factura_vinculada.setText("Sin facturar")
                self.lbl_factura_vinculada.setStyleSheet(
                    "background-color: #252526; color: #aaa; padding: 5px; border: 1px solid #444;"
                )

            self._rellenar_datos_proveedor(a.proveedor)

            self.tabla.setRowCount(0)
            for l in a.lineas:
                self.agregar_linea(
                    art=l.articulo or "",
                    desc=l.descripcion,
                    cant=f"{l.cantidad:.2f}",
                    precio=f"{l.precio:.2f}",
                    dto=f"{l.porcentaje_dto:.2f}",
                    iva=f"{l.porcentaje_iva:.2f}",
                    re=f"{l.porcentaje_re:.2f}"
                )

            nombre = a.proveedor.razon_social if a.proveedor else "Sin proveedor"
            self.lbl_banner.setText(f"Albarán Compra {a.serie} {a.numero:08d}: {nombre}")
            self._notificar(f"Albarán de compra {indice + 1} de {len(self.lista_ids)}")

    def anterior(self):
        if self.indice_actual > 0:
            self.cargar_por_indice(self.indice_actual - 1)

    def siguiente(self):
        if self.indice_actual < len(self.lista_ids) - 1:
            self.cargar_por_indice(self.indice_actual + 1)

    def nuevo(self):
        self.albaran_actual_id = None
        serie = SERIE_DEFECTO
        with SessionLocal() as db:
            ultimo = db.query(func.max(AlbaranCompra.numero)).filter(AlbaranCompra.serie == serie).scalar()
        siguiente_num = (ultimo or 0) + 1

        self.txt_serie.setText(serie)
        self.txt_numero.setText(str(siguiente_num))
        self.date_fecha.setDate(QDate.currentDate())
        self.txt_num_doc.clear()
        self.cmb_facturar.setCurrentText("SI")
        self.lbl_factura_vinculada.setText("Sin facturar")
        self.lbl_factura_vinculada.setStyleSheet(
            "background-color: #252526; color: #aaa; padding: 5px; border: 1px solid #444;"
        )
        self.txt_cod_prov.clear()
        self._rellenar_datos_proveedor(None)
        self.tabla.setRowCount(0)
        self.agregar_linea()
        self.lbl_banner.setText(f"Albarán Compra {serie} {siguiente_num:08d}: (Nuevo)")
        self._notificar("Nuevo albarán de compra listo.")

    def guardar(self):
        if not self.proveedor_actual_id:
            QMessageBox.warning(self, "Falta proveedor", "Selecciona un proveedor con 🔍 antes de guardar.")
            return
        if not self.txt_numero.text().strip().isdigit():
            QMessageBox.warning(self, "Número inválido", "El número debe ser un entero.")
            return

        tot = self.recalcular_totales()

        with SessionLocal() as db:
            if self.albaran_actual_id is None:
                a = AlbaranCompra()
                db.add(a)
            else:
                a = db.get(AlbaranCompra, self.albaran_actual_id)

            a.serie = self.txt_serie.text().strip() or "SERIE_DEFECTO"
            a.numero = int(self.txt_numero.text().strip())
            a.fecha = self.date_fecha.date().toPython()
            a.num_documento = self.txt_num_doc.text().strip()
            a.proveedor_id = self.proveedor_actual_id
            a.facturar = (self.cmb_facturar.currentText().strip().upper() == "SI")

            for clave, valor in tot.items():
                setattr(a, clave, valor)

            a.lineas.clear()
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

                a.lineas.append(AlbaranCompraLinea(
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
            db.refresh(a)
            guardado_id = a.id

        self.recargar_lista()
        self.cargar_por_indice(self.lista_ids.index(guardado_id))
        self._notificar(f"Albarán de compra {a.serie}/{a.numero} guardado correctamente")

    def borrar(self):
        if self.albaran_actual_id is None:
            return
        resp = QMessageBox.question(
            self, "Confirmar borrado", "¿Seguro que quieres borrar este albarán de compra?",
            QMessageBox.Yes | QMessageBox.No
        )
        if resp != QMessageBox.Yes:
            return
        with SessionLocal() as db:
            a = db.get(AlbaranCompra, self.albaran_actual_id)
            if a:
                db.delete(a)
                db.commit()
        self.recargar_lista()
        if self.lista_ids:
            self.cargar_por_indice(min(self.indice_actual, len(self.lista_ids) - 1))
        else:
            self.nuevo()
        self._notificar("Albarán de compra eliminado")

    def buscar(self):
        texto, ok = QInputDialog.getText(
            self, "Buscar albarán de compra", "Introduce Nº interno o Nº documento del proveedor:"
        )
        if not ok or not texto.strip():
            return
        t = texto.strip()
        with SessionLocal() as db:
            filtro = AlbaranCompra.num_documento.ilike(f"%{t}%")
            if t.isdigit():
                filtro = or_(filtro, AlbaranCompra.numero == int(t))
            a = db.query(AlbaranCompra).filter(filtro).first()

        if a and a.id in self.lista_ids:
            self.cargar_por_indice(self.lista_ids.index(a.id))
        else:
            QMessageBox.information(self, "Sin resultados", f"No se encontró ningún albarán de compra con '{t}'.")