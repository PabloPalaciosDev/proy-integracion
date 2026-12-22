"""Configuración por variables de entorno (pydantic-settings).

Se lee de variables de entorno y, si existe, de `backend/.env` (desarrollo).
En Docker las variables llegan desde el `.env` de la raíz vía `env_file`.
"""

from datetime import date, datetime
from functools import lru_cache
from zoneinfo import ZoneInfo

from pydantic_settings import BaseSettings, SettingsConfigDict

SECRET_KEY_POR_DEFECTO = "cambia-esto-en-produccion"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Seguridad
    secret_key: str = SECRET_KEY_POR_DEFECTO
    jwt_algoritmo: str = "HS256"
    jwt_expira_minutos: int = 60 * 24 * 30  # 30 días: app personal en el móvil
    cookie_nombre: str = "gym_session"
    # Secure=True en producción. Solo se desactiva en desarrollo local (http).
    cookie_secure: bool = True
    # Clave Fernet para cifrar campos de salud en reposo (opcional: si falta se deriva de SECRET_KEY)
    datos_clave: str = ""

    # Dominio público (sin protocolo), p. ej. gym.midominio.com
    domain: str = "localhost"
    # Orígenes extra para CORS separados por coma (opcional)
    cors_extra_origins: str = ""

    # Carpeta con la PWA compilada (imagen única). Vacío: solo API (desarrollo con Vite)
    static_dir: str = ""

    # Base de datos
    database_url: str = "sqlite:///./data/gym.db"

    # Rate limit de /auth/login: intentos por ventana (segundos) e IP
    login_max_intentos: int = 5
    login_ventana_seg: int = 60

    # Zona horaria para calcular "hoy" y las semanas
    zona_horaria: str = "UTC"

    def validar_produccion(self) -> None:
        """Con cookie Secure (producción) exige una SECRET_KEY propia y larga. Nunca vacía."""
        if not self.secret_key.strip():
            raise RuntimeError("SECRET_KEY está vacía. Defínela en el .env.")
        if self.cookie_secure and (self.secret_key == SECRET_KEY_POR_DEFECTO or len(self.secret_key) < 32):
            raise RuntimeError(
                "Configura SECRET_KEY (mínimo 32 caracteres) en el .env antes de arrancar en producción."
            )

    @property
    def cors_origins(self) -> list[str]:
        origins = [f"https://{self.domain}"]
        origins += [o.strip() for o in self.cors_extra_origins.split(",") if o.strip()]
        return origins


@lru_cache
def get_settings() -> Settings:
    return Settings()


def ahora() -> datetime:
    return datetime.now(ZoneInfo(get_settings().zona_horaria))


def hoy() -> date:
    return ahora().date()
