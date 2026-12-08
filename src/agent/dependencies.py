from dataclasses import dataclass, field
from src.retrieval.bm25 import BM25_Retriever
from src.output_types.chart_result import ChartResult
from sqlite3 import Cursor

@dataclass
class Dependencies:
    retriever: BM25_Retriever
    db_cur: Cursor
    charts: list[ChartResult] = field(default_factory=list)
    rag_calls: int = 0
