from typing import Dict, List
from pydantic import BaseModel, Field, field_validator, model_validator


class LoginRequest(BaseModel):
    usuario: str = Field(..., min_length=3, max_length=100)
    password: str = Field(..., min_length=4, max_length=128)


class CrearUsuarioRequest(BaseModel):
    nombre_usuario: str = Field(..., min_length=3, max_length=100)
    password: str = Field(..., min_length=6, max_length=128)
    rol: str = Field(default="usuario", pattern="^(admin|usuario)$")


class AnovaUnoFactorRequest(BaseModel):
    grupos: Dict[str, List[float]] = Field(...)
    alfa: float = Field(default=0.05, gt=0.0, lt=1.0)

    @field_validator("grupos")
    @classmethod
    def validar_grupos(cls, grupos: Dict[str, List[float]]) -> Dict[str, List[float]]:
        if len(grupos) < 2:
            raise ValueError("Se requieren al menos 2 grupos para ANOVA de un factor")
        for nombre, valores in grupos.items():
            if not nombre.strip():
                raise ValueError("El nombre de cada grupo no puede estar vacio")
            if len(valores) < 2:
                raise ValueError(f"El grupo '{nombre}' requiere al menos 2 datos")
        return grupos


class ObservacionDosFactores(BaseModel):
    factor_a: str = Field(..., min_length=1, max_length=100)
    factor_b: str = Field(..., min_length=1, max_length=100)
    valor: float


class AnovaDosFactoresRequest(BaseModel):
    observaciones: List[ObservacionDosFactores] = Field(..., min_length=4)
    alfa: float = Field(default=0.05, gt=0.0, lt=1.0)

    @model_validator(mode="after")
    def validar_niveles(self) -> "AnovaDosFactoresRequest":
        niveles_a = {o.factor_a.strip() for o in self.observaciones if o.factor_a.strip()}
        niveles_b = {o.factor_b.strip() for o in self.observaciones if o.factor_b.strip()}
        if len(niveles_a) < 2:
            raise ValueError("Se requieren al menos 2 niveles en factor_a")
        if len(niveles_b) < 2:
            raise ValueError("Se requieren al menos 2 niveles en factor_b")
        return self
