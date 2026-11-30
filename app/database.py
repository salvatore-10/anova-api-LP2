import pymysql
from app.config import DB_HOST, DB_NAME, DB_PASSWORD, DB_PORT, DB_USER


def obtener_conexion():
    return pymysql.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
    )
