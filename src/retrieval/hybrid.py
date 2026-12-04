from .bm25 import BM25_Retriever
from .naive import Naive_Retriever
from .paths import CHUNKS_PATH


class Hybrid_Retriever:


    def __init__(self):

        # Initializing RAG strategies
        self.bm25 = BM25_Retriever()
        self.naive = Naive_Retriever()

    def retrieve(self, user_prompt: str, k=5, k_strat=50, c=60):
        """
        Retrieves the k chunks that best match the user question using Reciprocal Rank Fusion (RRF) 
        as similarity score in a selected pool of chunks retrieved by Naive and BM25. 

        Params:

            user_prompt: The user question or petition.
            k: The number of chunks to return.
            k_strat: The number of chunks to select by Naive and BM25 strategies.
            c: constant used in the RRF formula (by default is 60).

        Returns:

            list[dict]: The k best-scoring chunks (text, page, file, block), sorted from highest to lowest RRF score.
        """

        # Retrieve the indexes and chunks of the K most similar chunks
        naive_idxs = self.naive.retrieve_indexes(user_prompt,k_strat)
        bm25_idxs = self.bm25.retrieve_indexes(user_prompt, k_strat)

        # Calculate RRF and get the sorted chunks 
        return self.__get_chunks_by_RRF(naive_idxs, bm25_idxs, k, c)


    def __get_chunks_by_RRF(self, naive_idxs: list, bm25_idxs: list, k:int, c:int):
        """
        Calculates the RRF and return the k most similar chunks.

        Params:

            naive_idxs: the indexes of the Naive strategy.
            bm25_idxs: the indexes of the BM25 strategy.
            k: The number of chunks to return.
            c: constant used in the RRF formula (by default is 60).

        Returns:

            list[dict]: The k best-scoring chunks (text, page, file, block), sorted from highest to lowest RRF score.
        """

        # Joining lists into dictionary and computing RRF Score
        rrf_join_list = {}
        for i in range(0, len(naive_idxs)):
            # Checking the selected chunks in naive
            if naive_idxs[i] in rrf_join_list.keys():
                rrf_join_list[naive_idxs[i]] += 1 / (c + i+1)
            else:
                rrf_join_list[naive_idxs[i]] = 1 / (c + i+1)

            # Checking the selected chunks in BM25
            if bm25_idxs[i] in rrf_join_list.keys():
                rrf_join_list[bm25_idxs[i]] += 1 / (c + i+1)
            else:
                rrf_join_list[bm25_idxs[i]] = 1 / (c + i+1)

        # Getting the K indexes with the highest score
        k_idxs = [int(x[0]) for x in sorted(rrf_join_list.items(), key=lambda x: x[1], reverse=True)[:k]]

        # Retuning the selected chunks
        return [self.naive.chunks[idx] for idx in k_idxs]