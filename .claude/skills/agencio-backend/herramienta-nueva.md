# Agregar una herramienta al asistente interno

Las herramientas viven en `backend/app/ia/herramientas.py`. Las usa el asistente
(`app/ia/asistente.py`) y las expone también el servidor MCP (`app/servidor_mcp.py`), sin
tocar nada más: los dos leen `DEFINICIONES` y llaman a `ejecutar`.

## 1. Modelo de entrada

```python
class VerVentas(BaseModel):
    model_config = ConfigDict(extra="forbid")  # un parámetro inventado es un error

    desde: date | None = None
    limite: int = Field(default=10, ge=1, le=20)
```

- Nunca `agencia_id` ni `usuario_id`: salen de la sesión.
- Límites en todo (`max_length`, `le`): el modelo puede mandar cualquier cosa.

## 2. Función

```python
def ver_ventas(datos: VerVentas, db: Session, usuario: Usuario) -> Resultado:
    ...
    return Resultado(_json({...}))
```

- Si escribe, llamá a la función del endpoint (como `crear_presupuesto` con
  `presupuestos.crear`) y devolvé `creado_id`. Sumá el nombre a `ESCRITURAS`.
- **Datos mínimos:** cada token del resultado se relee en todas las vueltas siguientes.
  Sin costos para el vendedor; de un cliente, el nombre y los 3 últimos dígitos del DNI.
  Un campo opcional se manda solo cuando aporta (ver `recibe_permuta`).
- Un error esperable (permisos, datos) se lanza como `HTTPException` o se devuelve con
  `es_error=True`: `ejecutar` se lo pasa al modelo como texto para que corrija o explique.

## 3. Definición para la API

Sumala a `DEFINICIONES`, escrita a mano. La descripción dice cuándo usarla, qué devuelve y
sus límites. El esquema refleja el modelo de entrada, con `"additionalProperties": False`.
Después registrala en `_HERRAMIENTAS`.

## 4. System prompt

Solo si hace falta una regla de uso. Tiene que ser igual para todos los usuarios: lo que
cambia por usuario va en `<contexto>`. Cambiarlo invalida la caché una vez, no pasa nada.

## 5. Tests

En `backend/tests/test_asistente.py`, llamando a `ejecutar` directamente:

- el resultado esperado, y que no traiga datos de más;
- el vendedor (sin costos, solo lo suyo) frente al dueño;
- otra agencia no aparece;
- si escribe, que aplique las mismas reglas que el endpoint.

Actualizá el conjunto de herramientas esperado en `tests/test_servidor_mcp.py`.

## 6. Medir y anotar

- Tamaño del prefijo fijo con `count_tokens` (gratis): herramientas + system.
- Anotá la herramienta y la medición en `docs/decisiones.md` y el README.
- Para probarla con la API real, pasale al usuario el comando de
  `scripts/probar_asistente.py` (cuesta plata: lo corre él).
