import logging
from datetime import datetime
from pathlib import Path
from typing import Literal
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pydantic_ai import ModelRetry, RunContext
from src.agent.dependencies import Dependencies
from src.output_types.chart_result import ChartResult, ChartSeries
from src.utils.logging_config import setup_logging

setup_logging()
logger = logging.getLogger(__name__)
logging.getLogger("matplotlib").setLevel(logging.WARNING)

CHARTS_DIR = Path(__file__).resolve().parents[2] / "output" / "charts"
MAX_LABELS = 60
MAX_SERIES = 6


async def chart_tool(ctx: RunContext[Dependencies], chart_type: Literal["line", "bar"], title: str, labels: list[str],
                     series: list[ChartSeries], x_label: str = "", y_label: str = "") -> ChartResult:
    """
        Herramienta: crea una gráfica con los datos que ya has obtenido de las otras herramientas.

        Úsala cuando la respuesta mejore con una gráfica: evolución de un dato en el tiempo (line) o comparación entre
        territorios o grupos (bar). Usa solo cifras que te hayan devuelto las herramientas, nunca inventadas ni estimadas.

        Args:
            ctx: Estado del agente y las dependencias creadas.
            chart_type: line para evoluciones en el tiempo, bar para comparaciones.
            title: Título de la gráfica.
            labels: Etiquetas del eje horizontal (por ejemplo los periodos "2025T1", "2025T2"...), máximo 60.
            series: Las series a dibujar (máximo 6). Cada una con su nombre y un valor por etiqueta, en el mismo orden.
            x_label: Nombre del eje horizontal.
            y_label: Nombre del eje vertical, con su unidad (por ejemplo "Tasa de paro (%)").

        Returns:
            ChartResult(BaseModel): los datos de la gráfica y la ruta de la imagen creada.
    """

    logger.info("Gráfica ← %s | %s | %d etiquetas, %d series", chart_type, title, len(labels), len(series))

    # Checking if a chart is already generated
    if ctx.deps.charts:
        return 'Ya se ha generado un gráfico para esta pregunta. No generes otro.'
    
    # Check if the data is correct
    if not series or not labels:
        raise ModelRetry("Hacen falta etiquetas y al menos una serie.")
    if len(labels) > MAX_LABELS or len(series) > MAX_SERIES:
        raise ModelRetry(f"Máximo {MAX_LABELS} etiquetas y {MAX_SERIES} series.")
    for s in series:
        if len(s.values) != len(labels):
            raise ModelRetry(f"La serie '{s.name}' tiene {len(s.values)} valores y hay {len(labels)} etiquetas. Deben coincidir.")

    # Draw the chart (None values are shown as gaps)
    fig, ax = plt.subplots(figsize=(9, 5))
    width = 0.8 / len(series)
    for i, s in enumerate(series):
        values = [v if v is not None else float("nan") for v in s.values]
        if chart_type == "line":
            ax.plot(labels, values, marker="o", label=s.name)
        else:
            ax.bar([x + i * width for x in range(len(labels))], values, width=width, label=s.name)
    if chart_type == "bar":
        ax.set_xticks([x + width * (len(series) - 1) / 2 for x in range(len(labels))], labels)
    ax.set_title(title)
    ax.set_xlabel(x_label)
    ax.set_ylabel(y_label)
    ax.grid(alpha=0.3)
    if len(series) > 1:
        ax.legend()
    plt.setp(ax.get_xticklabels(), rotation=45 if len(labels) > 6 else 0, ha="right" if len(labels) > 6 else "center")
    fig.tight_layout()

    # Save the image
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    file_path = CHARTS_DIR / f"chart_{datetime.now():%Y%m%d_%H%M%S_%f}.png"
    fig.savefig(file_path, dpi=120)
    plt.close(fig)

    result = ChartResult(chart_type=chart_type, title=title, x_label=x_label, y_label=y_label, labels=labels,
                         series=series, file_path=str(file_path), message="Gráfica creada y mostrada al usuario.")

    # Keeping the chart so the interface can show it later
    ctx.deps.charts.append(result)
    logger.info("Gráfica → %s", file_path)

    return result
