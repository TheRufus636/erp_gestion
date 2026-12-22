# RPR – Gestión de empresa (R.P. Revestimientos)

Programa de escritorio para gestionar clientes, presupuestos, valoraciones, facturas de venta, albaranes y facturas de compra, proveedores y copias de seguridad. Genera los documentos en PDF.

## Requisitos

- Windows 10 u 11.
- Python 3.12.
- PostgreSQL (con la base de datos `erp_gestion` creada). Las herramientas `pg_dump.exe` y `psql.exe` deben estar instaladas en `C:\Program Files\PostgreSQL\...\bin` para las copias de seguridad.

## Instalación

1. Abre una terminal en la carpeta del proyecto.
2. Crea un entorno virtual (opcional, recomendado):
   ```
   python -m venv venv
   venv\Scripts\activate
   ```
3. Instala las dependencias:
   ```
   pip install -r requirements.txt
   ```

## Configuración

La aplicación necesita la contraseña de PostgreSQL en una variable de entorno. No se guarda en el código.

Ejecuta una sola vez en la terminal:

```
setx DB_PASSWORD "tu_contraseña"
```

Después cierra y vuelve a abrir la terminal (o VS Code).

Opcionalmente puedes definir estas variables si tu base de datos no usa los valores por defecto:

| Variable    | Valor por defecto |
|-------------|-------------------|
| `DB_USER`   | `postgres`        |
| `DB_HOST`   | `localhost`       |
| `DB_PORT`   | `5432`            |
| `DB_NAME`   | `erp_gestion`     |

Los datos de la empresa (nombre, CIF, dirección, IBAN, teléfono) están en `config.py`, dentro del diccionario `EMPRESA`. Revísalos antes de generar documentos.

## Uso

```
python main.py
```

Desde la barra superior se accede a cada módulo. Los PDF se guardan en la carpeta `documentos_pdf` y se abren automáticamente al generarlos.

## Copias de seguridad

- **Automática:** al cerrar el programa se crea una copia de la base de datos en la carpeta `copias_seguridad` (archivos `auto_*.sql`). Se conservan las 30 más recientes.
- **Manual:** en el módulo *Copias* puedes crear una copia en cualquier momento, ver las existentes y restaurar una.

Restaurar una copia reemplaza los datos actuales. Hazlo solo si es necesario.

## Estructura del proyecto

| Archivo | Contenido |
|---------|-----------|
| `main.py` | Ventana principal, menús, temas y cierre |
| `config.py` | Conexión a la base de datos y datos de la empresa |
| `database.py` | Modelos de la base de datos (SQLAlchemy) |
| `pdf_generator.py` | Generación de PDF (presupuestos, facturas, valoraciones) |
| `*_view.py` | Pantalla de cada módulo |
| `buscador_dialog.py` | Buscador de documentos |
| `copias_view.py` | Copias de seguridad (manuales y automáticas) |
| `themes.py` | Temas claro y oscuro |
| `logo.png` | Logo que aparece en los documentos |

## Solución de problemas

- **"Falta la variable de entorno DB_PASSWORD"**: define la variable como se indica en *Configuración* y reinicia la terminal.
- **"No se encontró pg_dump.exe"**: instala PostgreSQL o revisa la ruta de instalación.
- **Error de conexión a PostgreSQL**: comprueba que el servicio de PostgreSQL está en marcha y que los datos de conexión son correctos.
