from pydantic import BaseModel, Field
from src.output_types.source import Source

class Chunks(BaseModel):
    text: str = Field(description="El texto extraído del documento.")
    source: Source = Field(description="La fuente de dónde se ha extraído este trozo de información.")


class RAGResult(BaseModel):
    data_to_retrieve: str = Field(description="La información solicitada.")
    chunks: list[Chunks] = Field(description="Los textos de información recuperados a partir de la información requerida. Incluyen además su fuente.")
    message: str = Field(default="", description="Aviso sobre la búsqueda, por ejemplo si se ha alcanzado el límite de búsquedas.")
