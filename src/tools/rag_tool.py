from pydantic_ai import RunContext
from src.agent.dependencies import Dependencies
from src.agent.limits import MAX_RAG_CALLS
from src.output_types.rag_result import Chunks, RAGResult
from src.utils.document_sources import DOCUMENT_SOURCES
from src.utils.logging_config import setup_logging
import logging

setup_logging()
logger = logging.getLogger(__name__)

async def rag_tool(ctx: RunContext[Dependencies], data_to_retrieve: str) -> RAGResult:
    """
        Herramienta: busca información en los documentos almacenados (leyes y decretos del BOE, notas de prensa del INE,
        informes del SEPE, de Red Eléctrica, del Banco de España, del Observatorio de Vivienda y del Ministerio de Agricultura).

        Úsala para explicaciones, normativa y contexto: qué dice una ley, qué cambió con una reforma, a qué se debió una subida.
        Para cifras exactas de las tablas (índices, tasas de paro, precios de la luz) usa la herramienta de SQL.

        Escribe la consulta con palabras clave y no con la pregunta entera: nombre de la norma o del informe, el año y los
        términos importantes. Por ejemplo: "Real Decreto-ley 32/2021 contrato obra o servicio". Si la pregunta tiene varios temas,
        haz una búsqueda por cada uno. Escribe las cifras como aparecen en los textos (1080, no 1.080).

        Args:
            ctx: Estado del agente y las dependencias creadas.
            data_to_retrieve: Las palabras clave de la información que quieres buscar en los documentos.

        Returns:
            RAGResult: Los 10 fragmentos más relevantes. Cada uno trae su texto y su fuente (documento y página),
            que debes citar al responder.
    """

    ctx.deps.rag_calls += 1

    # Hard limit: the model can ask for several searches in parallel, which the 'prepare' function can't stop
    if ctx.deps.rag_calls > MAX_RAG_CALLS:
        logger.info("RAG ← consulta %d rechazada: límite de búsquedas", ctx.deps.rag_calls)
        return RAGResult(data_to_retrieve=data_to_retrieve, chunks=[],
                         message="Límite de búsquedas alcanzado. No hagas más búsquedas: responde con lo que ya tienes o indica que no encuentras la información.")
    logger.info("RAG ← consulta %d: %s", ctx.deps.rag_calls, data_to_retrieve)

    # Retrieve the data
    data = ctx.deps.retriever.retrieve(data_to_retrieve, k=10)

    # Create the final response
    chunks_res = []
    for c in data:

        # Insert the text
        text = c['chunk']
        source = DOCUMENT_SOURCES[c['file']]
        source = source.model_copy(update={"notes": f"Pág. {c['page']} // {source.notes}"})

        chunks_res.append(Chunks(text=text, source=source))

    logger.info("RAG → %d chunks: %s", len(chunks_res), [(c.source.title, c.source.notes[:8]) for c in chunks_res[:3]])

    # Return the final response
    return RAGResult(data_to_retrieve=data_to_retrieve, chunks=chunks_res)
