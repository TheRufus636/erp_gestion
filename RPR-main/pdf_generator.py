import os
import sys
import html
from decimal import Decimal
from PySide6.QtGui import QTextDocument, QPageSize, QPageLayout, QImage, QPainter
from PySide6.QtCore import QMarginsF, QRectF, QUrl
from PySide6.QtPrintSupport import QPrinter
from config import EMPRESA

if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CARPETA_PDF = os.path.join(BASE_DIR, "documentos_pdf")


def _fmt(valor) -> str:
    num = Decimal(str(valor or 0))
    return f"{num:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _esc(texto) -> str:
    return html.escape(str(texto or ""))


def _cargar_logo(doc: QTextDocument) -> str:
    nombre_logo = EMPRESA.get("logo", "").strip()
    if not nombre_logo:
        return ""
    ruta_logo = nombre_logo if os.path.isabs(nombre_logo) else os.path.join(BASE_DIR, nombre_logo)
    if not os.path.exists(ruta_logo):
        return ""

    img = QImage(ruta_logo)
    if img.isNull():
        return ""

    # Escala proporcional (máximo 160 px de ancho o 65 px de alto)
    max_w, max_h = 160, 65
    ratio = min(max_w / img.width(), max_h / img.height(), 1.0)
    w = int(img.width() * ratio)
    h = int(img.height() * ratio)

    doc.addResource(QTextDocument.ResourceType.ImageResource, QUrl("logo_empresa"), img)
    return f'<img src="logo_empresa" width="{w}" height="{h}"><br><br>'


# Texto legal que aparece al pie de presupuestos y facturas (protección de datos)
TEXTO_PIE_LEGAL = (
    "En cumplimiento de lo dispuesto en la Ley Orgánica de Protección de Datos de carácter "
    "Personal (Ley 15/99) le comunicamos que sus datos de carácter personal, existentes en "
    "nuestro poder, están incorporados en un fichero automatizado propiedad de esta empresa. "
    "No obstante, dicho consentimiento podrá ser revocado en cualquier momento. La información "
    "recabada no se utilizará en ningún caso para fines comerciales de venta de datos ni análogos. "
    "El responsable del fichero es RAFAEL PERALVAREZ REVESTIMIENTOS, S.L.U. con C.I.F.: "
    f"{EMPRESA['cif']} y domicilio en la {EMPRESA['domicilio']}, {EMPRESA['cp_poblacion']}. "
    "Ante dicho responsable del fichero, podrán ejercerse los derechos de acceso, rectificación, "
    "cancelación y oposición previstos en la propia ley, y en sus normas de desarrollo."
)


def _pie_legal_html() -> str:
    return (
        '<table width="100%" cellspacing="0" cellpadding="0" style="margin-top: 14px;">'
        '<tr><td style="border-top: 1px solid #d1d5db; padding-top: 6px; '
        'font-size: 7pt; color: #6b7280; text-align: justify;">'
        f"{_esc(TEXTO_PIE_LEGAL)}</td></tr></table>"
    )


def _imprimir_en_una_pagina(doc: QTextDocument, printer: QPrinter) -> None:
    """Pinta el documento en una sola hoja, reduciendo la escala si hace falta.

    Si ni siquiera reduciendo hasta una escala legible cabe en una hoja,
    se imprime normalmente (en varias hojas) para no cortar contenido.
    """
    ESCALA_MINIMA = 0.6
    # Medir el texto con la resolución de la impresora (así el tamaño de letra es el correcto)
    doc.documentLayout().setPaintDevice(printer)
    area = printer.pageRect(QPrinter.Unit.DevicePixel)
    ancho, alto = area.width(), area.height()

    factor = 1.0
    cabe = False
    for _ in range(8):
        doc.setTextWidth(ancho / factor)
        alto_doc = doc.size().height()
        if alto_doc * factor <= alto:
            cabe = True
            break
        factor = max(ESCALA_MINIMA, 0.98 * alto / alto_doc)
        if factor <= ESCALA_MINIMA:
            doc.setTextWidth(ancho / factor)
            cabe = doc.size().height() * factor <= alto
            break

    if not cabe:
        doc.setTextWidth(ancho)
        doc.print_(printer)
        return

    doc.setTextWidth(ancho / factor)
    painter = QPainter(printer)
    painter.scale(factor, factor)
    doc.drawContents(painter, QRectF(0, 0, ancho / factor, alto / factor))
    painter.end()


