from decimal import Decimal

from sqlalchemy import Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin
from app.models.enums import EstadoSuscripcion, pg_enum


class Agencia(IdMixin, TimestampMixin, Base):
    __tablename__ = "agencia"

    nombre: Mapped[str] = mapped_column(String(120))
    slug: Mapped[str] = mapped_column(String(60), unique=True)  # URL del panel público
    email: Mapped[str] = mapped_column(String(254))
    telefono: Mapped[str | None] = mapped_column(String(30))
    whatsapp: Mapped[str | None] = mapped_column(String(30))
    logo_ruta: Mapped[str | None] = mapped_column(String(300))  # archivo en R2
    estado_suscripcion: Mapped[EstadoSuscripcion] = mapped_column(
        pg_enum(EstadoSuscripcion, "estado_suscripcion"),
        server_default=EstadoSuscripcion.PRUEBA.value,
    )
    # Límite de gasto de IA propio (USD por mes). Vacío: el general de la configuración.
    # Lo cambia solo el administrador de la plataforma: no hay endpoint que lo exponga.
    limite_ia_usd_mensual: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
