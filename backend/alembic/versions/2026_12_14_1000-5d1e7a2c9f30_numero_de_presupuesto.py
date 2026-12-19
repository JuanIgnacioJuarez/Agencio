"""numero de presupuesto

Número correlativo por agencia (0001, 0002...) para el PDF y para hablar del presupuesto.
Lo asigna la base con un trigger, así ningún camino de alta (API, asistente, tests) se lo
puede saltear ni repetir.

Revision ID: 5d1e7a2c9f30
Revises: b07c7ddeafbe
Create Date: 2026-12-14 10:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "5d1e7a2c9f30"
down_revision: str | None = "b07c7ddeafbe"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FUNCION = """
CREATE FUNCTION asignar_numero_presupuesto() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.numero IS NULL THEN
        -- Dos altas a la vez en la misma agencia leerían el mismo máximo: el candado
        -- (por agencia, hasta el fin de la transacción) las pone en fila.
        PERFORM pg_advisory_xact_lock(hashtextextended('presupuesto:' || NEW.agencia_id, 0));
        SELECT coalesce(max(numero), 0) + 1 INTO NEW.numero
        FROM presupuesto WHERE agencia_id = NEW.agencia_id;
    END IF;
    RETURN NEW;
END $$
"""


def upgrade() -> None:
    op.add_column("presupuesto", sa.Column("numero", sa.Integer(), nullable=True))
    # Los que ya existen se numeran por fecha de alta.
    op.execute(
        "UPDATE presupuesto p SET numero = n.numero FROM ("
        " SELECT id, row_number() OVER (PARTITION BY agencia_id ORDER BY creado_en, id) AS numero"
        " FROM presupuesto) n WHERE p.id = n.id"
    )
    op.alter_column("presupuesto", "numero", nullable=False)
    op.create_unique_constraint(
        op.f("uq_presupuesto_numero"), "presupuesto", ["agencia_id", "numero"]
    )
    op.create_check_constraint(op.f("ck_presupuesto_numero_positivo"), "presupuesto", "numero > 0")
    op.execute(FUNCION)
    op.execute(
        "CREATE TRIGGER numero_presupuesto BEFORE INSERT ON presupuesto"
        " FOR EACH ROW EXECUTE FUNCTION asignar_numero_presupuesto()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER numero_presupuesto ON presupuesto")
    op.execute("DROP FUNCTION asignar_numero_presupuesto()")
    op.drop_constraint(op.f("ck_presupuesto_numero_positivo"), "presupuesto", type_="check")
    op.drop_constraint(op.f("uq_presupuesto_numero"), "presupuesto", type_="unique")
    op.drop_column("presupuesto", "numero")
