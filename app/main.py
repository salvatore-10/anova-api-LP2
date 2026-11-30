import json
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import pymysql
from app.anova_service import calcular_anova_dos_factores, calcular_anova_uno_factor
from app.auth import crear_token_acceso, obtener_usuario_actual, requerir_roles
from app.database import obtener_conexion
from app.exceptions import ApiError, registrar_excepciones
from app.schemas import AnovaDosFactoresRequest, AnovaUnoFactorRequest, CrearUsuarioRequest, LoginRequest

app = FastAPI(title="API ANOVA Uno y Dos Factores", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
registrar_excepciones(app)

@app.get("/health")
def health_check():
    return {"estado": "success", "mensaje": "API ANOVA operativa"}

@app.post("/login")
def login(datos: LoginRequest):
    conn = obtener_conexion()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, nombre_usuario, rol FROM usuarios WHERE nombre_usuario = %s AND password_hash = SHA2(%s, 256)",
                (datos.usuario.strip(), datos.password),
            )
            user = cur.fetchone()
    finally:
        conn.close()
    if not user:
        raise ApiError(401, "Credenciales incorrectas", campo="usuario", detalle="Usuario o contrasena invalidos")
    token = crear_token_acceso(user["id"], user["nombre_usuario"], user["rol"])
    return {
        "estado": "success",
        "mensaje": "Inicio de sesion exitoso",
        "resultados": {
            "access_token": token,
            "token_type": "bearer",
            "usuario": user["nombre_usuario"],
            "rol": user["rol"],
        },
    }

@app.get("/usuarios")
def listar_usuarios(_: dict = Depends(requerir_roles("admin"))):
    conn = obtener_conexion()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, nombre_usuario, rol, creado_en FROM usuarios ORDER BY id ASC")
            filas = cur.fetchall()
    finally:
        conn.close()
    for f in filas:
        if f.get("creado_en"):
            f["creado_en"] = f["creado_en"].isoformat()
    return {"estado": "success", "mensaje": "Usuarios obtenidos correctamente", "resultados": {"usuarios": filas}}

@app.post("/usuarios", status_code=201)
def crear_usuario(datos: CrearUsuarioRequest, _: dict = Depends(requerir_roles("admin"))):
    conn = obtener_conexion()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO usuarios (nombre_usuario, password_hash, rol) VALUES (%s, SHA2(%s, 256), %s)",
                (datos.nombre_usuario.strip(), datos.password, datos.rol),
            )
            conn.commit()
            nuevo_id = cur.lastrowid
    except pymysql.IntegrityError:
        raise ApiError(409, "El usuario ya existe", campo="nombre_usuario", detalle="Nombre de usuario duplicado")
    finally:
        conn.close()
    return {
        "estado": "success",
        "mensaje": "Usuario creado correctamente",
        "resultados": {"id": nuevo_id, "nombre_usuario": datos.nombre_usuario.strip(), "rol": datos.rol},
    }

@app.delete("/usuarios/{usuario_id}")
def eliminar_usuario(usuario_id: int, actual: dict = Depends(requerir_roles("admin"))):
    if actual["id"] == usuario_id:
        raise ApiError(400, "No puede eliminar su propio usuario activo", campo="usuario_id")
    conn = obtener_conexion()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM usuarios WHERE id = %s", (usuario_id,))
            conn.commit()
            if cur.rowcount == 0:
                raise ApiError(404, "Usuario no encontrado", campo="usuario_id")
    finally:
        conn.close()
    return {"estado": "success", "mensaje": "Usuario eliminado correctamente", "resultados": {"id": usuario_id}}

def _guardar_historial(usuario_id: int, tipo_anova: str, parametros: dict, resultados: dict) -> int:
    conn = obtener_conexion()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO historial_anova (usuario_id, tipo_anova, parametros_json, resultados_json) VALUES (%s, %s, %s, %s)",
                (usuario_id, tipo_anova, json.dumps(parametros), json.dumps(resultados)),
            )
            conn.commit()
            return int(cur.lastrowid)
    finally:
        conn.close()

@app.post("/anova/uno-factor")
def ejecutar_anova_uno_factor(datos: AnovaUnoFactorRequest, usuario: dict = Depends(obtener_usuario_actual)):
    try:
        resultado = calcular_anova_uno_factor(datos.grupos, datos.alfa)
    except ValueError as exc:
        raise ApiError(400, "Error en el procesamiento estadistico", campo="grupos", detalle=str(exc))
    parametros = {"grupos": datos.grupos, "alfa": datos.alfa}
    analisis_id = _guardar_historial(usuario["id"], "uno_factor", parametros, resultado)
    return {
        "estado": "success",
        "mensaje": "Analisis ANOVA de un factor realizado correctamente",
        "resultados": {"id_historial": analisis_id, **resultado},
    }