def _guardar_y_abrir_pdf(constructor_html, nombre_archivo: str) -> str:
    os.makedirs(CARPETA_PDF, exist_ok=True)
    ruta_pdf = os.path.join(CARPETA_PDF, nombre_archivo)

    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
    printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    # Márgenes normales de documento comercial (izq/der 20 mm, sup/inf 15 mm)
    printer.setPageMargins(QMarginsF(20, 15, 20, 15), QPageLayout.Unit.Millimeter)
    printer.setOutputFileName(ruta_pdf)

    doc = QTextDocument()
    # Sin margen interno extra de QTextDocument: el margen lo marca solo la página
    doc.setDocumentMargin(0)
    logo_html = _cargar_logo(doc)
    doc.setHtml(constructor_html(logo_html))
    _imprimir_en_una_pagina(doc, printer)

    os.startfile(ruta_pdf)
    return ruta_pdf


def _cabecera_comun(
    logo_html: str, titulo: str, serie: str, numero: int, fecha, cliente, extra_html: str = ""
) -> str:
    fecha_str = fecha.strftime("%d-%m-%Y") if fecha else ""
    cli_nombre = _esc(cliente.razon_social) if cliente else ""
    cli_cif = _esc(cliente.dni_cif) if cliente else ""
    cli_dom = _esc(cliente.domicilio) if cliente else ""

    cli_loc = ""
    if cliente:
        partes = [p for p in [cliente.codigo_postal, cliente.poblacion] if p]
        cli_loc = _esc(" ".join(partes))
        if cliente.provincia:
            cli_loc += f" ({_esc(cliente.provincia)})"

    return f"""
    <style>
        body {{ font-family: Arial, Helvetica, sans-serif; font-size: 9.5pt; color: #222222; }}
        .empresa-nombre {{ font-size: 13pt; font-weight: bold; color: #1f2937; }}
        .empresa-datos {{ font-size: 9pt; color: #4b5563; line-height: 145%; }}
        .doc-titulo {{ font-size: 14pt; font-weight: bold; color: #1f2937; }}
        .doc-datos {{ font-size: 9.5pt; color: #222222; line-height: 150%; }}
        .cliente-titulo {{ font-size: 8.5pt; font-weight: bold; color: #6b7280; letter-spacing: 0.5px; }}
        .cliente-datos {{ font-size: 9.5pt; color: #111827; line-height: 150%; }}
        .th-lineas {{ background-color: #006E9F; color: #ffffff; font-weight: bold; font-size: 9pt; }}
        .td-lineas {{ border-bottom: 1px solid #d1d5db; font-size: 9pt; }}
        .num {{ text-align: right; white-space: nowrap; }}
        .td-tot {{ border-bottom: 1px solid #e5e7eb; font-size: 9.5pt; }}
        .td-final {{ background-color: #006E9F; color: #ffffff; font-weight: bold; font-size: 11pt; }}
        .pie-texto {{ font-size: 8.5pt; color: #4b5563; line-height: 150%; }}
    </style>

    <!-- CABECERA: LOGO + DATOS EMPRESA | CAJA DOCUMENTO -->
    <table width="100%" cellspacing="0" cellpadding="0">
        <tr>
            <td width="58%" valign="top">
                {logo_html}
                <div class="empresa-nombre">{_esc(EMPRESA['nombre'])}</div>
                <div class="empresa-datos">
                    CIF: {_esc(EMPRESA['cif'])}<br>
                    {_esc(EMPRESA['domicilio'])} &middot; {_esc(EMPRESA['cp_poblacion'])}<br>
                    Tel: {_esc(EMPRESA['telefono'])} &middot; {_esc(EMPRESA['email'])}
                </div>
            </td>
            <td width="4%"></td>
            <td width="38%" valign="top">
                <table width="100%" cellspacing="0" cellpadding="10"
                       style="background-color: #f3f4f6; border: 1px solid #d1d5db;">
                    <tr>
                        <td class="doc-datos">
                            <div class="doc-titulo">{titulo}</div>
                            <br>
                            <b>Número:</b> {_esc(serie)}/{numero:06d}<br>
                            <b>Fecha:</b> {fecha_str}
                            {extra_html}
                        </td>
                    </tr>
                </table>
            </td>
        </tr>
    </table>

    <br><br>

    <!-- CAJA CLIENTE -->
    <table width="100%" cellspacing="0" cellpadding="10"
           style="border: 1px solid #d1d5db; background-color: #fafafa;">
        <tr>
            <td class="cliente-datos">
                <div class="cliente-titulo">DATOS DEL CLIENTE</div>
                <b>{cli_nombre}</b><br>
                <b>DNI/CIF:</b> {cli_cif}<br>
                <b>Domicilio:</b> {cli_dom}<br>
                <b>Localidad:</b> {cli_loc}
            </td>
        </tr>
    </table>

    <br><br>
    """


