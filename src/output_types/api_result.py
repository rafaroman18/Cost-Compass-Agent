from pydantic import BaseModel, Field
from src.output_types.source import Source

class APIResult(BaseModel):
    request: str = Field(description="Qué se ha consultado a la API.")
    unit: str = Field(description="La unidad de los valores obtenidos.")
    columns: list[str] = Field(description="Las columnas de la información obtenida.")
    rows: list[list[float | str | None]] = Field(description="Las filas de la información obtenida.")
    summary: str = Field(description="Resumen de los datos o mensaje si no hay datos disponibles.")
    retrieved_at: str = Field(description="Fecha y hora en que se consultó la API.")
    sources: list[Source] = Field(description="Lista de las fuentes consultadas para obtener la información.")
