from datetime import datetime, timedelta, timezone
import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from app.config import ALGORITMO_JWT, CLAVE_JWT, TOKEN_MINUTOS
from app.exceptions import ApiError

esquema_bearer = HTTPBearer(auto_error=False)


def crear_token_acceso(usuario_id: int, nombre_usuario: str, rol: str) -> str:
    payload = {
        "sub": str(usuario_id),
        "usuario": nombre_usuario,
        "rol": rol,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=TOKEN_MINUTOS),
    }
    return jwt.encode(payload, CLAVE_JWT, algorithm=ALGORITMO_JWT)


def obtener_usuario_actual(credenciales: HTTPAuthorizationCredentials | None = Depends(esquema_bearer)) -> dict:
    if not credenciales or not credenciales.credentials:
        raise ApiError(401, "Token ausente", campo="Authorization", detalle="Debe enviar un Bearer token")
    try:
        datos = jwt.decode(credenciales.credentials, CLAVE_JWT, algorithms=[ALGORITMO_JWT])
        return {
            "id": int(datos["sub"]),
            "usuario": datos["usuario"],
            "rol": datos["rol"],
        }
    except Exception:
        raise ApiError(401, "Token invalido o vencido", campo="Authorization", detalle="Token JWT no valido")


def requerir_roles(*roles_permitidos: str):
    def verificador(usuario: dict = Depends(obtener_usuario_actual)) -> dict:
        if usuario["rol"] not in roles_permitidos:
            raise ApiError(403, "Usuario sin permisos", campo="rol", detalle="Rol no autorizado para este recurso")
        return usuario
    return verificador
