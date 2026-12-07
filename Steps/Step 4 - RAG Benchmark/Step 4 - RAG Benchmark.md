# Step 4 - RAG Benchmark

I compared four ways of retrieving chunks from the PDFs, always with the same chunks and the same embedding model, to decide which one the agent will use in `rag_search`. **I'm going with BM25 and 10 chunks.**

## What I compared

| Strategy | How it works |
|---|---|
| Naive | `bge-m3` embeddings and cosine similarity |
| BM25 | Keywords. Spanish stopwords removed, Snowball stemmer |
| Hybrid | Naive + BM25 merged with Reciprocal Rank Fusion (RRF) |
| Reranking | The top 10 candidates of Hybrid, reordered with `bge-reranker-v2-m3` |

I left out query rewriting. It needs an LLM and I wanted to compare only the retrievers.

The code is in `src/retrieval/` and the evaluation in `evaluate_retrieval.py`.

## How I measured

I used the 39 questions of the validation set whose answer is in a PDF (24 `doc` and 15 `both`). **The criterion is the page:** a question counts as solved only if one of the retrieved chunks comes from the right file **and** the right page of the same source. I want the strategy to bring the information from the right section of the document, not just from the right document. It is a strict criterion, so the numbers are a lower bound of what the agent will really find.

- **Recall@k:** in how many questions the right chunk is in the top k.
- **MRR:** how high the first right chunk is (1 if it is the first one).

I ran the benchmark with 5 and with 10 chunks.

## Results

10 chunks:

| Strategy | Recall@10 | MRR | Time per question |
|---|---|---|---|
| Naive | 0.67 | 0.39 | 0.05 s |
| BM25 | 0.69 | 0.43 | 0.02 s |
| Hybrid | 0.67 | 0.43 | 0.08 s |
| Reranking | 0.67 | 0.50 | 1.3 s |

5 chunks:

| Strategy | Recall@5 | MRR | Time per question |
|---|---|---|---|
| Naive | 0.56 | 0.38 | 0.05 s |
| BM25 | 0.67 | 0.43 | 0.02 s |
| Hybrid | 0.59 | 0.42 | 0.08 s |
| Reranking | 0.62 | 0.49 | 1.3 s |

## Why BM25 with 10 chunks

- **BM25.** It has the best recall with 5 and with 10 chunks. It takes about 20 ms per question, and it doesn't need the embedding model or the embeddings file, so the agent starts faster and uses less memory.
- **Reranking improves the order, not the recall.** Its MRR is the best (0.50), so it puts the right chunk higher, but with 10 chunks it finds the same number of questions as Naive and Hybrid, and it takes 1.3 s on every search. In an earlier run with 30 candidates it reached 0.77 recall and 0.53 MRR, but it took 4.7 s, which is too much for the agent (I don't keep the files of that run).
- **Hybrid didn't help.** It gives practically the same as Naive, so the vector part seems to pull the result.
- **10 chunks.** For BM25, going from 5 to 10 chunks gains one question (26 to 27 out of 39, `DOC-23`) and costs nothing in time. It is a small gain, but finding the right page matters to me, and the other strategies gain more from the extra chunks (Naive goes from 0.56 to 0.67). The price is that the LLM reads twice as much text for each search, so I'll keep an eye on the length of the context and the answers.

## Which questions fail

With 10 chunks BM25 fails 12 of the 39 questions. **10 questions fail with all four strategies:** `DOC-12`, `DOC-13`, `DOC-18`, `DOC-21`, `BOTH-01`, `BOTH-03`, `BOTH-08`, `BOTH-10`, `BOTH-11` and `BOTH-14`. The same 10 fail with 5 chunks. I checked each BM25 failure against the sources of the validation set. The files and pages that each strategy returned are in the `failed` column of the summary files.

**8 questions find the right file but not the right page:**

| Question | Expected | BM25 returns | Kind |
|---|---|---|---|
| `DOC-11` | BOE-A-2023-3982, p. 3 | p. 2 | Next page |
| `DOC-21` | BOE-A-2022-7843, pp. 6 and 11 | p. 12, 26, 38 | Next page |
| `BOTH-03` | INE EPA 2021-T4, p. 2 | p. 1 | Next page |
| `BOTH-08` | BOE-A-2022-7843, p. 11 | p. 12, 26 | Next page |
| `BOTH-14` | SEPE annual report 2025, p. 31 | p. 19, 20, 21, 34 | Close |
| `DOC-01` | BOE-A-2023-12203, p. 9 | p. 43, 48, 52, 53 | Far |
| `DOC-18` | INE CPI note 2022-03, p. 1 | p. 14 | Far |
| `BOTH-11` | INE EPA 2020-T2, p. 3 | p. 1, 10, 17 | Far |

- In four of them the page is the one next to the right one. I think the passage is probably at the edge between two pages, or the reference page is not the same one the chunk is assigned to. I haven't opened the pages to check it. If I allowed one page of difference, BM25 would go from 0.69 to about 0.79 recall (31 of 39). `DOC-11` is actually solved by Naive, Hybrid and Reranking.
- In the "far" cases the same terms appear in many pages of the same document. For example, the Ley 12/2023 mentions the "gran tenedor" all over the text, but the definition is on page 9.
- With 5 chunks BM25 also fails `DOC-23` (right file, page 26 instead of 6), which it finds with 10.

**4 questions don't find the right file:**

- `DOC-12` and `DOC-13` (Real Decreto-ley 32/2021 and 2/2024). The SEPE reports repeat the same words (contracts, subsidy, IPREM) in many more chunks and fill the top 10, so the BOE doesn't appear. Naive does bring the right file in both, but with another page.
- `BOTH-01` and `BOTH-10`, about the minimum wage against inflation. The question mixes two topics and the CPI press notes win over the BOE. The BOE of 2023 also writes `1080` and the question says `1.080`. No strategy finds the right file here.

So BM25 puts the right file in the top 10 in 35 of the 39 questions (0.90), and the strict criterion is lower mostly because of the page. The agent will send more focused queries to the documents, so I'll check these cases again when the whole agent is working.

## Things to keep in mind

- `both` questions are evaluated with the whole question, which is not exactly what the agent will do.
- There are only 39 questions, so one question is 2.6 points. Small differences between strategies are not conclusive.
- Reranking runs with 10 candidates in both tables. More candidates would improve it, at the cost of time.

## Results files

`RAG_evaluation_results_<chunks>_chunks.csv` has the result of each question and `..._summary.csv` the tables above. The `failed` column lists, for each strategy, the questions it fails and the file and page of the chunks it returned. They contain only metrics and file names, no text from the PDFs.
