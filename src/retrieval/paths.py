from pathlib import Path

# Project root: src/retrieval/paths.py -> src/retrieval -> src -> root
ROOT = Path(__file__).resolve().parents[2]

# Data generated in Step 4 (gitignored, regenerated with the Step 4 scripts)
STEP4_DIR = ROOT / "Steps" / "Step 4 - RAG Benchmark"
CHUNKS_PATH = STEP4_DIR / "chunks.jsonl"
EMBEDDINGS_PATH = STEP4_DIR / "embeddings.npy"
