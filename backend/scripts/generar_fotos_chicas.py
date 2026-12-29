"""Genera las versiones chicas de las fotos subidas antes de que existieran.

Hace falta una sola vez por base: las fotos nuevas ya se guardan con las suyas. No toca
los originales, y se puede repetir: saltea las que ya están. No usa la IA.

    uv run python -m scripts.generar_fotos_chicas
"""

from sqlalchemy import create_engine, select

from app.almacenamiento import get_almacen
from app.archivos_foto import guardar_chicas, ruta_chica
from app.core.config import get_settings
from app.db.session import SessionLocal, fijar_agencia
from app.imagenes import ANCHOS_CHICOS, ImagenInvalida, preparar
from app.models import Agencia, FotoVehiculo


def main() -> None:
    almacen = get_almacen()
    hechas = salteadas = fallidas = 0
    with create_engine(get_settings().migrations_database_url).connect() as conexion:
        agencias = list(conexion.scalars(select(Agencia.id)))
    for agencia_id in agencias:
        with SessionLocal() as db:
            fijar_agencia(db, agencia_id)
            rutas = list(db.scalars(select(FotoVehiculo.ruta)))
        for ruta in rutas:
            # La más grande se guarda última: si está, están todas.
            if almacen.leer(ruta_chica(ruta, ANCHOS_CHICOS[-1])) is not None:
                salteadas += 1
                continue
            original = almacen.leer(ruta)
            try:
                if original is None:
                    raise ImagenInvalida("no está el archivo original")
                guardar_chicas(almacen, ruta, preparar(original))
                hechas += 1
            except ImagenInvalida as error:
                fallidas += 1
                print(f"  {ruta}: {error}")
    print(f"Agencias: {len(agencias)}. Generadas: {hechas}. Ya estaban: {salteadas}.", end=" ")
    print(f"Con problemas: {fallidas}.")


if __name__ == "__main__":
    main()
