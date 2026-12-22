from config import SERIE_DEFECTO
import hashlib
from pdf_generator import generar_pdf_factura
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QGroupBox,
    QLabel, QLineEdit, QDateEdit, QComboBox, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox, QInputDialog
)
from PySide6.QtCore import Qt, QDate
from sqlalchemy import func
from database import (
    SessionLocal, Cliente, Presupuesto, FacturaVenta, FacturaVentaLinea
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


class FacturasVentaView(QWidget):
    def __init__(self, status_callback=None):
        super().__init__()
        self.status_callback = status_callback
        self.factura_actual_id = None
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
        self.lbl_banner = QLabel("Factura: (Nueva)")
        self.lbl_banner.setStyleSheet(
            "background-color: #4a4563; color: white; font-weight: bold; "
            "padding: 6px 12px; font-size: 13px;"
        )
        layout_principal.addWidget(self.lbl_banner)

        # --- CABECERA ---
        layout_cab = QHBoxLayout()

        # Bloque izquierdo: Serie, Número, Fecha y Cliente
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

        # Bloque derecho: Cobro y Referencia
        grp_der = QGroupBox()
        grid_der = QGridLayout(grp_der)

        self.cmb_forma_cobro = QComboBox()
        self.cmb_forma_cobro.setEditable(True)
        self.cmb_forma_cobro.addItems(["TRANSFERENCIA", "GIRO", "RECIBO DOMICILIADO", "CONTADO", "PAGARÉ"])

        self.cmb_plazo_cobro = QComboBox()
        self.cmb_plazo_cobro.setEditable(True)
        self.cmb_plazo_cobro.addItems(["AL CONTADO", "15 DIAS", "30 DIAS", "60 DIAS", "90 DIAS"])

        self.txt_referencia = QLineEdit()

        grid_der.addWidget(QLabel("Forma de cobro:"), 0, 0)
        grid_der.addWidget(self.cmb_forma_cobro, 0, 1)
        grid_der.addWidget(QLabel("Plazo de cobro:"), 1, 0)
        grid_der.addWidget(self.cmb_plazo_cobro, 1, 1)
        grid_der.addWidget(QLabel("Su referencia:"), 2, 0)
        grid_der.addWidget(self.txt_referencia, 2, 1)

        layout_cab.addWidget(grp_izq, stretch=3)
        layout_cab.addWidget(grp_der, stretch=1)
        layout_principal.addLayout(layout_cab)

        # --- BARRA DE LÍNEAS + IMPORTAR PRESUPUESTO ---
        barra_lineas = QHBoxLayout()
        btn_add = QPushButton("+ Añadir línea")
        btn_add.clicked.connect(lambda: self.agregar_linea())
        btn_del = QPushButton("- Quitar línea")
        btn_del.clicked.connect(self.quitar_linea)
        btn_importar = QPushButton("Importar desde Presupuesto...")
        btn_importar.clicked.connect(self.importar_desde_presupuesto)

        barra_lineas.addWidget(btn_add)
        barra_lineas.addWidget(btn_del)
        barra_lineas.addSpacing(20)
        barra_lineas.addWidget(btn_importar)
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

        # --- PIE FISCAL COMPLETO (replicando tu plantilla) ---
        grp_pie = QGroupBox("Desglose fiscal y totales")
        grid_pie = QGridLayout(grp_pie)

        # Campos editables del pie
        self.txt_pct_dto = QLineEdit("0,00")
        self.txt_pct_irpf = QLineEdit("0,00")
        self.txt_pct_garantia = QLineEdit("0,00")
        self.txt_suplidos = QLineEdit("0,00")
        for ed in [self.txt_pct_dto, self.txt_pct_irpf, self.txt_pct_garantia, self.txt_suplidos]:
            ed.setAlignment(Qt.AlignRight)
            ed.setMaximumWidth(100)
            ed.editingFinished.connect(self.recalcular_totales)

        # Campos calculados (solo lectura)
        self.txt_suma = self._crear_campo_ro()
        self.txt_imp_dto = self._crear_campo_ro()
        self.txt_base_imp = self._crear_campo_ro()
        self.txt_base_exenta = self._crear_campo_ro()
        self.txt_iva_4 = self._crear_campo_ro()
        self.txt_iva_10 = self._crear_campo_ro()
        self.txt_iva_21 = self._crear_campo_ro()
        self.txt_iva_5 = self._crear_campo_ro()
        self.txt_total_re = self._crear_campo_ro()
        self.txt_imp_irpf = self._crear_campo_ro()
        self.txt_imp_garantia = self._crear_campo_ro()
        self.txt_total_factura = self._crear_campo_ro(estilo=ESTILO_TOTAL)

        # Columna 0-1: Suma y Dto PP
        grid_pie.addWidget(QLabel("Suma Importes:"), 0, 0)
        grid_pie.addWidget(self.txt_suma, 0, 1)
        grid_pie.addWidget(QLabel("% Dto. P.P.:"), 1, 0)
        grid_pie.addWidget(self.txt_pct_dto, 1, 1)
        grid_pie.addWidget(QLabel("Descuento P.P.:"), 2, 0)
        grid_pie.addWidget(self.txt_imp_dto, 2, 1)
        grid_pie.addWidget(QLabel("Base Exenta:"), 3, 0)
        grid_pie.addWidget(self.txt_base_exenta, 3, 1)

        # Columna 2-3: Bases y Cuotas IVA
        grid_pie.addWidget(QLabel("B. Imponible:"), 0, 2)
        grid_pie.addWidget(self.txt_base_imp, 0, 3)
        grid_pie.addWidget(QLabel("IVA 21%:"), 1, 2)
        grid_pie.addWidget(self.txt_iva_21, 1, 3)
        grid_pie.addWidget(QLabel("IVA 10%:"), 2, 2)
        grid_pie.addWidget(self.txt_iva_10, 2, 3)
        grid_pie.addWidget(QLabel("IVA 4% / 5%:"), 3, 2)
        box_iva_otros = QHBoxLayout()
        box_iva_otros.addWidget(self.txt_iva_4)
        box_iva_otros.addWidget(self.txt_iva_5)
        grid_pie.addLayout(box_iva_otros, 3, 3)

        # Columna 4-5: Retenciones (IRPF y Garantía)
        grid_pie.addWidget(QLabel("% Ret. IRPF:"), 0, 4)
        grid_pie.addWidget(self.txt_pct_irpf, 0, 5)
        grid_pie.addWidget(QLabel("Imp. Ret. IRPF:"), 1, 4)
        grid_pie.addWidget(self.txt_imp_irpf, 1, 5)
        grid_pie.addWidget(QLabel("% Ret. Garantía:"), 2, 4)
        grid_pie.addWidget(self.txt_pct_garantia, 2, 5)
        grid_pie.addWidget(QLabel("Imp. Ret. Garan.:"), 3, 4)
        grid_pie.addWidget(self.txt_imp_garantia, 3, 5)

        # Columna 6-7: R.E., Suplidos y Total Factura
        grid_pie.addWidget(QLabel("Total Cuotas R.E.:"), 0, 6)
        grid_pie.addWidget(self.txt_total_re, 0, 7)
        grid_pie.addWidget(QLabel("Suplidos:"), 1, 6)
        grid_pie.addWidget(self.txt_suplidos, 1, 7)
        grid_pie.addWidget(QLabel("TOTAL FACTURA:"), 3, 6)
        grid_pie.addWidget(self.txt_total_factura, 3, 7)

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

    def _rellenar_datos_cliente(self, c: Cliente | None, actualizar_cobro: bool = True):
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
        if actualizar_cobro:
            self.cmb_forma_cobro.setCurrentText(c.forma_cobro_defecto or "TRANSFERENCIA")
            self.cmb_plazo_cobro.setCurrentText(c.plazo_cobro_defecto or "15 DIAS")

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
            self, "Importar presupuesto", "Elige el presupuesto a facturar:", opciones, 0, False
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
        self._notificar(f"Datos importados desde Presupuesto {p.serie}/{p.numero}. Pulsa Guardar para emitir.")

    # --- LÍNEAS Y CÁLCULO FISCAL ---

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
        pct_dto = a_decimal(self.txt_pct_dto.text())
        factor_dto = Decimal("1") - (pct_dto / Decimal("100"))

        suma_importes = Decimal("0.00")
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
                suma_importes += tot_linea

                item_tot = self.tabla.item(fila, 3)
                if item_tot:
                    item_tot.setText(f"{tot_linea:.2f}")

                base_linea = redondear(tot_linea * factor_dto)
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

        importe_dto = redondear(suma_importes - (base_imponible + base_exenta))
        base_total = base_imponible + base_exenta

        pct_irpf = a_decimal(self.txt_pct_irpf.text())
        imp_irpf = redondear(base_total * pct_irpf / Decimal("100"))

        pct_garantia = a_decimal(self.txt_pct_garantia.text())
        imp_garantia = redondear(base_total * pct_garantia / Decimal("100"))

        suplidos = redondear(a_decimal(self.txt_suplidos.text()))
        total_factura = redondear(
            base_total + total_iva + total_re - imp_irpf - imp_garantia + suplidos
        )

        # Pintar resultados en pantalla
        self.txt_suma.setText(fmt_euro(suma_importes))
        self.txt_imp_dto.setText(fmt_euro(importe_dto))
        self.txt_base_imp.setText(fmt_euro(base_imponible))
        self.txt_base_exenta.setText(fmt_euro(base_exenta))
        self.txt_iva_4.setText(fmt_euro(cuotas_iva[Decimal("4")]))
        self.txt_iva_5.setText(fmt_euro(cuotas_iva[Decimal("5")]))
        self.txt_iva_10.setText(fmt_euro(cuotas_iva[Decimal("10")]))
        self.txt_iva_21.setText(fmt_euro(cuotas_iva[Decimal("21")]))
        self.txt_total_re.setText(fmt_euro(total_re))
        self.txt_imp_irpf.setText(fmt_euro(imp_irpf))
        self.txt_imp_garantia.setText(fmt_euro(imp_garantia))
        self.txt_total_factura.setText(fmt_euro(total_factura))

        return {
            "suma_importes": suma_importes,
            "pct_dto_pp": pct_dto,
            "importe_dto_pp": importe_dto,
            "base_imponible": base_imponible,
            "base_exenta": base_exenta,
            "total_iva": total_iva,
            "total_re": total_re,
            "pct_ret_irpf": pct_irpf,
            "importe_ret_irpf": imp_irpf,
            "pct_ret_garantia": pct_garantia,
            "importe_ret_garantia": imp_garantia,
            "suplidos": suplidos,
            "total_factura": total_factura,
        }

    # --- CRUD POSTGRESQL ---

    def recargar_lista(self):
        with SessionLocal() as db:
            filas = db.query(FacturaVenta.id).order_by(FacturaVenta.id.asc()).all()
            self.lista_ids = [f[0] for f in filas]

    def cargar_por_indice(self, indice: int):
        if not self.lista_ids or indice < 0 or indice >= len(self.lista_ids):
            return
        self.indice_actual = indice
        fac_id = self.lista_ids[indice]

        with SessionLocal() as db:
            f = db.get(FacturaVenta, fac_id)
            if not f:
                return
            self.factura_actual_id = f.id
            self.txt_serie.setText(f.serie)
            self.txt_numero.setText(str(f.numero))
            self.date_fecha.setDate(QDate(f.fecha.year, f.fecha.month, f.fecha.day))
            self.cmb_forma_cobro.setCurrentText(f.forma_cobro or "TRANSFERENCIA")
            self.cmb_plazo_cobro.setCurrentText(f.plazo_cobro or "15 DIAS")
            self.txt_referencia.setText(f.su_referencia or "")

            self.txt_pct_dto.setText(fmt_euro(f.pct_dto_pp or Decimal("0")))
            self.txt_pct_irpf.setText(fmt_euro(f.pct_ret_irpf or Decimal("0")))
            self.txt_pct_garantia.setText(fmt_euro(f.pct_ret_garantia or Decimal("0")))
            self.txt_suplidos.setText(fmt_euro(f.suplidos or Decimal("0")))

            self._rellenar_datos_cliente(f.cliente, actualizar_cobro=False)

            self.tabla.setRowCount(0)
            for l in f.lineas:
                self.agregar_linea(
                    desc=l.descripcion,
                    cant=f"{l.cantidad:.2f}",
                    precio=f"{l.precio:.2f}",
                    iva=f"{l.porcentaje_iva:.2f}",
                    re=f"{l.porcentaje_re:.2f}"
                )

            nombre = f.cliente.razon_social if f.cliente else "Sin cliente"
            self.lbl_banner.setText(f"Factura {f.serie} {f.numero:08d}: {nombre}")
            self._notificar(f"Factura {indice + 1} de {len(self.lista_ids)}")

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
            ultimo = db.query(func.max(FacturaVenta.numero)).filter(FacturaVenta.serie == serie).scalar()
        siguiente_num = (ultimo or 0) + 1

        self.txt_serie.setText(serie)
        self.txt_numero.setText(str(siguiente_num))
        self.date_fecha.setDate(QDate.currentDate())
        self.cmb_forma_cobro.setCurrentText("TRANSFERENCIA")
        self.cmb_plazo_cobro.setCurrentText("15 DIAS")
        self.txt_referencia.clear()
        self.txt_pct_dto.setText("0,00")
        self.txt_pct_irpf.setText("0,00")
        self.txt_pct_garantia.setText("0,00")
        self.txt_suplidos.setText("0,00")
        self.txt_cod_cliente.clear()
        self._rellenar_datos_cliente(None, actualizar_cobro=False)
        self.tabla.setRowCount(0)
        self.agregar_linea()
        self.lbl_banner.setText(f"Factura {serie} {siguiente_num:08d}: (Nueva)")
        self._notificar("Nueva factura lista. Puedes elegir cliente o importar desde Presupuesto.")

    def guardar(self):
        if not self.cliente_actual_id:
            QMessageBox.warning(self, "Falta cliente", "Selecciona un cliente con 🔍 antes de guardar.")
            return
        if not self.txt_numero.text().strip().isdigit():
            QMessageBox.warning(self, "Número inválido", "El número de factura debe ser un entero.")
            return

        tot = self.recalcular_totales()
        qdate = self.date_fecha.date()

        with SessionLocal() as db:
            if self.factura_actual_id is None:
                f = FacturaVenta()
                # Encadenar huella con la última factura guardada
                ultima = db.query(FacturaVenta).order_by(FacturaVenta.id.desc()).first()
                f.hash_anterior = ultima.hash_actual if ultima and ultima.hash_actual else ""
                db.add(f)
            else:
                f = db.get(FacturaVenta, self.factura_actual_id)

            f.serie = self.txt_serie.text().strip() or "SERIE_DEFECTO"
            f.numero = int(self.txt_numero.text().strip())
            f.fecha = qdate.toPython()
            f.cliente_id = self.cliente_actual_id
            f.forma_cobro = self.cmb_forma_cobro.currentText().strip()
            f.plazo_cobro = self.cmb_plazo_cobro.currentText().strip()
            f.su_referencia = self.txt_referencia.text().strip()

            for clave, valor in tot.items():
                setattr(f, clave, valor)

            # Huella SHA-256 básica (base preparada para Veri*factu)
            cadena_hash = f"{f.serie}|{f.numero}|{f.fecha}|{f.cliente_id}|{f.total_factura}|{f.hash_anterior}"
            f.hash_actual = hashlib.sha256(cadena_hash.encode("utf-8")).hexdigest()

            f.lineas.clear()
            for fila in range(self.tabla.rowCount()):
                desc = (self.tabla.item(fila, 0).text() if self.tabla.item(fila, 0) else "").strip()
                if not desc:
                    continue
                cant = a_decimal(self.tabla.item(fila, 1).text() if self.tabla.item(fila, 1) else "1")
                precio = a_decimal(self.tabla.item(fila, 2).text() if self.tabla.item(fila, 2) else "0")
                pct_iva = a_decimal(self.tabla.item(fila, 4).text() if self.tabla.item(fila, 4) else "21")
                pct_re = a_decimal(self.tabla.item(fila, 5).text() if self.tabla.item(fila, 5) else "0")
                f.lineas.append(FacturaVentaLinea(
                    orden=fila + 1,
                    descripcion=desc,
                    cantidad=cant,
                    precio=precio,
                    porcentaje_iva=pct_iva,
                    porcentaje_re=pct_re,
                    total_linea=redondear(cant * precio)
                ))

            db.commit()
            db.refresh(f)
            guardado_id = f.id

        self.recargar_lista()
        self.cargar_por_indice(self.lista_ids.index(guardado_id))
        self._notificar(f"Factura {f.serie}/{f.numero} guardada correctamente en PostgreSQL")

    def borrar(self):
        if self.factura_actual_id is None:
            return
        with SessionLocal() as db:
            actual = db.get(FacturaVenta, self.factura_actual_id)
            estado_bd = (actual.estado if actual else "") or "BORRADOR"
        if estado_bd.strip().upper() != "BORRADOR":
            QMessageBox.warning(
                self, "Factura bloqueada",
                "Esta factura ya no se puede borrar. "
                "Una factura emitida debe anularse con una factura rectificativa."
            )
            return
        resp = QMessageBox.question(
            self, "Confirmar borrado", "¿Seguro que quieres borrar este borrador de factura?",
            QMessageBox.Yes | QMessageBox.No
        )
        if resp != QMessageBox.Yes:
            return
        with SessionLocal() as db:
            f = db.get(FacturaVenta, self.factura_actual_id)
            if f:
                db.delete(f)
                db.commit()
        self.recargar_lista()
        if self.lista_ids:
            self.cargar_por_indice(min(self.indice_actual, len(self.lista_ids) - 1))
        else:
            self.nuevo()
        self._notificar("Borrador de factura eliminado")

    def buscar(self):
        texto, ok = QInputDialog.getText(self, "Buscar factura", "Introduce el número de factura:")
        if not ok or not texto.strip().isdigit():
            return
        with SessionLocal() as db:
            f = db.query(FacturaVenta).filter(FacturaVenta.numero == int(texto.strip())).first()
        if f and f.id in self.lista_ids:
            self.cargar_por_indice(self.lista_ids.index(f.id))
        else:
            QMessageBox.information(self, "Sin resultados", f"No existe la factura nº {texto}.")
    def imprimir(self):
        if self.factura_actual_id is None:
            QMessageBox.warning(self, "Sin guardar", "Guarda primero la factura antes de imprimir.")
            return
        with SessionLocal() as db:
            f = db.get(FacturaVenta, self.factura_actual_id)
            if f:
                ruta = generar_pdf_factura(f)
                self._notificar(f"PDF generado: {ruta}")        