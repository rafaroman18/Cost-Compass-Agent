"""Fuentes de los tablas (ficheros CSV) para citar en las respuestas del RAG."""

from src.output_types.source import Source

TABLE_SOURCES = {
    "ipv": Source(
        title="Índice de Precios de Vivienda (IPV) por comunidad autónoma, 2020-2026",
        publisher="INE",
        url="https://www.ine.es/jaxiT3/Tabla.htm?t=79563&L=0",
        notes="Fichero: Housing/IPV por CCAA 2020_2026.csv. Base 2025 = 100. Último periodo: 2026T2.",
    ),
    "epa": Source(
        title="Tasa de paro (EPA) por comunidad autónoma, sexo, edad y trimestre, 2020T1-2026T3",
        publisher="INE",
        url="https://www.ine.es/jaxiT3/Tabla.htm?t=65334",
        notes="Fichero: Employment/Tasa paro por CCAA por edad por sexo por trimestres 2020_2026.csv. Porcentaje. Los valores ausentes (muestras pequeñas) son NULL.",
    ),
    "ipc": Source(
        title="Índice de Precios de Consumo (IPC), índice general y por grupos ECOICOP v2, 2020M01-2026M10",
        publisher="INE",
        url="https://www.ine.es/jaxiT3/Tabla.htm?t=76125",
        notes="Fichero: Prices/IPC - indice general por grupos - 2020_2026.csv. Solo el índice; las tasas anual y mensual se calculan en SQL.",
    ),
    "pvpc": Source(
        title="PVPC 2.0TD, término de energía, media mensual por territorio",
        publisher="Red Eléctrica (REE)",
        url="https://www.ree.es/es/datos/mercados/precios-mercados-tiempo-real",
        notes="Fichero: Energy/PVPC - 2020_2026.csv. Valor en EUR/MWh. Uso informativo no comercial: citar a REE y la fecha de actualización.",
    ),
}
