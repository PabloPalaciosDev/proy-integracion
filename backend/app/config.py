"""Configuración por variables de entorno (pydantic-settings).

Se lee de variables de entorno y, si existe, de `backend/.env` (desarrollo).
En Render (imagen Docker) las variables llegan como variables de entorno del servicio.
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

    # "produccion" (por defecto, lo más seguro) o "desarrollo". Solo en desarrollo se permite http,
    # una SECRET_KEY corta y la documentación interactiva de la API.
    entorno: str = "produccion"

    # Seguridad
    secret_key: str = SECRET_KEY_POR_DEFECTO
    jwt_algoritmo: str = "HS256"
    jwt_expira_minutos: int = 60 * 24 * 7  # 7 días; en Render se fija con JWT_EXPIRA_MINUTOS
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

    # Usuarios iniciales (Render gratuito no tiene Shell). Solo se crean si no existen; nunca se sobrescriben.
    admin_usuario: str = ""
    admin_password: str = ""
    atleta_usuario: str = ""
    atleta_password: str = ""

    # Rate limit de /auth/login: intentos por ventana (segundos) e IP
    login_max_intentos: int = 5
    login_ventana_seg: int = 60

    # Zona horaria para calcular "hoy" y las semanas
    zona_horaria: str = "UTC"

    @property
    def es_desarrollo(self) -> bool:
        return self.entorno.strip().lower() == "desarrollo"

    def validar_produccion(self) -> None:
        """Falla al arrancar con una configuración insegura. Solo ENTORNO=desarrollo relaja las reglas."""
        if not self.secret_key.strip():
            raise RuntimeError("SECRET_KEY está vacía. Defínela en las variables de entorno.")
        if self.es_desarrollo:
            return
        if self.entorno.strip().lower() != "produccion":
            raise RuntimeError("ENTORNO debe ser 'produccion' o 'desarrollo'.")
        if not self.cookie_secure:
            raise RuntimeError("En producción COOKIE_SECURE debe ser true (cookie solo por HTTPS).")
        if self.secret_key == SECRET_KEY_POR_DEFECTO or len(self.secret_key) < 32:
            raise RuntimeError("Configura SECRET_KEY (mínimo 32 caracteres) antes de arrancar en producción.")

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
