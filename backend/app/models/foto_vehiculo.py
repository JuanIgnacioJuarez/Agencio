import uuid

from sqlalchemy import ForeignKey, ForeignKeyConstraint, Index, SmallInteger, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin


class FotoVehiculo(IdMixin, TimestampMixin, Base):
    """Una foto de un vehículo. El archivo está en el almacenamiento (R2); acá, su ruta."""

    __tablename__ = "foto_vehiculo"
    __table_args__ = (
        # Clave compuesta: una foto no puede apuntar al vehículo de otra agencia.
        ForeignKeyConstraint(
            ["agencia_id", "vehiculo_id"],
            ["vehiculo.agencia_id", "vehiculo.id"],
            name="fk_foto_vehiculo_misma_agencia",
            ondelete="CASCADE",
        ),
        # Como mucho una portada por vehículo. Con agencia_id adelante, un insert de otra
        # agencia no choca con este índice (y no se entera de que el vehículo tiene foto):
        # lo frena la FK compuesta.
        Index(
            "uq_foto_vehiculo_portada",
            "agencia_id",
            "vehiculo_id",
            unique=True,
            postgresql_where=text("es_portada"),
        ),
        Index("ix_foto_vehiculo_vehiculo_orden", "vehiculo_id", "orden"),
    )

    agencia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agencia.id", ondelete="CASCADE"), index=True
    )
    vehiculo_id: Mapped[uuid.UUID]
    ruta: Mapped[str] = mapped_column(String(200), unique=True)  # clave del archivo en R2
    orden: Mapped[int] = mapped_column(SmallInteger)
    es_portada: Mapped[bool] = mapped_column(server_default="false")
    ancho: Mapped[int] = mapped_column(SmallInteger)
    alto: Mapped[int] = mapped_column(SmallInteger)
    tamano_bytes: Mapped[int]
