import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm
from statsmodels.formula.api import ols


def calcular_anova_uno_factor(grupos: dict, alfa: float = 0.05) -> dict:
    muestras = [np.asarray(v, dtype=float) for v in grupos.values()]
    if any(np.any(~np.isfinite(m)) for m in muestras):
        raise ValueError("Todos los valores deben ser numeros finitos")

    estadistico_f, p_valor = stats.f_oneway(*muestras)
    if np.isnan(estadistico_f) or np.isnan(p_valor):
        raise ValueError("No se pudo calcular ANOVA: revise la variabilidad")

    k = len(muestras)
    n_total = sum(len(m) for m in muestras)
    gl_entre = k - 1
    gl_dentro = n_total - k
    gl_total = n_total - 1
    if gl_dentro <= 0:
        raise ValueError("Cantidad insuficiente de observaciones")

    media_global = float(np.mean(np.concatenate(muestras)))
    ss_entre = float(sum(len(m) * ((np.mean(m) - media_global) ** 2) for m in muestras))
    ss_dentro = float(sum(np.sum((m - np.mean(m)) ** 2) for m in muestras))
    ss_total = ss_entre + ss_dentro
    ms_entre = ss_entre / gl_entre
    ms_dentro = ss_dentro / gl_dentro

    resumen = {
        nombre: {
            "n": int(len(valores)),
            "media": round(float(np.mean(valores)), 6),
            "desviacion_std": round(float(np.std(valores, ddof=1)), 6),
        }
        for nombre, valores in grupos.items()
    }

    rechaza_h0 = bool(p_valor < alfa)
    conclusion = (
        f"Se rechaza H0 (p={round(float(p_valor), 6)} < alfa={alfa}): diferencias significativas."
        if rechaza_h0
        else f"No se rechaza H0 (p={round(float(p_valor), 6)} >= alfa={alfa}): sin diferencias significativas."
    )

    return {
        "tipo": "uno_factor",
        "alfa": alfa,
        "estadistico_f": round(float(estadistico_f), 6),
        "p_valor": round(float(p_valor), 6),
        "rechaza_h0": rechaza_h0,
        "conclusion": conclusion,
        "resumen_grupos": resumen,
        "tabla_anova": [
            {
                "fuente": "Entre grupos",
                "sc": round(ss_entre, 6),
                "gl": gl_entre,
                "mc": round(ms_entre, 6),
                "f": round(float(estadistico_f), 6),
                "p_valor": round(float(p_valor), 6),
            },
            {
                "fuente": "Dentro de grupos",
                "sc": round(ss_dentro, 6),
                "gl": gl_dentro,
                "mc": round(ms_dentro, 6),
                "f": None,
                "p_valor": None,
            },
            {
                "fuente": "Total",
                "sc": round(ss_total, 6),
                "gl": gl_total,
                "mc": None,
                "f": None,
                "p_valor": None,
            },
        ],
    }


def calcular_anova_dos_factores(observaciones: list, alfa: float = 0.05) -> dict:
    df = pd.DataFrame(observaciones)
    df["factor_a"] = df["factor_a"].astype(str).str.strip()
    df["factor_b"] = df["factor_b"].astype(str).str.strip()
    df["valor"] = pd.to_numeric(df["valor"], errors="coerce")

    if df["valor"].isna().any() or not np.isfinite(df["valor"].to_numpy()).all():
        raise ValueError("Todos los valores deben ser numericos y finitos")

    celdas = df.groupby(["factor_a", "factor_b"])["valor"].count()
    if len(celdas) < 2 or (celdas < 2).any():
        raise ValueError("Se requieren al menos 2 observaciones por celda")

    try:
        modelo = ols("valor ~ C(factor_a) + C(factor_b) + C(factor_a):C(factor_b)", data=df).fit()
        tabla_lm = sm.stats.anova_lm(modelo, typ=2)
    except Exception as exc:
        raise ValueError(f"Error en modelo ANOVA dos factores: {exc}") from exc

    mapa = {
        "C(factor_a)": "Factor A",
        "C(factor_b)": "Factor B",
        "C(factor_a):C(factor_b)": "Interaccion A x B",
        "Residual": "Error",
    }

    tabla_anova = []
    efectos = {}

    for idx, fila in tabla_lm.iterrows():
        fuente = mapa.get(str(idx), str(idx))
        sc = float(fila["sum_sq"])
        gl = int(fila["df"])
        mc = (sc / gl) if gl > 0 else None
        f_val = None if pd.isna(fila["F"]) else round(float(fila["F"]), 6)
        p_val = None if pd.isna(fila["PR(>F)"]) else round(float(fila["PR(>F)"]), 6)

        tabla_anova.append({
            "fuente": fuente,
            "sc": round(sc, 6),
            "gl": gl,
            "mc": round(mc, 6) if mc is not None else None,
            "f": f_val,
            "p_valor": p_val,
        })

        if p_val is not None:
            efectos[fuente] = {
                "estadistico_f": f_val,
                "p_valor": p_val,
                "significativo": bool(p_val < alfa),
            }

    significativos = [k for k, v in efectos.items() if v["significativo"]]
    conclusion = (
        f"A alfa={alfa}, son significativos: {', '.join(significativos)}."
        if significativos
        else f"A alfa={alfa}, ningun efecto resulto significativo."
    )

    return {
        "tipo": "dos_factores",
        "alfa": alfa,
        "total_observaciones": int(len(df)),
        "efectos": efectos,
        "conclusion": conclusion,
        "tabla_anova": tabla_anova,
    }
