"""Registro de eventos de seguridad (auditoría).

Una línea JSON por evento en el logger `gym.seguridad` (stdout del contenedor). Nunca se registran contraseñas,
tokens ni contenido de salud: solo el tipo de evento, ids numéricos, IP y ruta.
"""

import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any

logger = logging.getLogger("gym.seguridad")


def configurar_logging() -> None:
    if logger.handlers:
        return
    h = logging.StreamHandler(sys.stdout)
    h.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(h)
    logger.setLevel(logging.INFO)
    logger.propagate = False


_PROHIBIDOS = {"password", "token", "cookie", "notas", "lesiones", "alergias", "condiciones"}


def evento(tipo: str, /, nivel: int = logging.INFO, **campos: Any) -> None:
    limpio = {k: v for k, v in campos.items() if k not in _PROHIBIDOS and v is not None}
    logger.log(nivel, json.dumps({"ts": datetime.now(UTC).isoformat(), "evento": tipo, **limpio}, ensure_ascii=False))
