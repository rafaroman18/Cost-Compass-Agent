# Step 4 - RAG Benchmark

I compared four ways of retrieving chunks from the PDFs, always with the same chunks and the same embedding model, to decide which one the agent will use in `rag_search`. **I'm going with BM25.**

## What I compared

| Strategy | How it works |
|---|---|
| Naive | `bge-m3` embeddings and cosine similarity |
| BM25 | Keywords. Spanish stopwords removed, Snowball stemmer |
| Hybrid | Naive + BM25 merged with Reciprocal Rank Fusion (RRF) |
| Reranking | The top 30 of Hybrid, reordered with `bge-reranker-v2-m3` |

I left out query rewriting. It needs an LLM and I wanted to compare only the retrievers.

The code is in `src/retrieval/` and the evaluation in `evaluate_retrieval.py`.

## How I measured

I used the 39 questions of the validation set whose answer is in a PDF (24 `doc` and 15 `both`). A question counts as solved if one of the retrieved chunks comes from the right file and page. I report two numbers:

- **Recall@k:** in how many questions the right chunk is in the top k.
- **MRR:** how high the first right chunk is (1 if it is the first one).

I did it with two criteria. The strict one needs the same file and page. The lenient one only needs the same file. The real performance is somewhere in between.

## Results

Strict criterion (file and page), 10 chunks:

| Strategy | Recall@10 | MRR | Time per question |
|---|---|---|---|
| Naive | 0.67 | 0.39 | 0.04 s |
| BM25 | 0.69 | 0.43 | 0.02 s |
| Hybrid | 0.67 | 0.43 | 0.06 s |
| Reranking | 0.77 | 0.53 | 4.7 s |

Lenient criterion (file only), 10 chunks:

| Strategy | Recall@10 | MRR | Time per question |
|---|---|---|---|
| Naive | 0.90 | 0.70 | 0.05 s |
| BM25 | 0.90 | 0.68 | 0.03 s |
| Hybrid | 0.90 | 0.74 | 0.08 s |
| Reranking | 0.92 | 0.75 | 4.6 s |

## Why BM25

- It has the best recall of the fast strategies with the strict criterion, and it ties with the rest with the lenient one.
- It takes about 20 ms per question.
- It doesn't need the embedding model or the embeddings file, so the agent starts faster and uses less memory.
- Reranking is better (0.77 recall, 0.53 MRR), but 4.7 s on every search is too much for the agent. When I reduced the candidates to bring it down to 1.3 s, the recall was the same as Hybrid's and only the MRR kept some of the gain.
- Hybrid didn't help. It gives practically the same as Naive, so the vector part seems to pull the result.

The agent will receive **5 chunks**. With BM25 and the lenient criterion, going from 5 to 10 chunks doesn't change anything, and with the strict one it only gains one question.

## Things to keep in mind

- With the lenient criterion, around 90% of the questions find the right document in the top 10. The strict criterion is lower because in several questions the document is right but the page is not, so the numbers are a lower bound.
- Only two questions are never found, even by file: `BOTH-01` and `BOTH-10`, about the minimum wage against inflation. The question mixes two topics and the CPI press notes win over the BOE. The BOE of 2023 also writes `1080` and the question says `1.080`. The agent will send a more focused query to the documents, so I'll check this again when the whole agent is working.
- `both` questions are evaluated with the whole question, which is not exactly what the agent will do.
- There are only 39 questions, so one question is 2.6 points. Small differences between strategies are not conclusive.

## Results files

`RAG_evaluation_results_<criterion>_<chunks>_chunks.csv` has the result of each question and `..._summary.csv` the table above. They contain only metrics, no text from the PDFs.