def generar_pdf_presupuesto(p) -> str:
    extra = ""
    if p.entrega:
        extra += f"<br><b>Entrega:</b> {_esc(p.entrega)}"

    filas_html = ""
    for l in p.lineas:
        filas_html += f"""
        <tr>
            <td class="td-lineas">{_esc(l.descripcion)}</td>
            <td class="td-lineas num">{_fmt(l.cantidad)}</td>
            <td class="td-lineas num">{_fmt(l.precio)} €</td>
            <td class="td-lineas num">{_fmt(l.porcentaje_iva)}%</td>
            <td class="td-lineas num">{_fmt(l.total_linea)} €</td>
        </tr>
        """

    pie_texto = _esc(p.pie_presupuesto).replace("\n", "<br>")

    def construir(logo_html: str) -> str:
        return f"""
        <html><body>
            {_cabecera_comun(logo_html, "PRESUPUESTO", p.serie, p.numero, p.fecha, p.cliente, extra)}

            <table width="100%" cellspacing="0" cellpadding="8">
                <tr>
                    <th width="52%" class="th-lineas" align="left">Descripción</th>
                    <th width="11%" class="th-lineas num">Cantidad</th>
                    <th width="14%" class="th-lineas num">Precio</th>
                    <th width="9%"  class="th-lineas num">% IVA</th>
                    <th width="14%" class="th-lineas num">Total</th>
                </tr>
                {filas_html}
            </table>

            <br><br>

            <!-- TOTALES ALINEADOS A LA DERECHA -->
            <table width="100%" cellspacing="0" cellpadding="0">
                <tr>
                    <td width="54%"></td>
                    <td width="46%">
                        <table width="100%" cellspacing="0" cellpadding="7">
                            <tr>
                                <td class="td-tot">Base Imponible</td>
                                <td class="td-tot num">{_fmt(p.base_imponible)} €</td>
                            </tr>
                            <tr>
                                <td class="td-tot">Cuotas I.V.A.</td>
                                <td class="td-tot num">{_fmt(p.total_iva)} €</td>
                            </tr>
                            <tr>
                                <td class="td-final">TOTAL PRESUPUESTO</td>
                                <td class="td-final num">{_fmt(p.total_presupuesto)} €</td>
                            </tr>
                        </table>
                    </td>
                </tr>
            </table>

            <br><br><br>

            <table width="100%" cellspacing="0" cellpadding="8" style="border-top: 1px solid #d1d5db;">
                <tr>
                    <td class="pie-texto">
                        <b>Condiciones:</b><br>{pie_texto}
                    </td>
                </tr>
            </table>
            {_pie_legal_html()}
        </body></html>
        """

    nombre = f"Presupuesto_{p.serie}_{p.numero:06d}.pdf"
    return _guardar_y_abrir_pdf(construir, nombre)


