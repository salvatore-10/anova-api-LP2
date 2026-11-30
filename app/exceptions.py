from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
import pymysql


class ApiError(Exception):
    def __init__(self, status_code: int, mensaje: str, campo: str | None = None, detalle: str | None = None):
        self.status_code = status_code
        self.mensaje = mensaje
        self.campo = campo
        self.detalle = detalle or mensaje


def registrar_excepciones(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def api_error_handler(_: Request, exc: ApiError):
        errores = [{"campo": exc.campo or "general", "detalle": exc.detalle}]
        return JSONResponse(
            status_code=exc.status_code,
            content={"estado": "error", "mensaje": exc.mensaje, "errores": errores},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(_: Request, exc: RequestValidationError):
        errores = []
        for err in exc.errors():
            loc = [str(x) for x in err.get("loc", []) if x != "body"]
            errores.append({
                "campo": ".".join(loc) if loc else "cuerpo",
                "detalle": err.get("msg", "Dato invalido"),
            })
        return JSONResponse(
            status_code=422,
            content={"estado": "error", "mensaje": "Los datos enviados son incorrectos", "errores": errores},
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_: Request, exc: HTTPException):
        detalle = exc.detail if isinstance(exc.detail, str) else "Error en la solicitud"
        return JSONResponse(
            status_code=exc.status_code,
            content={"estado": "error", "mensaje": detalle, "errores": [{"campo": "auth", "detalle": detalle}]},
        )

    @app.exception_handler(pymysql.MySQLError)
    async def db_error_handler(_: Request, exc: pymysql.MySQLError):
        return JSONResponse(
            status_code=503,
            content={
                "estado": "error",
                "mensaje": "Error de conexion o consulta con la base de datos",
                "errores": [{"campo": "base_datos", "detalle": str(exc)}],
            },
        )
