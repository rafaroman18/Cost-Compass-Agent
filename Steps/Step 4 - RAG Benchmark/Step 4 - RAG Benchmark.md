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

## What I changed in the chunks

In the first version each chunk contained only the text of the page. Many chunks don't say which law or report they come from ("the limit applies until 31 December 2023"), so a query with the name of the law could not find them. In the second version **I added the title of the document (from `DOCUMENT_SOURCES`) at the beginning of each chunk**, without counting its tokens, and I regenerated the chunks and the embeddings. Both versions are compared below.

## How I measured

I used the 39 questions of the validation set whose answer is in a PDF (24 `doc` and 15 `both`). **The criterion is the page:** a question counts as solved only if one of the retrieved chunks comes from the right file **and** the right page of the same source. I want the strategy to bring the information from the right section of the document, not just from the right document. It is a strict criterion, so the numbers are a lower bound of what the agent will really find.

- **Recall@k:** in how many questions the right chunk is in the top k.
- **MRR:** how high the first right chunk is (1 if it is the first one).

All the results are with 10 chunks.

## Results

With the title in each chunk (final version):

| Strategy | Recall@10 | MRR | Time per question | Failed questions |
|---|---|---|---|---|
| Naive | 0.77 | 0.49 | 0.04 s | 9 |
| BM25 | 0.90 | 0.51 | 0.03 s | 4 |
| Hybrid | 0.90 | 0.50 | 0.07 s | 4 |
| Reranking | 0.90 | 0.65 | 2.1 s | 4 |

Before, with only the text of the page:

| Strategy | Recall@10 | MRR | Time per question | Failed questions |
|---|---|---|---|---|
| Naive | 0.67 | 0.39 | 0.05 s | 13 |
| BM25 | 0.69 | 0.43 | 0.02 s | 12 |
| Hybrid | 0.67 | 0.43 | 0.08 s | 13 |
| Reranking | 0.67 | 0.50 | 1.3 s | 13 |

**Adding the title improved every strategy**, and BM25, Hybrid and Reranking went from about 0.67 to 0.90 (BM25 solves 8 more questions out of 39). The change fixed the questions that name a law or a report, such as `DOC-12`, `DOC-13`, `DOC-18`, `DOC-21`, `BOTH-01`, `BOTH-10` and `BOTH-11`, because the title brings the right document up. Naive improved less (0.77), probably because the title is only a few words inside a vector of 400 tokens, while for the keywords of BM25 it is a strong signal.

## Why BM25 with 10 chunks

- **BM25.** It ties with Hybrid and Reranking in recall (0.90) and it is the fastest (about 25 ms per question). It doesn't need the embedding model or the embeddings file, so the agent starts faster and uses less memory.
- **Reranking improves the order, not the recall.** Its MRR is the best (0.65), but it finds the same number of questions and it takes 2.1 s on every search, which is too much when the agent can do several searches per question.
- **Hybrid didn't help.** It gives the same recall as BM25 and it is slower.
- **10 chunks.** In the first version, going from 5 to 10 chunks gained one question with BM25 (26 to 27 out of 39) and more with the other strategies. I did not repeat the 5-chunk run with the new chunks. The price of 10 is that the LLM reads twice as much text for each search.

## Which questions fail

BM25 fails 4 of the 39 questions. **3 fail with all four strategies:** `DOC-10`, `BOTH-03` and `BOTH-14`. The files and pages that each strategy returned are in the `failed` column of the summary file.

| Question | Expected | BM25 returns | What happens |
|---|---|---|---|
| `DOC-10` | BOE-A-2026-4667, p. 1 | only BOE-A-2026-2547 | Wrong file |
| `BOTH-03` | INE EPA 2021-T4, p. 2 | EPA notes of other years, and p. 6, 7 and 16 of 2021-T4 | Right file, wrong page |
| `BOTH-09` | INE EPA 2025-T4, p. 1 | p. 3, 4 and 5 of 2025-T4 | Right file, wrong page |
| `BOTH-14` | SEPE annual report 2025, p. 31 | p. 20 and 21 | Right file, wrong page |

- **`DOC-10` is a new failure.** Before the title it was solved. Both documents are decree-laws of 2026 with similar titles, and the title now pushes the wrong one to the top. I think the title is working against it here, but I haven't checked the chunks.
- **`BOTH-03` and `BOTH-09`** are about the quarterly press notes of the EPA. The notes of every year have almost the same title and the same words, and only the year changes, so the strategies bring the same section of other years.
- **`BOTH-09` fails only with BM25** and `BOTH-15` (BdE projections, p. 3) fails only with Hybrid and Reranking, with the right file and other pages. Both are one question out of 39, so I don't read much into them.
- Before the title the main problem was the file (`DOC-12`, `DOC-13`, `BOTH-01`, `BOTH-10`). Now the right file is almost always found and what fails is the page.

## Things to keep in mind

- `both` questions are evaluated with the whole question, which is not exactly what the agent will do.
- There are only 39 questions, so one question is 2.6 points. Small differences between strategies are not conclusive, but the jump from 0.69 to 0.90 is large.
- The title was added at the beginning of the chunk without limiting its tokens, so some chunks are slightly longer than the 400 tokens of the splitter.
- Reranking runs with 10 candidates. More candidates would improve it, at the cost of time.
- I still have to check the effect on the whole agent: before this change the agent answered 58 % of the document questions correctly.

## Results files

`RAG_evaluation_results.csv` has the result of each question and `RAG_evaluation_results_summary.csv` the first table above (with the title). The files `RAG_evaluation_results_10_chunks*.csv` and `RAG_evaluation_results_5_chunks*.csv` are the runs with the first version of the chunks. The `failed` column lists, for each strategy, the questions it fails and the file and page of the chunks it returned. They contain only metrics and file names, no text from the PDFs.
