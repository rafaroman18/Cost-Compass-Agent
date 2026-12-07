import logging
import unicodedata
from datetime import datetime
from statistics import mean
import httpx
from pydantic_ai import ModelRetry, RunContext
from src.agent.dependencies import Dependencies
from src.output_types.api_result import APIResult
from src.output_types.source import Source
from src.utils.logging_config import setup_logging

setup_logging()
logger = logging.getLogger(__name__)

INE_URL = "https://servicios.ine.es/wstempus/js/ES/DATOS_TABLA/65334"
REE_URL = "https://apidatos.ree.es/es/datos/mercados/precios-mercados-tiempo-real"

REGIONS = ["Total Nacional", "Andalucía", "Aragón", "Asturias, Principado de", "Balears, Illes", "Canarias", "Cantabria",
           "Castilla - La Mancha", "Castilla y León", "Cataluña", "Ceuta", "Comunitat Valenciana", "Extremadura", "Galicia",
           "Madrid, Comunidad de", "Melilla", "Murcia, Región de", "Navarra, Comunidad Foral de", "País Vasco", "Rioja, La"]
SEXES = ["Ambos sexos", "Hombres", "Mujeres"]
AGES = ["Total", "Menores de 25 años", "25 y más años", "De 16 a 19 años", "De 20 a 24 años", "De 25 a 54 años", "De 55 y más años"]


def _norm(text: str) -> str:
    """Lowercases a text and removes its accents, spaces and final dots to compare names."""
    text = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in text if unicodedata.category(c) != "Mn").strip().strip(".").strip()


def _no_data(request: str, unit: str, message: str, now: str) -> APIResult:
    """Result for when the API has no data or is not available."""
    return APIResult(request=request, unit=unit, columns=[], rows=[], summary=message, retrieved_at=now, sources=[])


async def ine_unemployment_tool(ctx: RunContext[Dependencies], region: str = "Total Nacional", sex: str = "Ambos sexos",
                                age: str = "Total", last_n_quarters: int = 1) -> APIResult:
    """
        Herramienta: consulta en la API del INE la última tasa de paro (EPA) publicada.

        Úsala para el dato más reciente (hasta 4 trimestres). Para históricos, rankings o comparaciones usa la herramienta de SQL.

        Args:
            ctx: Estado del agente y las dependencias creadas.
            region: Territorio. Uno de: Total Nacional, Andalucía, Aragón, Asturias, Principado de, Balears, Illes, Canarias,
                Cantabria, Castilla - La Mancha, Castilla y León, Cataluña, Ceuta, Comunitat Valenciana, Extremadura, Galicia,
                Madrid, Comunidad de, Melilla, Murcia, Región de, Navarra, Comunidad Foral de, País Vasco, Rioja, La.
            sex: Ambos sexos, Hombres o Mujeres.
            age: Total, Menores de 25 años, 25 y más años, De 16 a 19 años, De 20 a 24 años, De 25 a 54 años o De 55 y más años.
            last_n_quarters: Cuántos trimestres recientes obtener (de 1 a 4).

        Returns:
            APIResult: La tasa de paro (%) de cada trimestre, con su estado (definitivo o provisional) y la fuente.
    """

    now = datetime.now().isoformat(timespec="seconds")
    n = max(1, min(last_n_quarters, 4))
    request = f"Tasa de paro. {region}. {sex}. {age}. Últimos {n} trimestres."
    logger.info("API INE ← %s", request)

    # Calling the API
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(INE_URL, params={"nult": n, "tip": "AM"})
            response.raise_for_status()
    except httpx.HTTPError as e:
        logger.warning("API INE no disponible: %s", e)
        return _no_data(request, "%", "La API del INE no está disponible ahora mismo.", now)

    # Finding the series that matches the region, sex and age (the name of each series is "a. b. c. d.")
    wanted = {_norm(region), _norm(sex), _norm(age)}
    serie = next((s for s in response.json() if wanted <= {_norm(p) for p in s["Nombre"].split(". ")}), None)
    if serie is None:
        raise ModelRetry(f"No existe esa combinación. Territorios: {REGIONS}. Sexos: {SEXES}. Edades: {AGES}.")

    # Building the rows (the API returns the latest quarter first)
    rows = [[f"{d['Anyo']}{d['T3_Periodo']}", d["Valor"], d["T3_TipoDato"]] for d in serie["Data"]]
    summary = ", ".join(f"{r[0]}: {r[1]} % ({r[2]})" for r in rows)
    logger.info("API INE → %s", summary)

    source = Source(title="Tasa de paro (EPA) por comunidad autónoma, sexo y edad (API del INE, tabla 65334)",
                    publisher="INE (Instituto Nacional de Estadística)",
                    url="https://www.ine.es/jaxiT3/Tabla.htm?t=65334",
                    notes=f"Serie {serie['COD']}. Consultado el {now[:10]}.")

    return APIResult(request=request, unit="%", columns=["periodo", "tasa_paro", "estado"], rows=rows,
                     summary=summary, retrieved_at=now, sources=[source])


