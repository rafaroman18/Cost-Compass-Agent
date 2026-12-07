# Simplified Overview

```
Question ─► Agent (LLM) ◄──► Tools
                │             · rag_search
                │             · sql_query
                │             · API tools
                ▼             · chart_tool
        Answer + sources
```

- **Agent**: a single agent (Pydantic AI + GPT). It decides which tools to call, in which order and how many times, and writes the final answer with its sources. There is no separate router.
- **Tools**: executed by code. `rag_search` uses the best strategy from the benchmark (BM25, 10 chunks); `sql_query` validates and runs SQL in read-only mode; the API tools call the INE and Red Eléctrica; `chart_tool` draws the charts. Each tool returns its data together with its source.

## Two Project Blocks

| Block | What is compared | What stays fixed |
|---|---|---|
| **A. RAG Benchmark** | Retrieval strategies (naive, BM25, hybrid, reranking) | Corpus, chunks and embedding model |
| **B. Agent evaluation** | Nothing is compared: the final agent is scored on the validation set | The chosen strategy (BM25, 10 chunks) and the GPT model |

## Steps

1. **Domain and data**: pick a topic with documents and tables that complement each other.
2. **Evaluation set**: 92 labeled questions (document, SQL, both, API, unanswerable).
3. **LLM layer**: Pydantic AI agent with GPT.
4. **RAG benchmark** (block A): four retrieval strategies, results table and error analysis.
5. **SQL tool**: schema, validation, retries; evaluated separately.
6. **Agent**: one agent with the RAG, SQL, API and chart tools, and an answer with sources.
7. **Agent evaluation** (block B): run the agent on the validation set and score the answers.
8. **Presentation**: demo, API, README in English with error analysis and limitations.

## What You Measure at Each Step

- Step 4: recall@k and MRR (file and page criterion).
- Step 5: *execution accuracy*.
- Step 6: none, the agent is checked by hand with example questions.
- Step 7: correct answer by category, correct source, tool used, abstention on unanswerable questions, and tokens and cost per question.

## Blocks

```
Block       Table (SQL)        Documents (RAG)        API (optional)
Housing     Price index        10-30 reports          —
Employment  EPA (Labour Force) 10-30 press releases   Statistics API
Prices      CPI                10-30 press releases   —
Energy      Historical prices  Regulations & reports  Electricity price API
```
