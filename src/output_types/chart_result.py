from typing import Literal
from pydantic import BaseModel, Field

class ChartSeries(BaseModel):
    name: str = Field(description="Nombre de la serie, aparece en la leyenda.")
    values: list[float | None] = Field(description="Un valor por cada etiqueta, en el mismo orden. None si falta el dato.")

class ChartResult(BaseModel):
    chart_type: Literal["line", "bar"] = Field(description="Tipo de gráfica: line (evolución en el tiempo) o bar (comparación).")
    title: str = Field(description="Título de la gráfica.")
    x_label: str = Field(description="Nombre del eje horizontal.")
    y_label: str = Field(description="Nombre del eje vertical, con su unidad.")
    labels: list[str] = Field(description="Las etiquetas del eje horizontal (periodos, territorios...).")
    series: list[ChartSeries] = Field(description="Las series de datos que se dibujan.")
    file_path: str = Field(description="Ruta de la imagen PNG generada.")
    message: str = Field(description="Mensaje sobre el resultado de la creación de la gráfica.")
