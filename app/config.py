import os
from dotenv import load_dotenv

load_dotenv()

CLAVE_JWT = os.getenv("CLAVE_OCULTA", "")
if not CLAVE_JWT:
    raise RuntimeError("Falta CLAVE_OCULTA en el archivo .env")

ALGORITMO_JWT = "HS256"
TOKEN_MINUTOS = int(os.getenv("TOKEN_MINUTOS", "60"))

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "anova_db")