@app.post("/anova/dos-factores")
def ejecutar_anova_dos_factores(datos: AnovaDosFactoresRequest, usuario: dict = Depends(obtener_usuario_actual)):
    obs_lista = [o.model_dump() for o in datos.observaciones]
    try:
        resultado = calcular_anova_dos_factores(obs_lista, datos.alfa)
    except ValueError as exc:
        raise ApiError(400, "Error en el procesamiento estadistico", campo="observaciones", detalle=str(exc))
    parametros = {"observaciones": obs_lista, "alfa": datos.alfa}
    analisis_id = _guardar_historial(usuario["id"], "dos_factores", parametros, resultado)
    return {
        "estado": "success",
        "mensaje": "Analisis ANOVA de dos factores realizado correctamente",
        "resultados": {"id_historial": analisis_id, **resultado},
    }

def _parsear_fila_historial(fila: dict) -> dict:
    for campo in ("parametros_json", "resultados_json"):
        if isinstance(fila.get(campo), str):
            fila[campo] = json.loads(fila[campo])
    if fila.get("creado_en"):
        fila["creado_en"] = fila["creado_en"].isoformat()
    return fila

@app.get("/historial")
def listar_historial(usuario: dict = Depends(obtener_usuario_actual)):
    conn = obtener_conexion()
    try:
        with conn.cursor() as cur:
            if usuario["rol"] == "admin":
                cur.execute(
                    "SELECT h.id, h.usuario_id, u.nombre_usuario, h.tipo_anova, h.parametros_json, h.resultados_json, h.creado_en "
                    "FROM historial_anova h JOIN usuarios u ON h.usuario_id = u.id ORDER BY h.id DESC"
                )
            else:
                cur.execute(
                    "SELECT h.id, h.usuario_id, u.nombre_usuario, h.tipo_anova, h.parametros_json, h.resultados_json, h.creado_en "
                    "FROM historial_anova h JOIN usuarios u ON h.usuario_id = u.id WHERE h.usuario_id = %s ORDER BY h.id DESC",
                    (usuario["id"],),
                )
            filas = [_parsear_fila_historial(r) for r in cur.fetchall()]
    finally:
        conn.close()
    return {"estado": "success", "mensaje": "Historial obtenido correctamente", "resultados": {"registros": filas}}

@app.get("/historial/{analisis_id}")
def obtener_historial_por_id(analisis_id: int, usuario: dict = Depends(obtener_usuario_actual)):
    conn = obtener_conexion()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, usuario_id, tipo_anova, parametros_json, resultados_json, creado_en FROM historial_anova WHERE id = %s",
                (analisis_id,),
            )
            fila = cur.fetchone()
    finally:
        conn.close()
    if not fila:
        raise ApiError(404, "Registro de historial no encontrado", campo="analisis_id")
    if usuario["rol"] != "admin" and fila["usuario_id"] != usuario["id"]:
        raise ApiError(403, "Usuario sin permisos para ver este registro", campo="analisis_id")
    return {"estado": "success", "mensaje": "Registro obtenido correctamente", "resultados": _parsear_fila_historial(fila)}

@app.put("/historial/uno-factor/{analisis_id}")
def actualizar_historial_uno_factor(analisis_id: int, datos: AnovaUnoFactorRequest, usuario: dict = Depends(obtener_usuario_actual)):
    conn = obtener_conexion()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, usuario_id FROM historial_anova WHERE id = %s", (analisis_id,))
            fila = cur.fetchone()
            if not fila:
                raise ApiError(404, "Registro de historial no encontrado", campo="analisis_id")
            if usuario["rol"] != "admin" and fila["usuario_id"] != usuario["id"]:
                raise ApiError(403, "Usuario sin permisos para modificar este registro", campo="analisis_id")
            try:
                resultado = calcular_anova_uno_factor(datos.grupos, datos.alfa)
            except ValueError as exc:
                raise ApiError(400, "Error en el procesamiento estadistico", campo="grupos", detalle=str(exc))
            parametros = {"grupos": datos.grupos, "alfa": datos.alfa}
            cur.execute(
                "UPDATE historial_anova SET tipo_anova = %s, parametros_json = %s, resultados_json = %s WHERE id = %s",
                ("uno_factor", json.dumps(parametros), json.dumps(resultado), analisis_id),
            )
            conn.commit()
    finally:
        conn.close()
    return {"estado": "success", "mensaje": "Analisis actualizado correctamente", "resultados": {"id_historial": analisis_id, **resultado}}

@app.delete("/historial/{analisis_id}")
def eliminar_historial(analisis_id: int, usuario: dict = Depends(obtener_usuario_actual)):
    conn = obtener_conexion()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, usuario_id FROM historial_anova WHERE id = %s", (analisis_id,))
            fila = cur.fetchone()
            if not fila:
                raise ApiError(404, "Registro de historial no encontrado", campo="analisis_id")
            if usuario["rol"] != "admin" and fila["usuario_id"] != usuario["id"]:
                raise ApiError(403, "Usuario sin permisos para eliminar este registro", campo="analisis_id")
            cur.execute("DELETE FROM historial_anova WHERE id = %s", (analisis_id,))
            conn.commit()
    finally:
        conn.close()
    return {"estado": "success", "mensaje": "Registro eliminado correctamente", "resultados": {"id": analisis_id}}

app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")
