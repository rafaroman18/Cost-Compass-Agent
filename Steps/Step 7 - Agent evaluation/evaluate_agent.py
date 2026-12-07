"""
Evaluates the Cost Compass agent with the validation set (eval_set.jsonl) and saves one row per question in a CSV.

The CSV is written after each question, and the questions already in it are skipped, so a run can be resumed.
"""
import os
import re
import csv
import json
import time
import argparse
import logging
from pathlib import Path
from dotenv import load_dotenv
from pydantic import BaseModel
from pydantic_ai import Agent
from src.agent.cost_compass_agent import CostCompassAgent
from src.utils.table_sources import TABLE_SOURCES

load_dotenv()
logger = logging.getLogger(__name__)

HERE = Path(__file__).parent
EVAL_SET = HERE.parent / 'Step 2 - Validation set' / 'eval_set.jsonl'
OUTPUT_CSV = HERE / 'agent_evaluation_results.csv'

# USD per million tokens (gpt-5-nano)
PRICE_INPUT, PRICE_OUTPUT = 0.05, 0.40

COLUMNS = ['id', 'category', 'difficulty', 'question', 'expected_answer', 'agent_answer', 'can_answer',
           'numeric_ok', 'judge_correct', 'judge_reason', 'source_recall', 'tools_used', 'n_sources',
           'input_tokens', 'output_tokens', 'cost_usd', 'seconds', 'error']


class Verdict(BaseModel):
    correct: bool
    reason: str


def parse_numbers(text: str) -> list[float]:
    """
    Extracts the numbers of a text, understanding the Spanish (1.234,5) and the English (1,234.5) formats.
    An ambiguous number like '111.095' is returned both as 111.095 and as 111095.
    """
    numbers = []
    for t in re.findall(r'\d[\d.,]*\d|\d', text):
        candidates = []
        if ',' in t and '.' in t:
            candidates.append(t.replace('.', '').replace(',', '.') if t.rfind(',') > t.rfind('.') else t.replace(',', ''))
        elif ',' in t:
            candidates += [t.replace(',', '.'), t.replace(',', '')] if re.fullmatch(r'\d{1,3}(,\d{3})+', t) else [t.replace(',', '.')]
        elif t.count('.') > 1:
            candidates.append(t.replace('.', ''))
        elif re.fullmatch(r'\d{1,3}\.\d{3}', t):
            candidates += [t, t.replace('.', '')]
        else:
            candidates.append(t)
        for c in candidates:
            try:
                numbers.append(float(c))
            except ValueError:
                pass
    return numbers


def check_numeric(q: dict, answer: str):
    """True if every expected value appears in the answer within its tolerance. None if the question has no numbers."""
    if not q.get('numeric'):
        return None
    found = parse_numbers(answer)
    return all(any(abs(f - n['value']) <= n['tol'] for f in found) for n in q['numeric'])


def source_recall(q: dict, sources: list):
    """
    Fraction of the expected sources that the agent cited. Only documents ('file.pdf, p. N') and
    tables ('tabla X') are checked; None if there is nothing to check.
    """
    checked, hits = 0, 0
    for exp in q.get('sources', []):
        m = re.match(r'(.+\.pdf), p\. (\d+)', exp)
        if m:
            checked += 1
            file, page = os.path.basename(m.group(1)), m.group(2)
            hits += any(file in s.url and f'Pág. {page} ' in s.notes for s in sources)
        elif exp.startswith('tabla '):
            checked += 1
            table = TABLE_SOURCES.get(exp.split(' ', 1)[1].lower())
            hits += bool(table) and any(s.title == table.title for s in sources)
    return round(hits / checked, 2) if checked else None


def judge(judge_agent: Agent, q: dict, answer: str) -> Verdict:
    prompt = (f"Pregunta: {q['question']}\n"
              f"Respuesta de referencia: {q['answer']}\n"
              f"Respuesta del agente: {answer}\n\n"
              "¿La respuesta del agente es correcta respecto a la de referencia? Los números siguen el formato español "
              "(coma decimal, punto de miles): 111,095 es lo mismo que 111.095 y que 111,1 redondeado. Acepta otras "
              "redacciones, redondeos razonables y detalles adicionales que no contradigan la referencia. Si la referencia dice que no se puede responder, es correcta solo si el agente dice que no "
              "tiene esa información. Es incorrecta si contradice la referencia o inventa datos.")
    return judge_agent.run_sync(prompt).output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--category', choices=['sql', 'doc', 'both', 'api', 'no_answer'])
    parser.add_argument('--ids', nargs='*')
    parser.add_argument('--limit', type=int)
    args = parser.parse_args()

    questions = [json.loads(l) for l in open(EVAL_SET) if l.strip()]
    if args.category:
        questions = [q for q in questions if q['category'] == args.category]
    if args.ids:
        questions = [q for q in questions if q['id'] in args.ids]
    if args.limit:
        questions = questions[:args.limit]

    # Resume: skip the questions already evaluated
    done = set()
    if OUTPUT_CSV.exists():
        with open(OUTPUT_CSV, newline='', encoding='utf-8') as f:
            done = {r['id'] for r in csv.DictReader(f)}
    questions = [q for q in questions if q['id'] not in done]

    model = f"openai:{os.getenv('GPT_LIGHT_MODEL')}"
    agent = CostCompassAgent(model)
    judge_agent = Agent(f"openai:{os.getenv('GPT_JUDGE_MODEL') or os.getenv('GPT_LIGHT_MODEL')}", output_type=Verdict)

    new_file = not OUTPUT_CSV.exists()
    with open(OUTPUT_CSV, 'a', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        if new_file:
            writer.writeheader()

        for i, q in enumerate(questions, 1):
            print(f"[{i}/{len(questions)}] {q['id']}")
            row = {'id': q['id'], 'category': q['category'], 'difficulty': q['difficulty'],
                   'question': q['question'], 'expected_answer': q['answer']}
            start = time.time()
            try:
                out = agent.ask(q['question'])
                row['seconds'] = round(time.time() - start, 1)
                usage = agent.last_usage
                row.update(agent_answer=out.answer, can_answer=out.can_answer, n_sources=len(out.sources),
                           tools_used=' '.join(agent.last_tools),
                           input_tokens=usage.input_tokens, output_tokens=usage.output_tokens,
                           cost_usd=round(usage.input_tokens * PRICE_INPUT / 1e6 + usage.output_tokens * PRICE_OUTPUT / 1e6, 5),
                           numeric_ok=check_numeric(q, out.answer), source_recall=source_recall(q, out.sources))
                verdict = judge(judge_agent, q, out.answer)
                row.update(judge_correct=verdict.correct, judge_reason=verdict.reason)
            except Exception as e:
                row['seconds'] = round(time.time() - start, 1)
                row['error'] = f'{type(e).__name__}: {e}'[:300]
            writer.writerow(row)
            f.flush()

    summarize()


def summarize():
    """Prints the accuracy by category from the CSV."""
    import pandas as pd
    df = pd.read_csv(OUTPUT_CSV)
    df['judge_correct'] = df['judge_correct'].fillna(False).astype(bool)
    print(df.groupby('category').agg(n=('id', 'count'), correct=('judge_correct', 'mean'),
                                     source_recall=('source_recall', 'mean'), cost=('cost_usd', 'sum'),
                                     seconds=('seconds', 'mean')).round(3))
    print(f"Total: {df['judge_correct'].mean():.3f} correct, {df['cost_usd'].sum():.3f} USD, {df['error'].notna().sum()} errors")


if __name__ == '__main__':
    main()
