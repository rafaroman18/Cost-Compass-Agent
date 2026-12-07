from pydantic import BaseModel, Field
from src.output_types.source import Source

class SQLResult(BaseModel):
    query: str = Field(description="La consulta SQL ejecutada.")
    columns: list[str] = Field(description="Las columnas de la información obtenida.")
    rows: list[list[float | str | None]] = Field(description="Las filas de la información obtenida.")
    row_count: int = Field(description="Número de filas obtenidas.")
    truncated: bool = Field(description="Indica si la información está limitada o truncada.")
    sources: list[Source] = Field(description="Lista de las fuentes consultadas para obtener la información.")