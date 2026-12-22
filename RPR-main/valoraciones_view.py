import hashlib
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QGroupBox,
    QLabel, QLineEdit, QDateEdit, QComboBox, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox, QInputDialog
)
from PySide6.QtCore import Qt, QDate
from sqlalchemy import func
from database import (
    SessionLocal, Cliente, Presupuesto, Valoracion, ValoracionLinea,
    FacturaVenta, FacturaVentaLinea
)
from pdf_generator import generar_pdf_valoracion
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


class ValoracionesView(QWidget):
    def __init__(self, status_callback=None):
        super().__init__()
        self.status_callback = status_callback
        self.valoracion_actual_id = None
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
        self.lbl_banner = QLabel("Valoración: (Nueva)")
        self.lbl_banner.setStyleSheet(
            "background-color: #4a4563; color: white; font-weight: bold; "
            "padding: 6px 12px; font-size: 13px;"
        )
        layout_principal.addWidget(self.lbl_banner)

        # --- CABECERA ---
        layout_cab = QHBoxLayout()

        grp_izq = QGroupBox()
        grid_izq = QGridLayout(grp_izq)

        self.txt_serie = QLineEdit(SERIE_DEFECTO)
        self.txt_serie.setMaximumWidth(70)
        self.txt_numero = QLineEdit()
        self.txt_numero.setMaximumWidth(90)
        self.date_fecha = QDateEdit(QDate.currentDate())
        self.date_fecha.setCalendarPopup(True)
        self.date_fecha.setDisplayFormat("dd-MM-yyyy")

        self.cmb_facturar = QComboBox()
        self.cmb_facturar.addItems(["SI", "NO"])
        self.cmb_facturar.setMaximumWidth(65)

        self.txt_cod_cliente = QLineEdit()
        self.txt_cod_cliente.setMaximumWidth(70)
        self.txt_cod_cliente.editingFinished.connect(self._cargar_cliente_por_codigo)
        btn_buscar_cli = QPushButton("🔍")
        btn_buscar_cli.setMaximumWidth(32)
        btn_buscar_cli.setToolTip("Seleccionar cliente")
        btn_buscar_cli.clicked.connect(self._seleccionar_cliente)

        self.txt_nombre_cli = QLineEdit()
        self.txt_domicilio = QLineEdit()
        self.txt_cp = QLineEdit()
        self.txt_cp.setMaximumWidth(80)
        self.txt_poblacion = QLineEdit()
        self.txt_provincia = QLineEdit()
        self.txt_dni = QLineEdit()

        for campo_ro in [
            self.txt_nombre_cli, self.txt_domicilio, self.txt_cp,
            self.txt_poblacion, self.txt_provincia, self.txt_dni
        ]:
            campo_ro.setReadOnly(True)
            campo_ro.setStyleSheet(ESTILO_RO)

        grid_izq.addWidget(QLabel("Serie:"), 0, 0)
        grid_izq.addWidget(self.txt_serie, 0, 1)
        grid_izq.addWidget(QLabel("Número:"), 0, 2)
        grid_izq.addWidget(self.txt_numero, 0, 3)
        grid_izq.addWidget(QLabel("Fecha:"), 0, 4)
        grid_izq.addWidget(self.date_fecha, 0, 5)
        grid_izq.addWidget(QLabel("¿Facturar?:"), 0, 6)
        grid_izq.addWidget(self.cmb_facturar, 0, 7)

        box_cod = QHBoxLayout()
        box_cod.addWidget(btn_buscar_cli)
        box_cod.addWidget(self.txt_cod_cliente)
        grid_izq.addWidget(QLabel("Código:"), 1, 0)
        grid_izq.addLayout(box_cod, 1, 1)
        grid_izq.addWidget(QLabel("Cliente:"), 1, 2)
        grid_izq.addWidget(self.txt_nombre_cli, 1, 3, 1, 5)

        grid_izq.addWidget(QLabel("Domicilio:"), 2, 0)
        grid_izq.addWidget(self.txt_domicilio, 2, 1, 1, 7)

        grid_izq.addWidget(QLabel("C. Postal:"), 3, 0)
        grid_izq.addWidget(self.txt_cp, 3, 1)
        grid_izq.addWidget(QLabel("Población:"), 3, 2)
        grid_izq.addWidget(self.txt_poblacion, 3, 3)
        grid_izq.addWidget(QLabel("Provincia:"), 3, 4)
        grid_izq.addWidget(self.txt_provincia, 3, 5)
        grid_izq.addWidget(QLabel("DNI/CIF:"), 3, 6)
        grid_izq.addWidget(self.txt_dni, 3, 7)

        # Bloque derecho: Su referencia, En papel y vínculo a factura
        grp_der = QGroupBox()
        layout_der = QVBoxLayout(grp_der)
        self.txt_referencia = QLineEdit()
        self.cmb_en_papel = QComboBox()
        self.cmb_en_papel.setEditable(True)
        self.cmb_en_papel.addItems(["PENDIENTE", "LISTADO", "ENVIADO"])

        self.lbl_factura_vinculada = QLabel("Sin facturar")
        self.lbl_factura_vinculada.setAlignment(Qt.AlignCenter)
        self.lbl_factura_vinculada.setStyleSheet(
            "background-color: #252526; color: #aaa; padding: 5px; border: 1px solid #444;"
        )

        layout_der.addWidget(QLabel("Su referencia:"))
        layout_der.addWidget(self.txt_referencia)
        layout_der.addWidget(QLabel("En papel:"))
        layout_der.addWidget(self.cmb_en_papel)
        layout_der.addSpacing(6)
        layout_der.addWidget(self.lbl_factura_vinculada)
        layout_der.addStretch()

        layout_cab.addWidget(grp_izq, stretch=3)
        layout_cab.addWidget(grp_der, stretch=1)
        layout_principal.addLayout(layout_cab)

        # --- BARRA DE ACCIONES DE LÍNEAS Y CONVERSIÓN ---
        barra_lineas = QHBoxLayout()
        btn_add = QPushButton("+ Añadir línea")
        btn_add.clicked.connect(lambda: self.agregar_linea())
        btn_del = QPushButton("- Quitar línea")
        btn_del.clicked.connect(self.quitar_linea)
        btn_importar = QPushButton("Importar desde Presupuesto...")
        btn_importar.clicked.connect(self.importar_desde_presupuesto)
        btn_hacer_fra = QPushButton("Hacer factura")
        btn_hacer_fra.setStyleSheet("background-color: #2e6b3e; color: white; font-weight: bold; padding: 4px 12px;")
        btn_hacer_fra.clicked.connect(self.hacer_factura)

        barra_lineas.addWidget(btn_add)
        barra_lineas.addWidget(btn_del)
        barra_lineas.addSpacing(20)
        barra_lineas.addWidget(btn_importar)
        barra_lineas.addWidget(btn_hacer_fra)
        barra_lineas.addStretch()
        layout_principal.addLayout(barra_lineas)

        # --- TABLA DE LÍNEAS ---
        self.tabla = QTableWidget(0, 6)
        self.tabla.setHorizontalHeaderLabels(["Descripción", "Cantidad", "Precio", "Total", "%IVA", "%RE"])
        header = self.tabla.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        for col, ancho in [(1, 90), (2, 100), (3, 105), (4, 75), (5, 75)]:
            header.setSectionResizeMode(col, QHeaderView.Fixed)
            self.tabla.setColumnWidth(col, ancho)
        self.tabla.cellChanged.connect(self._on_celda_cambiada)
        layout_principal.addWidget(self.tabla, stretch=1)

        # --- PIE FISCAL ---
        grp_pie = QGroupBox("Resumen e impuestos")
        grid_pie = QGridLayout(grp_pie)

        self.txt_suplidos = QLineEdit("0,00")
        self.txt_suplidos.setAlignment(Qt.AlignRight)
        self.txt_suplidos.setMaximumWidth(120)
        self.txt_suplidos.editingFinished.connect(self.recalcular_totales)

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
        grid_pie.addWidget(QLabel("Suplidos:"), 1, 4)
        grid_pie.addWidget(self.txt_suplidos, 1, 5)
        grid_pie.addWidget(QLabel("TOTAL ALBARÁN:"), 3, 4)
        grid_pie.addWidget(self.txt_total_albaran, 3, 5)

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

    # --- CLIENTE E IMPORTACIÓN ---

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

    def importar_desde_presupuesto(self):
        with SessionLocal() as db:
            presupuestos = db.query(Presupuesto).order_by(Presupuesto.id.desc()).all()
            if not presupuestos:
                QMessageBox.information(self, "Sin presupuestos", "No hay presupuestos guardados para importar.")
                return
            opciones = [
                f"{p.id} | {p.serie}/{p.numero} - "
                f"{p.cliente.razon_social if p.cliente else 'Sin cliente'} ({p.total_presupuesto:.2f} €)"
                for p in presupuestos
            ]

        eleccion, ok = QInputDialog.getItem(
            self, "Importar presupuesto", "Elige el presupuesto:", opciones, 0, False
        )
        if not ok or not eleccion:
            return

        pres_id = int(eleccion.split(" | ")[0])
        self.nuevo()
        with SessionLocal() as db:
            p = db.get(Presupuesto, pres_id)
            if not p:
                return
            self._rellenar_datos_cliente(p.cliente)
            self.txt_referencia.setText(f"Presupuesto {p.serie}/{p.numero}")
            self.tabla.setRowCount(0)
            for l in p.lineas:
                self.agregar_linea(
                    desc=l.descripcion,
                    cant=f"{l.cantidad:.2f}",
                    precio=f"{l.precio:.2f}",
                    iva=f"{l.porcentaje_iva:.2f}",
                    re="0.00"
                )
        self._notificar(f"Importado desde Presupuesto {p.serie}/{p.numero}. Pulsa Guardar.")

    def hacer_factura(self):
        if self.valoracion_actual_id is None:
            QMessageBox.warning(self, "Sin guardar", "Guarda primero la valoración antes de convertirla en factura.")
            return

        with SessionLocal() as db:
            v = db.get(Valoracion, self.valoracion_actual_id)
            if not v or not v.cliente_id:
                QMessageBox.warning(self, "Falta cliente", "La valoración debe tener un cliente asignado.")
                return
            if v.factura_id:
                QMessageBox.information(
                    self, "Ya facturada",
                    f"Esta valoración ya generó la factura {v.factura.serie}/{v.factura.numero}."
                )
                return

            ultimo = db.query(func.max(FacturaVenta.numero)).filter(FacturaVenta.serie == v.serie).scalar()
            siguiente_num = (ultimo or 0) + 1
            ultima = db.query(FacturaVenta).order_by(FacturaVenta.id.desc()).first()
            hash_ant = ultima.hash_actual if ultima and ultima.hash_actual else ""

            f = FacturaVenta(
                serie=v.serie,
                numero=siguiente_num,
                fecha=QDate.currentDate().toPython(),
                cliente_id=v.cliente_id,
                forma_cobro=v.cliente.forma_cobro_defecto if v.cliente else "TRANSFERENCIA",
                plazo_cobro=v.cliente.plazo_cobro_defecto if v.cliente else "15 DIAS",
                su_referencia=f"Valoración {v.serie}/{v.numero}",
                estado="BORRADOR",
                suma_importes=v.base_imponible + v.base_exenta,
                base_imponible=v.base_imponible,
                base_exenta=v.base_exenta,
                total_iva=v.total_iva,
                total_re=v.total_re,
                suplidos=v.suplidos,
                total_factura=v.total_albaran,
                hash_anterior=hash_ant,
            )
            cadena = f"{f.serie}|{f.numero}|{f.fecha}|{f.cliente_id}|{f.total_factura}|{f.hash_anterior}"
            f.hash_actual = hashlib.sha256(cadena.encode("utf-8")).hexdigest()

            for l in v.lineas:
                f.lineas.append(FacturaVentaLinea(
                    orden=l.orden,
                    descripcion=l.descripcion,
                    cantidad=l.cantidad,
                    precio=l.precio,
                    porcentaje_iva=l.porcentaje_iva,
                    porcentaje_re=l.porcentaje_re,
                    total_linea=l.total_linea
                ))

            db.add(f)
            db.flush()
            v.factura_id = f.id
            v.facturar = False
            db.commit()
            num_generado = f"{f.serie}/{f.numero}"

        self.cargar_por_indice(self.indice_actual)
        QMessageBox.information(
            self, "Factura generada",
            f"Se ha creado la factura {num_generado}.\n"
            "Puedes abrirla, revisarla o imprimirla desde el módulo Facturas Venta."
        )

    # --- LÍNEAS Y CÁLCULOS ---

    def agregar_linea(self, desc="", cant="1.00", precio="0.00", iva="21.00", re="0.00"):
        self.tabla.blockSignals(True)
        try:
            fila = self.tabla.rowCount()
            self.tabla.insertRow(fila)

            it_desc = QTableWidgetItem(desc)
            it_cant = QTableWidgetItem(cant)
            it_precio = QTableWidgetItem(precio)
            tot = redondear(a_decimal(cant) * a_decimal(precio))
            it_tot = QTableWidgetItem(f"{tot:.2f}")
            it_tot.setFlags(it_tot.flags() & ~Qt.ItemIsEditable)
            it_iva = QTableWidgetItem(iva)
            it_re = QTableWidgetItem(re)

            for it in [it_cant, it_precio, it_tot, it_iva, it_re]:
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

            self.tabla.setItem(fila, 0, it_desc)
            self.tabla.setItem(fila, 1, it_cant)
            self.tabla.setItem(fila, 2, it_precio)
            self.tabla.setItem(fila, 3, it_tot)
            self.tabla.setItem(fila, 4, it_iva)
            self.tabla.setItem(fila, 5, it_re)
        finally:
            self.tabla.blockSignals(False)
        self.recalcular_totales()

    def quitar_linea(self):
        fila = self.tabla.currentRow()
        if fila >= 0:
            self.tabla.removeRow(fila)
            self.recalcular_totales()

    def _on_celda_cambiada(self, fila: int, col: int):
        if col in (1, 2, 4, 5):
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
                cant = a_decimal(self.tabla.item(fila, 1).text() if self.tabla.item(fila, 1) else "0")
                precio = a_decimal(self.tabla.item(fila, 2).text() if self.tabla.item(fila, 2) else "0")
                pct_iva = a_decimal(self.tabla.item(fila, 4).text() if self.tabla.item(fila, 4) else "21")
                pct_re = a_decimal(self.tabla.item(fila, 5).text() if self.tabla.item(fila, 5) else "0")

                tot_linea = redondear(cant * precio)
                item_tot = self.tabla.item(fila, 3)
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

        suplidos = redondear(a_decimal(self.txt_suplidos.text()))
        total_albaran = redondear(base_imponible + base_exenta + total_iva + total_re + suplidos)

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
            "suplidos": suplidos,
            "total_albaran": total_albaran,
        }

    # --- CRUD POSTGRESQL ---

    def recargar_lista(self):
        with SessionLocal() as db:
            filas = db.query(Valoracion.id).order_by(Valoracion.id.asc()).all()
            self.lista_ids = [f[0] for f in filas]

    def cargar_por_indice(self, indice: int):
        if not self.lista_ids or indice < 0 or indice >= len(self.lista_ids):
            return
        self.indice_actual = indice
        val_id = self.lista_ids[indice]

        with SessionLocal() as db:
            v = db.get(Valoracion, val_id)
            if not v:
                return
            self.valoracion_actual_id = v.id
            self.txt_serie.setText(v.serie)
            self.txt_numero.setText(str(v.numero))
            self.date_fecha.setDate(QDate(v.fecha.year, v.fecha.month, v.fecha.day))
            self.cmb_facturar.setCurrentText("SI" if v.facturar else "NO")
            self.txt_referencia.setText(v.su_referencia or "")
            self.cmb_en_papel.setCurrentText(v.en_papel or "PENDIENTE")
            self.txt_suplidos.setText(fmt_euro(v.suplidos or Decimal("0")))

            if v.factura:
                self.lbl_factura_vinculada.setText(f"Factura nº {v.factura.numero}/{v.factura.serie}")
                self.lbl_factura_vinculada.setStyleSheet(
                    "background-color: #1f4d2e; color: #c8f7d6; font-weight: bold; padding: 5px; border: 1px solid #2e7d47;"
                )
            else:
                self.lbl_factura_vinculada.setText("Sin facturar")
                self.lbl_factura_vinculada.setStyleSheet(
                    "background-color: #252526; color: #aaa; padding: 5px; border: 1px solid #444;"
                )

            self._rellenar_datos_cliente(v.cliente)

            self.tabla.setRowCount(0)
            for l in v.lineas:
                self.agregar_linea(
                    desc=l.descripcion,
                    cant=f"{l.cantidad:.2f}",
                    precio=f"{l.precio:.2f}",
                    iva=f"{l.porcentaje_iva:.2f}",
                    re=f"{l.porcentaje_re:.2f}"
                )

            nombre = v.cliente.razon_social if v.cliente else "Sin cliente"
            self.lbl_banner.setText(f"Valoración {v.serie} {v.numero:08d}: {nombre}")
            self._notificar(f"Valoración {indice + 1} de {len(self.lista_ids)}")

    def anterior(self):
        if self.indice_actual > 0:
            self.cargar_por_indice(self.indice_actual - 1)

    def siguiente(self):
        if self.indice_actual < len(self.lista_ids) - 1:
            self.cargar_por_indice(self.indice_actual + 1)

    def nuevo(self):
        self.valoracion_actual_id = None
        serie = self.txt_serie.text().strip() or SERIE_DEFECTO
        with SessionLocal() as db:
            ultimo = db.query(func.max(Valoracion.numero)).filter(Valoracion.serie == serie).scalar()
        siguiente_num = (ultimo or 0) + 1

        self.txt_serie.setText(serie)
        self.txt_numero.setText(str(siguiente_num))
        self.date_fecha.setDate(QDate.currentDate())
        self.cmb_facturar.setCurrentText("SI")
        self.txt_referencia.clear()
        self.cmb_en_papel.setCurrentText("PENDIENTE")
        self.txt_suplidos.setText("0,00")
        self.lbl_factura_vinculada.setText("Sin facturar")
        self.lbl_factura_vinculada.setStyleSheet(
            "background-color: #252526; color: #aaa; padding: 5px; border: 1px solid #444;"
        )
        self.txt_cod_cliente.clear()
        self._rellenar_datos_cliente(None)
        self.tabla.setRowCount(0)
        self.agregar_linea()
        self.lbl_banner.setText(f"Valoración {serie} {siguiente_num:08d}: (Nueva)")
        self._notificar("Nueva valoración lista.")

    def guardar(self):
        if not self.cliente_actual_id:
            QMessageBox.warning(self, "Falta cliente", "Selecciona un cliente con 🔍 antes de guardar.")
            return
        if not self.txt_numero.text().strip().isdigit():
            QMessageBox.warning(self, "Número inválido", "El número debe ser un entero.")
            return

        tot = self.recalcular_totales()

        with SessionLocal() as db:
            if self.valoracion_actual_id is None:
                v = Valoracion()
                db.add(v)
            else:
                v = db.get(Valoracion, self.valoracion_actual_id)

            v.serie = self.txt_serie.text().strip() or SERIE_DEFECTO
            v.numero = int(self.txt_numero.text().strip())
            v.fecha = self.date_fecha.date().toPython()
            v.cliente_id = self.cliente_actual_id
            v.facturar = (self.cmb_facturar.currentText().strip().upper() == "SI")
            v.su_referencia = self.txt_referencia.text().strip()
            v.en_papel = self.cmb_en_papel.currentText().strip()

            for clave, valor in tot.items():
                setattr(v, clave, valor)

            v.lineas.clear()
            for fila in range(self.tabla.rowCount()):
                desc = (self.tabla.item(fila, 0).text() if self.tabla.item(fila, 0) else "").strip()
                if not desc:
                    continue
                cant = a_decimal(self.tabla.item(fila, 1).text() if self.tabla.item(fila, 1) else "1")
                precio = a_decimal(self.tabla.item(fila, 2).text() if self.tabla.item(fila, 2) else "0")
                pct_iva = a_decimal(self.tabla.item(fila, 4).text() if self.tabla.item(fila, 4) else "21")
                pct_re = a_decimal(self.tabla.item(fila, 5).text() if self.tabla.item(fila, 5) else "0")
                v.lineas.append(ValoracionLinea(
                    orden=fila + 1,
                    descripcion=desc,
                    cantidad=cant,
                    precio=precio,
                    porcentaje_iva=pct_iva,
                    porcentaje_re=pct_re,
                    total_linea=redondear(cant * precio)
                ))

            db.commit()
            db.refresh(v)
            guardado_id = v.id

        self.recargar_lista()
        self.cargar_por_indice(self.lista_ids.index(guardado_id))
        self._notificar(f"Valoración {v.serie}/{v.numero} guardada correctamente")

    def borrar(self):
        if self.valoracion_actual_id is None:
            return
        resp = QMessageBox.question(
            self, "Confirmar borrado", "¿Seguro que quieres borrar esta valoración?",
            QMessageBox.Yes | QMessageBox.No
        )
        if resp != QMessageBox.Yes:
            return
        with SessionLocal() as db:
            v = db.get(Valoracion, self.valoracion_actual_id)
            if v:
                db.delete(v)
                db.commit()
        self.recargar_lista()
        if self.lista_ids:
            self.cargar_por_indice(min(self.indice_actual, len(self.lista_ids) - 1))
        else:
            self.nuevo()
        self._notificar("Valoración eliminada")

    def buscar(self):
        texto, ok = QInputDialog.getText(self, "Buscar valoración", "Introduce el número de valoración:")
        if not ok or not texto.strip().isdigit():
            return
        with SessionLocal() as db:
            v = db.query(Valoracion).filter(Valoracion.numero == int(texto.strip())).first()
        if v and v.id in self.lista_ids:
            self.cargar_por_indice(self.lista_ids.index(v.id))
        else:
            QMessageBox.information(self, "Sin resultados", f"No existe la valoración nº {texto}.")

    def imprimir(self):
        if self.valoracion_actual_id is None:
            QMessageBox.warning(self, "Sin guardar", "Guarda primero la valoración antes de imprimir.")
            return
        with SessionLocal() as db:
            v = db.get(Valoracion, self.valoracion_actual_id)
            if v:
                ruta = generar_pdf_valoracion(v)
                self._notificar(f"PDF generado: {ruta}")