def generar_pdf_factura(f) -> str:
    extra = ""
    if f.su_referencia:
        extra += f"<br><b>Su referencia:</b> {_esc(f.su_referencia)}"

    filas_html = ""
    for l in f.lineas:
        filas_html += f"""
        <tr>
            <td class="td-lineas">{_esc(l.descripcion)}</td>
            <td class="td-lineas num">{_fmt(l.cantidad)}</td>
            <td class="td-lineas num">{_fmt(l.precio)} €</td>
            <td class="td-lineas num">{_fmt(l.porcentaje_iva)}%</td>
            <td class="td-lineas num">{_fmt(l.total_linea)} €</td>
        </tr>
        """

    filas_totales = f"""
        <tr>
            <td class="td-tot">Suma Importes</td>
            <td class="td-tot num">{_fmt(f.suma_importes)} €</td>
        </tr>
    """
    if f.importe_dto_pp and Decimal(str(f.importe_dto_pp)) > 0:
        filas_totales += f"""
            <tr>
                <td class="td-tot">Dto. P.P. ({_fmt(f.pct_dto_pp)}%)</td>
                <td class="td-tot num">-{_fmt(f.importe_dto_pp)} €</td>
            </tr>
        """
    filas_totales += f"""
        <tr>
            <td class="td-tot">Base Imponible</td>
            <td class="td-tot num">{_fmt(f.base_imponible)} €</td>
        </tr>
    """
    if f.base_exenta and Decimal(str(f.base_exenta)) > 0:
        filas_totales += f"""
            <tr>
                <td class="td-tot">Base Exenta</td>
                <td class="td-tot num">{_fmt(f.base_exenta)} €</td>
            </tr>
        """
    filas_totales += f"""
        <tr>
            <td class="td-tot">Cuotas I.V.A.</td>
            <td class="td-tot num">{_fmt(f.total_iva)} €</td>
        </tr>
    """
    if f.total_re and Decimal(str(f.total_re)) > 0:
        filas_totales += f"""
            <tr>
                <td class="td-tot">Recargo Equivalencia</td>
                <td class="td-tot num">{_fmt(f.total_re)} €</td>
            </tr>
        """
    if f.importe_ret_irpf and Decimal(str(f.importe_ret_irpf)) > 0:
        filas_totales += f"""
            <tr>
                <td class="td-tot">Retención IRPF ({_fmt(f.pct_ret_irpf)}%)</td>
                <td class="td-tot num">-{_fmt(f.importe_ret_irpf)} €</td>
            </tr>
        """
    if f.importe_ret_garantia and Decimal(str(f.importe_ret_garantia)) > 0:
        filas_totales += f"""
            <tr>
                <td class="td-tot">Retención Garantía ({_fmt(f.pct_ret_garantia)}%)</td>
                <td class="td-tot num">-{_fmt(f.importe_ret_garantia)} €</td>
            </tr>
        """
    if f.suplidos and Decimal(str(f.suplidos)) > 0:
        filas_totales += f"""
            <tr>
                <td class="td-tot">Suplidos</td>
                <td class="td-tot num">{_fmt(f.suplidos)} €</td>
            </tr>
        """
    filas_totales += f"""
        <tr>
            <td class="td-final">TOTAL FACTURA</td>
            <td class="td-final num">{_fmt(f.total_factura)} €</td>
        </tr>
    """

    def construir(logo_html: str) -> str:
        return f"""
        <html><body>
            {_cabecera_comun(logo_html, "FACTURA", f.serie, f.numero, f.fecha, f.cliente, extra)}

            <table width="100%" cellspacing="0" cellpadding="8">
                <tr>
                    <th width="52%" class="th-lineas" align="left">Descripción</th>
                    <th width="11%" class="th-lineas num">Cantidad</th>
                    <th width="14%" class="th-lineas num">Precio</th>
                    <th width="9%"  class="th-lineas num">% IVA</th>
                    <th width="14%" class="th-lineas num">Total</th>
                </tr>
                {filas_html}
            </table>

            <br><br>

            <!-- TOTALES ALINEADOS A LA DERECHA -->
            <table width="100%" cellspacing="0" cellpadding="0">
                <tr>
                    <td width="52%"></td>
                    <td width="48%">
                        <table width="100%" cellspacing="0" cellpadding="7">
                            {filas_totales}
                        </table>
                    </td>
                </tr>
            </table>

            <br><br><br>

            <table width="100%" cellspacing="0" cellpadding="8" style="border-top: 1px solid #d1d5db;">
                <tr>
                    <td class="pie-texto">
                        <b>Forma de cobro:</b> {_esc(f.forma_cobro)} &nbsp;&nbsp;|&nbsp;&nbsp;
                        <b>Plazo:</b> {_esc(f.plazo_cobro)}<br>
                        <b>Cuenta bancaria (IBAN):</b> {_esc(EMPRESA['iban'])}
                    </td>
                </tr>
            </table>
            {_pie_legal_html()}
        </body></html>
        """

    nombre = f"Factura_{f.serie}_{f.numero:06d}.pdf"
    return _guardar_y_abrir_pdf(construir, nombre)


