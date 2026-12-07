import uuid
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdMixin, TimestampMixin
from app.models.enums import (
    CARROCERIAS_AUTO,
    CARROCERIAS_MOTO,
    Carroceria,
    Color,
    Combustible,
    EstadoVehiculo,
    Moneda,
    Origen,
    TipoVehiculo,
    Transmision,
    pg_enum,
)


def _lista_sql(valores) -> str:
    return ", ".join(f"'{v.value}'" for v in valores)


class Vehiculo(IdMixin, TimestampMixin, Base):
    __tablename__ = "vehiculo"
    __table_args__ = (
        ForeignKeyConstraint(
            ["agencia_id", "sucursal_id"],
            ["sucursal.agencia_id", "sucursal.id"],
            name="fk_vehiculo_sucursal_misma_agencia",
        ),
        # Permite que las tablas hijas (fotos, movimientos...) apunten a (agencia_id, id)
        # y así la base garantiza que pertenecen a la misma agencia que el vehículo.
        UniqueConstraint("agencia_id", "id", name="uq_vehiculo_agencia_id_id"),
        CheckConstraint(
            f"(tipo_vehiculo = 'auto' AND carroceria IN ({_lista_sql(CARROCERIAS_AUTO)}))"
            f" OR (tipo_vehiculo = 'moto' AND carroceria IN ({_lista_sql(CARROCERIAS_MOTO)}))",
            name="carroceria_segun_tipo",
        ),
        CheckConstraint(
            "tipo_vehiculo = 'auto' OR cilindrada IS NOT NULL", name="cilindrada_en_motos"
        ),
        # En consignación el vehículo no es de la agencia: no tiene costo.
        CheckConstraint("origen <> 'consignacion' OR costo IS NULL", name="consignacion_sin_costo"),
        CheckConstraint("(costo IS NULL) = (moneda_costo IS NULL)", name="costo_con_moneda"),
        CheckConstraint("precio >= 0 AND (costo IS NULL OR costo >= 0)", name="montos_positivos"),
        CheckConstraint("kilometraje >= 0", name="kilometraje_positivo"),
        CheckConstraint("anio BETWEEN 1900 AND 2100", name="anio_valido"),
    )

    agencia_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agencia.id", ondelete="CASCADE"), index=True
    )
    sucursal_id: Mapped[uuid.UUID]
    origen: Mapped[Origen] = mapped_column(pg_enum(Origen, "origen"))
    tipo_vehiculo: Mapped[TipoVehiculo] = mapped_column(pg_enum(TipoVehiculo, "tipo_vehiculo"))
    marca: Mapped[str] = mapped_column(String(60))
    modelo: Mapped[str] = mapped_column(String(80))
    version: Mapped[str | None] = mapped_column(String(120))
    anio: Mapped[int] = mapped_column(SmallInteger)
    kilometraje: Mapped[int]
    combustible: Mapped[Combustible] = mapped_column(pg_enum(Combustible, "combustible"))
    transmision: Mapped[Transmision] = mapped_column(pg_enum(Transmision, "transmision"))
    carroceria: Mapped[Carroceria] = mapped_column(pg_enum(Carroceria, "carroceria"))
    cilindrada: Mapped[int | None]  # cc, obligatoria solo en motos
    color: Mapped[Color] = mapped_column(pg_enum(Color, "color"))
    color_detalle: Mapped[str | None] = mapped_column(String(60))
    precio: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    moneda_precio: Mapped[Moneda] = mapped_column(pg_enum(Moneda, "moneda"))
    costo: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))  # privado: solo el dueño
    moneda_costo: Mapped[Moneda | None] = mapped_column(pg_enum(Moneda, "moneda"))
    recibe_permuta: Mapped[bool] = mapped_column(server_default="false")
    patente: Mapped[str | None] = mapped_column(String(10))  # privada: nunca en el panel
    estado: Mapped[EstadoVehiculo] = mapped_column(
        pg_enum(EstadoVehiculo, "estado_vehiculo"),
        server_default=EstadoVehiculo.DISPONIBLE.value,
        index=True,
    )
    descripcion: Mapped[str | None] = mapped_column(Text)
