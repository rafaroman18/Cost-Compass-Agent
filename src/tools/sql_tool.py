from pydantic_ai import RunContext, ModelRetry
from src.output_types.source import Source
from src.output_types.sql_result import SQLResult
from src.agent.dependencies import Dependencies
import sqlite3
from src.utils.table_sources import TABLE_SOURCES
import re
from src.utils.logging_config import setup_logging
import logging

setup_logging()
logger = logging.getLogger(__name__)

MAX_ROWS=100

async def sql_tool(ctx: RunContext[Dependencies], query: str) -> SQLResult:
    """
        Herramienta: obtiene información relevante de la BBDD.

        SQL: cifras exactas de las tablas estadísticas (solo SELECT).

        Tablas:
        - ipv(ccaa, medida, periodo, valor): índice de precios de vivienda. ccaa es "Nacional" o una comunidad (por ejemplo "Madrid, Comunidad de", "Balears, Illes", "Cataluña"). medida: "Índice", "Variación trimestral", "Variación anual" o "Variación en lo que va de año". periodo trimestral, por ejemplo "2026T2" (de 2020T1 a 2026T2).
        - epa(sexo, ccaa, edad, periodo, tasa): tasa de paro. sexo: "Ambos sexos", "Hombres" o "Mujeres". edad: "Total", "Menores de 25 años", "25 y más años", "De 16 a 19 años", "De 20 a 24 años", "De 25 a 54 años" o "De 55 y más años". periodo trimestral, por ejemplo "2026T3" (de 2020T1 a 2026T3). ccaa: "Total Nacional" o una comunidad.
        - ipc(grupo_codigo, grupo, periodo, indice): índice de precios de consumo por grupo. grupo_codigo va de "00" (índice general) a "13". periodo mensual, por ejemplo "2026-10" (de 2020-01 a 2026-10).
        - pvpc(territorio, mes, valor): precio regulado de la luz (PVPC). territorio: "Península", "Canarias", "Baleares", "Ceuta" o "Melilla". mes con formato "2026-10" (de 2021-06 a 2026-10).

        Antes de filtrar por un texto que no conozcas (comunidad, grupo, medida), consulta los valores distintos de esa columna.

        Args:
            ctx: Estado del agente.
            query: La información solicitada.

        Returns:
            SQLResult(BaseModel): la información solicitada junto con las fuentes y otros datos.
    """

    logger.info("SQL ← consulta: %s", query)
    
    # Checking if the query contains a control word
    not_allowed = ['INSERT', 'UPDATE', 'DELETE', 'DROP', 'ALTER', 'CREATE', 'REPLACE', 'ATTACH', 'PRAGMA', 'VACUUM']
    for n in not_allowed:
        if n.lower() in query.lower():
            raise ModelRetry('La consulta diseñada contiene acciones no permitidas: INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, REPLACE, ATTACH, PRAGMA o VACUUM.')

    # Checking if there is only a sentence
    if ';' in query.strip().rstrip(';'):
        raise ModelRetry('La consulta debe contener una única sentencia.')

    # Executing the query
    try:

        ctx.deps.db_cur.execute(query)
        
        # Obtaining the columns name
        columns = [d[0] for d in ctx.deps.db_cur.description]

        # Asking for one row more to know if the result was cut
        rows = ctx.deps.db_cur.fetchmany(MAX_ROWS + 1)
        truncated = len(rows) > MAX_ROWS
        rows = [list(r) for r in rows[:MAX_ROWS]]

    except sqlite3.Error as e:
        raise ModelRetry(f'Detectado error en la consulta lanzada: {str(e)}')

    # Obtaining the sources of the query
    sources = [s for table, s in TABLE_SOURCES.items() if re.search(rf"\b{table}\b", query.lower())]

    logger.info("SQL → %d rows: %s...", len(rows), [r for r in rows[:1]])

    # Fulfilling the SQLResult
    return SQLResult(query=query, columns=columns, rows=rows, row_count=len(rows), truncated=truncated, sources=sources)