def generar_pdf_valoracion(v) -> str:
    extra = ""
    if v.su_referencia:
        extra += f"<br><b>Su referencia:</b> {_esc(v.su_referencia)}"

    filas_html = ""
    for l in v.lineas:
        filas_html += f"""
        <tr>
            <td class="td-lineas">{_esc(l.descripcion)}</td>
            <td class="td-lineas num">{_fmt(l.cantidad)}</td>
            <td class="td-lineas num">{_fmt(l.precio)} €</td>
            <td class="td-lineas num">{_fmt(l.porcentaje_iva)}%</td>
            <td class="td-lineas num">{_fmt(l.total_linea)} €</td>
        </tr>
        """

    filas_totales = f"""
        <tr>
            <td class="td-tot">Base Imponible</td>
            <td class="td-tot num">{_fmt(v.base_imponible)} €</td>
        </tr>
    """
    if v.base_exenta and Decimal(str(v.base_exenta)) > 0:
        filas_totales += f"""
            <tr>
                <td class="td-tot">Base Exenta</td>
                <td class="td-tot num">{_fmt(v.base_exenta)} €</td>
            </tr>
        """
    filas_totales += f"""
        <tr>
            <td class="td-tot">Cuotas I.V.A.</td>
            <td class="td-tot num">{_fmt(v.total_iva)} €</td>
        </tr>
    """
    if v.total_re and Decimal(str(v.total_re)) > 0:
        filas_totales += f"""
            <tr>
                <td class="td-tot">Recargo Equivalencia</td>
                <td class="td-tot num">{_fmt(v.total_re)} €</td>
            </tr>
        """
    if v.suplidos and Decimal(str(v.suplidos)) > 0:
        filas_totales += f"""
            <tr>
                <td class="td-tot">Suplidos</td>
                <td class="td-tot num">{_fmt(v.suplidos)} €</td>
            </tr>
        """
    filas_totales += f"""
        <tr>
            <td class="td-final">TOTAL VALORACIÓN</td>
            <td class="td-final num">{_fmt(v.total_albaran)} €</td>
        </tr>
    """

    def construir(logo_html: str) -> str:
        return f"""
        <html><body>
            {_cabecera_comun(logo_html, "VALORACIÓN / ALBARÁN", v.serie, v.numero, v.fecha, v.cliente, extra)}

            <table width="100%" cellspacing="0" cellpadding="8">
                <tr>
                    <th width="52%" class="th-lineas" align="left">Descripción</th>
                    <th width="11%" class="th-lineas num">Cantidad</th>
                    <th width="14%" class="th-lineas num">Precio</th>
                    <th width="9%"  class="th-lineas num">% IVA</th>
                    <th width="14%" class="th-lineas num">Total</th>
                </tr>
                {filas_html}
            </table>

            <br><br>

            <table width="100%" cellspacing="0" cellpadding="0">
                <tr>
                    <td width="52%"></td>
                    <td width="48%">
                        <table width="100%" cellspacing="0" cellpadding="7">
                            {filas_totales}
                        </table>
                    </td>
                </tr>
            </table>
        </body></html>
        """

    nombre = f"Valoracion_{v.serie}_{v.numero:06d}.pdf"
    return _guardar_y_abrir_pdf(construir, nombre)