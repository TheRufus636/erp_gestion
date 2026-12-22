from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLineEdit, QTableWidget,
    QTableWidgetItem, QHeaderView, QPushButton, QLabel, QAbstractItemView
)
from PySide6.QtCore import Qt
from database import (
    SessionLocal, Cliente, Proveedor, Presupuesto, Valoracion,
    FacturaVenta, AlbaranCompra, FacturaCompra
)


def _fmt_fecha(fecha) -> str:
    return fecha.strftime("%d-%m-%Y") if fecha else ""


def _fmt_num(valor) -> str:
    return f"{float(valor or 0):.2f}".replace(".", ",") + " €"


class BuscadorDialog(QDialog):
    def __init__(self, titulo: str, columnas: list[str], filas: list[tuple], parent=None):
        """
        filas: lista de tuplas (id_registro, [col1, col2, ...])
        """
        super().__init__(parent)
        self.setWindowTitle(f"Buscar - {titulo}")
        self.resize(860, 480)
        self.id_seleccionado = None
        self.total_filas = len(filas)

        layout = QVBoxLayout(self)

        # Barra de filtro en tiempo real
        self.txt_filtro = QLineEdit()
        self.txt_filtro.setPlaceholderText("Escribe para filtrar por nombre, CIF, número, fecha, estado...")
        self.txt_filtro.setClearButtonEnabled(True)
        self.txt_filtro.textChanged.connect(self._filtrar)
        layout.addWidget(self.txt_filtro)

        # Tabla de resultados
        self.tabla = QTableWidget(len(filas), len(columnas))
        self.tabla.setHorizontalHeaderLabels(columnas)
        self.tabla.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabla.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tabla.setAlternatingRowColors(True)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.doubleClicked.connect(self._aceptar_seleccion)

        for r, (reg_id, valores) in enumerate(filas):
            for c, texto in enumerate(valores):
                item = QTableWidgetItem(str(texto or ""))
                if c == 0:
                    item.setData(Qt.UserRole, reg_id)
                self.tabla.setItem(r, c, item)

        self.tabla.setSortingEnabled(True)
        header = self.tabla.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeToContents)
        # Estirar la columna principal (nombre/cliente/proveedor)
        col_stretch = 1 if len(columnas) <= 5 else 2
        if col_stretch < len(columnas):
            header.setSectionResizeMode(col_stretch, QHeaderView.Stretch)

        layout.addWidget(self.tabla, stretch=1)

        # Pie: contador + botones
        pie = QHBoxLayout()
        self.lbl_contador = QLabel(f"Mostrando {self.total_filas} de {self.total_filas} registros")
        btn_abrir = QPushButton("Abrir seleccionado")
        btn_abrir.setDefault(True)
        btn_abrir.clicked.connect(self._aceptar_seleccion)
        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.clicked.connect(self.reject)

        pie.addWidget(self.lbl_contador)
        pie.addStretch()
        pie.addWidget(btn_abrir)
        pie.addWidget(btn_cancelar)
        layout.addLayout(pie)

        if self.total_filas > 0:
            self.tabla.selectRow(0)
        self.txt_filtro.setFocus()

    def _filtrar(self, texto: str):
        palabras = texto.strip().lower().split()
        visibles = 0
        primera_visible = None

        for r in range(self.tabla.rowCount()):
            texto_fila = " ".join(
                (self.tabla.item(r, c).text() if self.tabla.item(r, c) else "").lower()
                for c in range(self.tabla.columnCount())
            )
            coincide = all(p in texto_fila for p in palabras)
            self.tabla.setRowHidden(r, not coincide)
            if coincide:
                visibles += 1
                if primera_visible is None:
                    primera_visible = r

        self.lbl_contador.setText(f"Mostrando {visibles} de {self.total_filas} registros")
        if primera_visible is not None:
            self.tabla.selectRow(primera_visible)

    def _aceptar_seleccion(self):
        fila = self.tabla.currentRow()
        if fila < 0 or self.tabla.isRowHidden(fila):
            return
        item_id = self.tabla.item(fila, 0)
        if item_id is not None:
            self.id_seleccionado = item_id.data(Qt.UserRole)
            self.accept()


