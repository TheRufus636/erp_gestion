import os
from datetime import date
from urllib.parse import quote_plus

SERIE_DEFECTO = str(date.today().year)


# Credenciales de la base de datos: se leen de variables de entorno para no
# guardar la contraseña en el código.
# En Windows (una vez, desde cmd, y luego reiniciar la terminal/VS Code):
#   setx DB_PASSWORD "tu_contraseña"
# Opcionales (si no se definen, se usan los valores por defecto):
#   DB_HOST (localhost), DB_PORT (5432), DB_USER (postgres), DB_NAME (erp_gestion)

def _construir_database_url() -> str:
    password = os.environ.get("DB_PASSWORD")
    if not password:
        raise RuntimeError(
            "Falta la variable de entorno DB_PASSWORD con la contraseña de PostgreSQL."
        )
    usuario = os.environ.get("DB_USER", "postgres")
    host = os.environ.get("DB_HOST", "localhost")
    puerto = os.environ.get("DB_PORT", "5432")
    nombre = os.environ.get("DB_NAME", "erp_gestion")
    return (
        f"postgresql+psycopg://{quote_plus(usuario)}:{quote_plus(password)}"
        f"@{host}:{puerto}/{nombre}"
    )


DATABASE_URL = _construir_database_url()

EMPRESA = {
    "nombre": "R.P.Revestimientos, S.L.U.",
    "cif": "B-99305963",
    "domicilio": "C/ Monasteria de las Abadesas, Local 2",
    "cp_poblacion": "50002 ZARAGOZA",
    "telefono": "976 000 000",
    "email": "rprevestimientos@gmail.com",
    "iban": "ES00 0000 0000 0000 0000 0000",
    "logo": "logo.png",
}