async def ree_pvpc_tool(ctx: RunContext[Dependencies], date: str) -> APIResult:
    """
        Herramienta: consulta en la API de Red Eléctrica el precio horario de la luz (PVPC) de un día.

        Úsala para precios por horas de un día concreto: el más barato, el más caro o la media. Solo cubre la península y
        fechas pasadas o, como mucho, mañana. Para la evolución mensual o por territorios usa la herramienta de SQL.

        Args:
            ctx: Estado del agente y las dependencias creadas.
            date: El día a consultar, con formato AAAA-MM-DD.

        Returns:
            APIResult: El precio (EUR/MWh) de cada hora, un resumen con la media, el mínimo y el máximo, y la fuente.
    """

    now = datetime.now().isoformat(timespec="seconds")
    request = f"Precio PVPC por horas del {date} (península)."
    logger.info("API REE ← %s", request)

    try:
        datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        raise ModelRetry("La fecha debe tener el formato AAAA-MM-DD, por ejemplo 2026-11-10.")

    # Calling the API
    params = {"start_date": f"{date}T00:00", "end_date": f"{date}T23:59", "time_trunc": "hour",
              "geo_trunc": "electric_system", "geo_limit": "peninsular", "geo_ids": "8741"}
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(REE_URL, params=params)
    except httpx.HTTPError as e:
        logger.warning("API REE no disponible: %s", e)
        return _no_data(request, "EUR/MWh", "La API de Red Eléctrica no está disponible ahora mismo.", now)

    # The API answers with HTTP 400 when there is no data for that day
    if response.status_code != 200:
        return _no_data(request, "EUR/MWh", f"Red Eléctrica no tiene datos del {date}.", now)

    # Getting the PVPC series (id 1001)
    serie = next((i for i in response.json()["included"] if i["id"] == "1001"), None)
    if serie is None:
        return _no_data(request, "EUR/MWh", f"Red Eléctrica no tiene datos del PVPC del {date}.", now)

    rows = [[v["datetime"][11:16], v["value"]] for v in serie["attributes"]["values"]]
    values = [r[1] for r in rows]
    cheapest = min(rows, key=lambda r: r[1])
    dearest = max(rows, key=lambda r: r[1])
    summary = (f"Media {mean(values):.2f} EUR/MWh. Mínimo {cheapest[1]} a las {cheapest[0]}. "
               f"Máximo {dearest[1]} a las {dearest[0]}.")
    logger.info("API REE → %s", summary)

    source = Source(title="Precio del PVPC por horas, sistema peninsular (REData, serie 1001)",
                    publisher="Red Eléctrica de España (REE)",
                    url="https://www.ree.es/es/datos/apidatos",
                    notes=f"Última actualización de REE: {serie['attributes']['last-update'][:10]}. Consultado el {now[:10]}.")

    return APIResult(request=request, unit="EUR/MWh", columns=["hora", "precio"], rows=rows,
                     summary=summary, retrieved_at=now, sources=[source])
