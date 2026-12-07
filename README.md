# Cost Compass

**Spain cost-of-living agent: RAG + SQL + live APIs.**

Cost Compass answers questions about the cost of living in Spain from 2020 to 2026. It crosses four areas (housing, employment, prices and energy), reads official reports and laws, queries statistical tables and calls live public APIs, and it answers with its sources.

> Status: work in progress. Steps 1 to 7 are done, step 8 is pending. See the roadmap below.

## What it can answer

- **Facts in documents:** "What cap did Real Decreto-ley 6/2022 put on rent updates, and until when?"
- **Numbers in tables:** "Which region had the highest unemployment rate in 2026Q3?"
- **Both together:** "Did the minimum wage grow more than prices between 2020 and 2026?"
- **Live data:** "What was the cheapest hour for the electricity price on 10 November 2026?"
- **What it does not know:** when the data is not in the corpus, it says so instead of inventing an answer.

## How it works

```
Question ─► Agent (LLM) ◄──► Tools
                │             · rag_search
                │             · sql_query
                |             · chart_tool
                ▼             · API tools
        Answer + sources
```

- **Agent:** there is no separate router. A single agent receives the question and decides by itself which tools to call, in which order and how many times, until it has enough evidence. Then it writes the answer and cites the sources.
- **Tools:** `rag_search` retrieves passages from the documents, `sql_query` queries the tables in read-only mode, and the API tools call the INE (unemployment) and Red Eléctrica (electricity price) APIs. Each tool returns its data together with its source.
- **Rules:** the system prompt tells the agent to always use the tools, to always cite the source and to say it cannot answer when the information is not in the corpus.

The agent is built with [Pydantic AI](https://ai.pydantic.dev/) and uses an OpenAI GPT model, which is set in the `.env` file.

## Data

| Block | Table (SQL) | Documents (RAG) | API |
|---|---|---|---|
| Housing | Housing price index (INE) | Laws (BOE), housing reports | none |
| Employment | Unemployment rate, EPA (INE) | Labour laws, INE and SEPE reports | INE statistics |
| Prices | Consumer price index (INE) | INE press notes, Banco de España, food consumption | none |
| Energy | Regulated electricity price, PVPC (REE) | Regulation, REE reports | REE electricity prices |

Every source, with its URL, licence and SHA-256 hash, is listed in [`Step 1 - Data and domain.md`](Steps/Step%201%20-%20Data%20and%20domain/Step%201%20-%20Data%20and%20domain.md).

**The data files are not in this repository.** Several licences do not allow redistributing the PDFs, so the repository only contains the manifest. The files are ignored by git.

## Evaluation

The agent is evaluated with 92 questions in Spanish (`Steps/Step 2 - Validation set/eval_set.jsonl`): 33 SQL, 24 document, 15 mixed, 10 API and 10 unanswerable. Each question has a reference answer and its sources. Some questions are traps on purpose, for example a rule that changed in its consolidated version, a repealed law or an index with a different base.

## Roadmap

| Step | Content | Status |
|---|---|---|
| 1 | Domain and data | Done |
| 2 | Validation set | Done |
| 3 | LLM layer: Pydantic AI agent with GPT | Done |
| 4 | RAG benchmark: which retrieval strategy is best | Done |
| 5 | SQL tool, evaluated separately | Done |
| 6 | Agent: tool selection by the LLM and answer with sources | Done |
| 7 | Agent evaluation with the validation set | Done |
| 8 | Demo, API and error analysis | Planned |

The experiment is which RAG strategy works best (naive, BM25, hybrid, reranking), measured with recall@k and MRR.

## Results

### RAG strategies

The RAG strategies are compared in [`Step 4 - RAG Benchmark.md`](Steps/Step%204%20-%20RAG%20Benchmark/Step%204%20-%20RAG%20Benchmark.md). I chose BM25 with 10 chunks.

### Whole agent

I ran the agent on the 92 questions of the validation set with `gpt-5-nano` ([`evaluate_agent.py`](Steps/Step%207%20-%20Agent%20evaluation/evaluate_agent.py), results in [`agent_evaluation_results.csv`](Steps/Step%207%20-%20Agent%20evaluation/agent_evaluation_results.csv)). An LLM judge compares each answer with the reference answer. For questions with numbers I also check the figure automatically.

**The agent answered 77 of 92 questions correctly (84%).** There were no execution errors.

![Accuracy by question type](Steps/Step%207%20-%20Agent%20evaluation/accuracy_by_category.png)

| Type | Questions | Correct | Notes |
|---|---|---|---|
| API | 10 | 10 | It picks the right tool and the live value is correct |
| No answer | 10 | 10 | It never invents data: `can_answer` was false in all 10 |
| SQL | 33 | 31 | 89% of the expected tables were cited |
| Both (documents + tables) | 15 | 12 | The hardest part is combining two sources |
| Documents | 24 | 14 | The weakest type |

What I found interesting:

- **Tables and APIs are solved, documents are not.** The agent writes correct SQL almost every time, and the only two SQL failures are a rounding difference (19.18 % vs 19.19 %) and an ambiguous wording. Documents are where it fails (58 %), and that matches the retrieval benchmark, where BM25 only gets about 69 % recall@10.
- **Most document failures are not wrong facts.** In several of them the agent gave the right figure but added details that are not in the reference (extra conditions, a duration), and the judge is strict with that. A few are real errors: a wrong figure from the wrong report (DOC-06) and the end of a contract type that the agent said still exists (DOC-12). So 84 % is probably a lower bound.
- **It knows when not to answer.** The 10 unanswerable questions (future dates, topics outside the corpus) were all rejected, which was my main concern with a RAG agent.
- **Tool use is sensible.** 87 SQL calls, 58 document searches, 27 API calls and 3 charts. API questions use the API tools, and the mixed ones combine SQL and documents.
- **Cost is low.** The whole run cost 0.18 $ (0.002 $ per question, 1.2 M input and 0.3 M output tokens). The median answer takes 12 s; mixed questions are the slowest (21 s) because they chain several tools.
- **Difficulty does not predict the result.** Easy questions scored 77 %, medium 86 % and hard 85 %. The type of question matters much more than its difficulty.

The source recall for documents is not reported: the first version of the script compared the file name with its folder and always gave 0. It is fixed in the script, but I have not rerun those questions.

## Setup

```bash
python3 -m venv venv_rag_agent
source venv_rag_agent/bin/activate
pip install -r requirements.txt
cp .env_example .env      # then fill in your keys
```

The data files have to be downloaded from the sources listed in the manifest.

## Repository

```
Steps/
  Step 1 - Data and domain/   manifest of sources, licences and hashes
  Step 2 - Validation set/    questions, reference answers and sources
  Step 3 - LLM layer/         notes on the LLM layer
  Step 4 - RAG Benchmark/     retrieval benchmark and results
  Step 7 - Agent evaluation/  evaluation script, results and chart
src/
  agent/                      Pydantic AI agent
  tools/                      rag, sql, API and chart tools
  prompts/                    system prompts
  retrieval/                  naive, BM25, hybrid and reranking retrievers
  utils/                      logging and helpers
General Structure.md          working plan
```

## Limitations

- The corpus is closed: documents and data until November 2026.
- The validation set has 92 questions written by me, so small differences between two strategies are not reliable. The judge is an LLM (the same model as the agent), so the accuracy has some noise.
- The PDFs cannot be shared, so the results can only be reproduced by downloading the sources again.