def abrir_buscador_para_vista(parent, vista) -> int | None:
    """Consulta PostgreSQL según el módulo abierto y devuelve el ID elegido."""
    clase = vista.__class__.__name__

    with SessionLocal() as db:
        if clase == "ClientesView":
            titulo = "Clientes"
            columnas = ["Código", "Razón Social", "DNI/CIF", "Población", "Provincia"]
            datos = db.query(Cliente).order_by(Cliente.codigo.asc()).all()
            filas = [
                (c.codigo, [c.codigo, c.razon_social, c.dni_cif, c.poblacion, c.provincia])
                for c in datos
            ]

        elif clase == "ProveedoresView":
            titulo = "Proveedores"
            columnas = ["Código", "Razón Social", "CIF", "Población", "Teléfono"]
            datos = db.query(Proveedor).order_by(Proveedor.codigo.asc()).all()
            filas = [
                (p.codigo, [p.codigo, p.razon_social, p.cif, p.poblacion, p.telefono1])
                for p in datos
            ]

        elif clase == "PresupuestosView":
            titulo = "Presupuestos"
            columnas = ["Documento", "Fecha", "Cliente", "Estado", "Total"]
            datos = db.query(Presupuesto).order_by(Presupuesto.id.desc()).all()
            filas = [
                (p.id, [
                    f"{p.serie}/{p.numero:06d}",
                    _fmt_fecha(p.fecha),
                    p.cliente.razon_social if p.cliente else "",
                    p.estado,
                    _fmt_num(p.total_presupuesto),
                ])
                for p in datos
            ]

        elif clase == "ValoracionesView":
            titulo = "Valoraciones"
            columnas = ["Documento", "Fecha", "Cliente", "En papel", "Total"]
            datos = db.query(Valoracion).order_by(Valoracion.id.desc()).all()
            filas = [
                (v.id, [
                    f"{v.serie}/{v.numero:06d}",
                    _fmt_fecha(v.fecha),
                    v.cliente.razon_social if v.cliente else "",
                    v.en_papel,
                    _fmt_num(v.total_albaran),
                ])
                for v in datos
            ]

        elif clase == "FacturasVentaView":
            titulo = "Facturas de Venta"
            columnas = ["Documento", "Fecha", "Cliente", "Estado", "Total"]
            datos = db.query(FacturaVenta).order_by(FacturaVenta.id.desc()).all()
            filas = [
                (f.id, [
                    f"{f.serie}/{f.numero:06d}",
                    _fmt_fecha(f.fecha),
                    f.cliente.razon_social if f.cliente else "",
                    f.estado,
                    _fmt_num(f.total_factura),
                ])
                for f in datos
            ]

        elif clase == "AlbaranesCompraView":
            titulo = "Albaranes de Compra"
            columnas = ["Documento", "Fecha", "Proveedor", "Nº Doc. Prov.", "Total"]
            datos = db.query(AlbaranCompra).order_by(AlbaranCompra.id.desc()).all()
            filas = [
                (a.id, [
                    f"{a.serie}/{a.numero:06d}",
                    _fmt_fecha(a.fecha),
                    a.proveedor.razon_social if a.proveedor else "",
                    a.num_documento,
                    _fmt_num(a.total_albaran),
                ])
                for a in datos
            ]

        elif clase == "FacturasCompraView":
            titulo = "Facturas de Compra"
            columnas = ["Documento", "Fecha Fac.", "Proveedor", "Nº Fac. Prov.", "Total"]
            datos = db.query(FacturaCompra).order_by(FacturaCompra.id.desc()).all()
            filas = [
                (f.id, [
                    f"{f.serie}/{f.numero:06d}",
                    _fmt_fecha(f.fecha_factura),
                    f.proveedor.razon_social if f.proveedor else "",
                    f.num_factura_proveedor,
                    _fmt_num(f.total_factura),
                ])
                for f in datos
            ]

        else:
            return None

    dialogo = BuscadorDialog(titulo, columnas, filas, parent=parent)
    if dialogo.exec() == QDialog.Accepted:
        return dialogo.id_seleccionado
    return None