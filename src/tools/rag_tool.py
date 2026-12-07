from pydantic_ai import Agent, RunContext
from src.retrieval.naive import Naive_Retriever
from src.retrieval.bm25 import BM25_Retriever
from src.retrieval.reranking import Reranking_Retriever

async def rag_tool_router(ctx: RunContext[None], data_to_retrieve: str, strategy: str) -> dict:
    """
        Herramienta: obtiene información relevante de la BBDD.

        Ejecuta un agente que crea las distintas consultas SQL para obtener la información solicitada de la BBDD.

        Args:
            ctx: Estado del agente.
            data_to_retrieve: La información solicitada.
            strategy: El tipo de retriever a utilizar para obtener la información (estrategia RAG). Hay 4 tipos: Naive, BM25, Reranking y Rewriting

        Returns:
            dict: Un diccionario que contiene la información requerida y las consultas lanzadas.
    """

    match strategy:
        case "Naive":
            agent = 

        

    # Transform the chunks into text
    retrieved_text = """"""
    for i, c in enumerate(chunks):
        retrieved_text += f"[{i+1}] {c['file']}, page {c['page']}, block: {c['block']}\n{c['chunk']}\n\n" 
        
        return retrieved_text
    
    return {'data': 'Test_data', 'SQL': 'SELECT * FROM precio_vivienda_2024'}
