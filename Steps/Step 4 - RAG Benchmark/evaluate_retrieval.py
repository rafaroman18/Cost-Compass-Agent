from src.retrieval.naive import Naive_Retriever
from src.retrieval.hybrid import Hybrid_Retriever
from src.retrieval.bm25 import BM25_Retriever
from src.retrieval.reranking import Reranking_Retriever
import json
import time
import logging
import pandas as pd

logger = logging.getLogger(__name__)


class EvaluateRetrieval:

    def __init__(self):
        """
        Loads the four retrieval strategies and the 'doc' and 'both' questions of the evaluation set.
        """

        # Initializing retrievers
        logger.info('Loading the retrieval strategies (Naive, BM25, Hybrid, Reranking)...')
        self.naive = Naive_Retriever()
        self.bm25 = BM25_Retriever()
        self.hybrid = Hybrid_Retriever()
        self.reranking = Reranking_Retriever()

        logger.info('Retrieval strategies loaded.')

        # Joining them into a single list
        self.retrievers = [self.naive, self.bm25, self.hybrid, self.reranking]

        # Obtaining all the relevant evaluation questions
        self.eval_set = []
        with open('Steps/Step 2 - Validation set/eval_set.jsonl', "r", encoding="utf-8") as f:
            # Inserting the questions into a list
            for l in f.read().split('\n'):
                # Inserting only the questions in categories 'doc' and 'both'
                if (l != '') & (('"category": "doc"' in l) | ('"category": "both"' in l)):
                    self.eval_set.append(json.loads(l))

        logger.info('Evaluation questions loaded: %d (categories doc and both).', len(self.eval_set))

        # Splitting the pdf files and pages of the sources into keys
        for q in self.eval_set:
            q['file_page'] = self.__split_pdf_page(q['sources'])

        # Defining results and joining them into a single list
        self.naive_results = {'strategy': 'Naive', 'success': [], 'time': [], 'recall_n': 0, 'MRR': 0, 'failed': [],}
        self.bm25_results = {'strategy': 'BM25', 'success': [], 'time': [], 'recall_n': 0, 'MRR': 0, 'failed': []}
        self.hybrid_results = {'strategy': 'Hybrid', 'success': [], 'time': [], 'recall_n': 0, 'MRR': 0, 'failed': []}
        self.reranking_results = {'strategy': 'Reranking', 'success': [], 'time': [], 'recall_n': 0, 'MRR': 0, 'failed': []}
        self.results = [self.naive_results, self.bm25_results, self.hybrid_results, self.reranking_results]

    def __split_pdf_page(self, sources: list):
        """
        Splits the pdf sources of a question into (file name, page number) pairs.

        Params:

            sources: The sources of a question (e.g. ['Housing/Reports/file.pdf, pp. 13 y 21', 'tabla IPC']).

        Returns:

            file_page: The (file name, page number) pairs of the pdf sources.
        """

        file_page = []

        for source in sources:

            # Ignoring the sources that are not pdfs (tables)
            if '.pdf' not in source:
                continue

            # Split pdf file and page
            file = source.split(',')[0]
            page = ' '.join(source.split(',')[1:])

            # Splitting pages into list
            page = page.lstrip().rstrip().split(' ')[1:]
            if 'y' in page:
                page.remove('y')

            # Saving only the name of the file and not the path
            file_page += [(file.split('/')[-1], p) for p in page]

        return file_page

    def __check_if_correct_answer(self, q: json, chunks:list, n):
        """
        Checks if one of the first n retrieved chunks matches a pdf file and page of the question.

        Params:

            q: The question (with its 'file_page' list of (file, page) pairs).
            chunks: The retrieved chunks, sorted from most to least relevant.
            n: The number of chunks to check.
            
        Returns:

            correct: True if a relevant chunk is found.
            pos: The position (starting at 1) of the first relevant chunk, or 0 if there is none.
        """

        correct = False
        pos = 0

        # Checking all the chunks
        while((not correct) & (pos<len(chunks)) & (pos < n)):
            if ((chunks[pos]['file'], str(chunks[pos]['page'])) in q['file_page']): # Page criteria
            # if (chunks[pos]['file'] in [f for f, _ in q['file_page']]): # File criteria
                correct = True
            pos+=1

        return correct, pos if correct else 0

    def __calculate_recall_n(self, correct:bool):
        """
        Calculates the contribution of a question to the recall_n score: 1/number of questions
        if a relevant chunk was found, 0 otherwise.

        Params:

            correct: True if a relevant chunk was found.

        Returns:

            recall_n: The contribution of the question to the recall_n score.
        """

        return (1 if correct else 0) / len(self.eval_set)

    def __calculate_MRR(self, pos: int):
        """
        Calculates the contribution of a question to the MRR score: (1/position of the first relevant
        chunk) / number of questions, or 0 if there is none.

        Params:

            pos: The position (starting at 1) of the first relevant chunk, or 0 if there is none.

        Returns:

            mrr_score: The contribution of the question to the MRR score.
        """

        return (1/pos) / len(self.eval_set) if pos != 0 else 0

    def start(self, k=5, n=5):
        """
        Evaluates the Naive, BM25, Hybrid and Reranking strategies with the 'doc' and 'both' questions,
        calculating their response time, recall_n and MRR.

        Params:

            k: The number of chunks retrieved by each strategy.
            n: The number of chunks checked for recall_n and MRR.
        """

        logger.info('Starting the evaluation: %d strategies, %d questions.', len(self.retrievers), len(self.eval_set))

        # Evaluating each retriever
        for i, retriever in enumerate(self.retrievers):
            name = type(retriever).__name__
            logger.info('--- Evaluating %s ---', name)

            # First call to the strategy to avoid abnormal running times
            retriever.retrieve('Prueba', k)

            # Iterating through the questions
            for q in self.eval_set:

                # Measuring time of response
                start = time.perf_counter()
                if i == 3:
                    retr_chunks = retriever.retrieve(q['question'], k, 10)
                else:
                    retr_chunks = retriever.retrieve(q['question'], k)
                
                end = time.perf_counter()

                # Check if the chunks contains a relevant answer
                correct, pos = (self.__check_if_correct_answer(q, retr_chunks, n))

                # Measuring recall_n and MRR
                recall_n = self.__calculate_recall_n(correct)
                MRR = self.__calculate_MRR(pos)

                # Saving results
                self.results[i]['success'].append(1 if correct else 0)
                if not correct:
                    self.results[i]['failed'].append({'failed_question': q['id'], 'retrieved': [f"page: {c['page']} - file: {c['file']}" for c in retr_chunks]})
                self.results[i]['time'].append(float("{:.3f}".format(end-start)))
                self.results[i]['recall_n'] += recall_n
                self.results[i]['MRR'] += MRR


                logger.info('[%s] %s | correct=%s | position=%d | %d chunks | %.3fs',
                            name, q['id'], correct, pos, len(retr_chunks), end - start)

            # Summary of the strategy
            times = [float(t) for t in self.results[i]['time']]
            logger.info('%s finished: recall_n=%.3f | MRR=%.3f | average time=%.3fs',
                        name, self.results[i]['recall_n'], self.results[i]['MRR'], sum(times) / len(times))

        # Printing the final results
        logger.info('----------------------------------------------------------------')
        results_pd = pd.DataFrame(self.results)
        # Saving the results into csv file        
        results_pd.to_csv('Steps/Step 4 - RAG Benchmark/RAG_evaluation_results.csv', index=False)

        # Removing Success column 
        results_pd = results_pd.drop(columns=['success'])

        # Retrieval mean time
        results_pd.loc[:, 'time'] = results_pd.time.apply(lambda x: sum(x)/len(x))
        results_pd = results_pd.rename(columns={'time': 'mean_time_retrieval'})

        # Saving the summary
        results_pd.to_csv('Steps/Step 4 - RAG Benchmark/RAG_evaluation_results_summary.csv', index=False)

        print(results_pd)

        logger.info('----------------------------------------------------------------\n')
        logger.info('Evaluation finished.')

if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format='%(asctime)s | %(levelname)s | %(message)s', datefmt='%H:%M:%S')
    EvaluateRetrieval().start(10, 10)
    
