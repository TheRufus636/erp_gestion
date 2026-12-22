from datetime import date
from sqlalchemy import (
    create_engine, Column, Integer, String, Text, Boolean,
    Date, Numeric, ForeignKey
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from config import DATABASE_URL

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()


class Cliente(Base):
    __tablename__ = "clientes"

    codigo = Column(Integer, primary_key=True, autoincrement=True)
    razon_social = Column(String(150), nullable=False)
    dni_cif = Column(String(20), nullable=False)
    domicilio = Column(String(200), default="")
    codigo_postal = Column(String(10), default="")
    poblacion = Column(String(100), default="")
    provincia = Column(String(100), default="")
    direccion_envio = Column(Text, default="")
    envio_distinto = Column(Boolean, default=False)
    telefono1 = Column(String(30), default="")
    telefono2 = Column(String(30), default="")
    fax = Column(String(30), default="")
    email = Column(String(120), default="")
    email_documentos = Column(String(120), default="")
    web = Column(String(120), default="")
    forma_cobro_defecto = Column(String(50), default="TRANSFERENCIA")
    plazo_cobro_defecto = Column(String(50), default="15 DIAS")


class Presupuesto(Base):
    __tablename__ = "presupuestos"

    id = Column(Integer, primary_key=True, autoincrement=True)
    serie = Column(String(10), nullable=False, default=lambda: str(date.today().year))
    numero = Column(Integer, nullable=False)
    fecha = Column(Date, nullable=False, default=date.today)
    cliente_id = Column(Integer, ForeignKey("clientes.codigo"))
    estado = Column(String(30), default="PENDIENTE")
    entrega = Column(String(100), default="")
    pie_presupuesto = Column(Text, default="")
    base_imponible = Column(Numeric(12, 2), default=0)
    total_iva = Column(Numeric(12, 2), default=0)
    total_presupuesto = Column(Numeric(12, 2), default=0)

    cliente = relationship("Cliente")
    lineas = relationship(
        "PresupuestoLinea",
        back_populates="presupuesto",
        cascade="all, delete-orphan",
        order_by="PresupuestoLinea.orden"
    )


class PresupuestoLinea(Base):
    __tablename__ = "presupuestos_lineas"

    id = Column(Integer, primary_key=True, autoincrement=True)
    presupuesto_id = Column(Integer, ForeignKey("presupuestos.id", ondelete="CASCADE"))
    orden = Column(Integer, nullable=False)
    descripcion = Column(Text, nullable=False)
    cantidad = Column(Numeric(10, 2), default=1)
    precio = Column(Numeric(12, 2), default=0)
    porcentaje_iva = Column(Numeric(5, 2), default=21)
    total_linea = Column(Numeric(12, 2), default=0)

    presupuesto = relationship("Presupuesto", back_populates="lineas")

class FacturaVenta(Base):
    __tablename__ = "facturas_venta"

    id = Column(Integer, primary_key=True, autoincrement=True)
    serie = Column(String(10), nullable=False, default=lambda: str(date.today().year))
    numero = Column(Integer, nullable=False)
    fecha = Column(Date, nullable=False, default=date.today)
    cliente_id = Column(Integer, ForeignKey("clientes.codigo"))
    forma_cobro = Column(String(50), default="TRANSFERENCIA")
    plazo_cobro = Column(String(50), default="15 DIAS")
    su_referencia = Column(String(100), default="")
    estado = Column(String(30), default="BORRADOR")
    suma_importes = Column(Numeric(12, 2), default=0)
    pct_dto_pp = Column(Numeric(7, 4), default=0)
    importe_dto_pp = Column(Numeric(12, 2), default=0)
    base_imponible = Column(Numeric(12, 2), default=0)
    base_exenta = Column(Numeric(12, 2), default=0)
    total_iva = Column(Numeric(12, 2), default=0)
    total_re = Column(Numeric(12, 2), default=0)
    pct_ret_irpf = Column(Numeric(5, 2), default=0)
    importe_ret_irpf = Column(Numeric(12, 2), default=0)
    pct_ret_garantia = Column(Numeric(5, 2), default=0)
    importe_ret_garantia = Column(Numeric(12, 2), default=0)
    suplidos = Column(Numeric(12, 2), default=0)
    total_factura = Column(Numeric(12, 2), default=0)
    hash_anterior = Column(String(64), default="")
    hash_actual = Column(String(64), default="")

    cliente = relationship("Cliente")
    lineas = relationship(
        "FacturaVentaLinea",
        back_populates="factura",
        cascade="all, delete-orphan",
        order_by="FacturaVentaLinea.orden"
    )


class FacturaVentaLinea(Base):
    __tablename__ = "facturas_venta_lineas"

    id = Column(Integer, primary_key=True, autoincrement=True)
    factura_id = Column(Integer, ForeignKey("facturas_venta.id", ondelete="CASCADE"))
    orden = Column(Integer, nullable=False)
    descripcion = Column(Text, nullable=False)
    cantidad = Column(Numeric(10, 2), default=1)
    precio = Column(Numeric(12, 2), default=0)
    porcentaje_iva = Column(Numeric(5, 2), default=21)
    porcentaje_re = Column(Numeric(5, 2), default=0)
    total_linea = Column(Numeric(12, 2), default=0)

    factura = relationship("FacturaVenta", back_populates="lineas")    

class Proveedor(Base):
    __tablename__ = "proveedores"

    codigo = Column(Integer, primary_key=True, autoincrement=True)
    razon_social = Column(String(150), nullable=False)
    cif = Column(String(20), nullable=False)
    domicilio = Column(String(200), default="")
    codigo_postal = Column(String(10), default="")
    poblacion = Column(String(100), default="")
    provincia = Column(String(100), default="")
    telefono1 = Column(String(30), default="")
    telefono2 = Column(String(30), default="")
    fax = Column(String(30), default="")
    email = Column(String(120), default="")
    email_documentos = Column(String(120), default="")
    web = Column(String(120), default="")
class FacturaCompra(Base):
    __tablename__ = "facturas_compra"

    id = Column(Integer, primary_key=True, autoincrement=True)
    serie = Column(String(10), nullable=False, default=lambda: str(date.today().year))
    numero = Column(Integer, nullable=False)
    fecha_contable = Column(Date, nullable=False, default=date.today)
    recc = Column(Boolean, default=False)
    num_factura_proveedor = Column(String(50), default="")
    fecha_factura = Column(Date, nullable=False, default=date.today)
    proveedor_id = Column(Integer, ForeignKey("proveedores.codigo"))
    forma_pago = Column(String(50), default="GIRO")
    plazo_pago = Column(String(50), default="60 DIAS")
    pct_dto_pp = Column(Numeric(7, 4), default=0)
    importe_dto_pp = Column(Numeric(12, 2), default=0)
    base_exenta = Column(Numeric(12, 2), default=0)
    base_imponible = Column(Numeric(12, 2), default=0)
    total_iva = Column(Numeric(12, 2), default=0)
    total_re = Column(Numeric(12, 2), default=0)
    retencion = Column(Numeric(12, 2), default=0)
    total_factura = Column(Numeric(12, 2), default=0)

    proveedor = relationship("Proveedor")
    lineas = relationship(
        "FacturaCompraLinea",
        back_populates="factura",
        cascade="all, delete-orphan",
        order_by="FacturaCompraLinea.orden"
    )


class FacturaCompraLinea(Base):
    __tablename__ = "facturas_compra_lineas"

    id = Column(Integer, primary_key=True, autoincrement=True)
    factura_id = Column(Integer, ForeignKey("facturas_compra.id", ondelete="CASCADE"))
    orden = Column(Integer, nullable=False)
    articulo = Column(String(30), default="")
    descripcion = Column(Text, nullable=False)
    cantidad = Column(Numeric(10, 2), default=1)
    precio = Column(Numeric(12, 2), default=0)
    porcentaje_dto = Column(Numeric(5, 2), default=0)
    porcentaje_iva = Column(Numeric(5, 2), default=21)
    porcentaje_re = Column(Numeric(5, 2), default=0)
    total_linea = Column(Numeric(12, 2), default=0)

    factura = relationship("FacturaCompra", back_populates="lineas")    

class Valoracion(Base):
    __tablename__ = "valoraciones"

    id = Column(Integer, primary_key=True, autoincrement=True)
    serie = Column(String(10), nullable=False, default=lambda: str(date.today().year))
    numero = Column(Integer, nullable=False)
    fecha = Column(Date, nullable=False, default=date.today)
    cliente_id = Column(Integer, ForeignKey("clientes.codigo"))
    facturar = Column(Boolean, default=True)
    su_referencia = Column(String(100), default="")
    en_papel = Column(String(30), default="PENDIENTE")
    base_exenta = Column(Numeric(12, 2), default=0)
    base_imponible = Column(Numeric(12, 2), default=0)
    total_iva = Column(Numeric(12, 2), default=0)
    total_re = Column(Numeric(12, 2), default=0)
    suplidos = Column(Numeric(12, 2), default=0)
    total_albaran = Column(Numeric(12, 2), default=0)
    factura_id = Column(Integer, ForeignKey("facturas_venta.id", ondelete="SET NULL"), nullable=True)

    cliente = relationship("Cliente")
    factura = relationship("FacturaVenta")
    lineas = relationship(
        "ValoracionLinea",
        back_populates="valoracion",
        cascade="all, delete-orphan",
        order_by="ValoracionLinea.orden"
    )


class ValoracionLinea(Base):
    __tablename__ = "valoraciones_lineas"

    id = Column(Integer, primary_key=True, autoincrement=True)
    valoracion_id = Column(Integer, ForeignKey("valoraciones.id", ondelete="CASCADE"))
    orden = Column(Integer, nullable=False)
    descripcion = Column(Text, nullable=False)
    cantidad = Column(Numeric(10, 2), default=1)
    precio = Column(Numeric(12, 2), default=0)
    porcentaje_iva = Column(Numeric(5, 2), default=21)
    porcentaje_re = Column(Numeric(5, 2), default=0)
    total_linea = Column(Numeric(12, 2), default=0)

    valoracion = relationship("Valoracion", back_populates="lineas")

class AlbaranCompra(Base):
    __tablename__ = "albaranes_compra"

    id = Column(Integer, primary_key=True, autoincrement=True)
    serie = Column(String(10), nullable=False, default=lambda: str(date.today().year))
    numero = Column(Integer, nullable=False)
    fecha = Column(Date, nullable=False, default=date.today)
    num_documento = Column(String(50), default="")
    proveedor_id = Column(Integer, ForeignKey("proveedores.codigo"))
    facturar = Column(Boolean, default=True)
    base_exenta = Column(Numeric(12, 2), default=0)
    base_imponible = Column(Numeric(12, 2), default=0)
    total_iva = Column(Numeric(12, 2), default=0)
    total_re = Column(Numeric(12, 2), default=0)
    total_albaran = Column(Numeric(12, 2), default=0)
    factura_id = Column(Integer, ForeignKey("facturas_compra.id", ondelete="SET NULL"), nullable=True)

    proveedor = relationship("Proveedor")
    factura = relationship("FacturaCompra")
    lineas = relationship(
        "AlbaranCompraLinea",
        back_populates="albaran",
        cascade="all, delete-orphan",
        order_by="AlbaranCompraLinea.orden"
    )


class AlbaranCompraLinea(Base):
    __tablename__ = "albaranes_compra_lineas"

    id = Column(Integer, primary_key=True, autoincrement=True)
    albaran_id = Column(Integer, ForeignKey("albaranes_compra.id", ondelete="CASCADE"))
    orden = Column(Integer, nullable=False)
    articulo = Column(String(30), default="")
    descripcion = Column(Text, nullable=False)
    cantidad = Column(Numeric(10, 2), default=1)
    precio = Column(Numeric(12, 2), default=0)
    porcentaje_dto = Column(Numeric(5, 2), default=0)
    porcentaje_iva = Column(Numeric(5, 2), default=21)
    porcentaje_re = Column(Numeric(5, 2), default=0)
    total_linea = Column(Numeric(12, 2), default=0)

    albaran = relationship("AlbaranCompra", back_populates="lineas")    