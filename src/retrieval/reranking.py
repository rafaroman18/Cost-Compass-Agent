from sentence_transformers import CrossEncoder
from .hybrid import Hybrid_Retriever
from numpy import flip, argsort

class Reranking_Retriever:

    def __init__(self):

        # Initializing reranking model
        self.rerank_model = CrossEncoder("BAAI/bge-reranker-v2-m3")
        
        # Initializing hybrid retriever
        self.hybrid = Hybrid_Retriever()

    def retrieve(self, user_prompt: str, k=5, k_strat=30):
        """
        Retrieves the k chunks that best match the user question using the BGE-Reranker model.

        Params:

            user_prompt: The user question or petition.
            k: The number of chunks to return.
            k_strat: The number of candidate chunks retrieved by the hybrid strategy to be reranked.

        Returns:

            list[dict]: The k best-matching chunks (text, page, file, block), sorted from highest to lowest reranker score.
        """

        # Retrieving k_strat chunks with hybrid strategy
        hyb_chunks = self.hybrid.retrieve(user_prompt, k_strat)

        # Creating tuple of user prompt and chunk
        candidates_tuples = [ (user_prompt, chunk['chunk']) for chunk in hyb_chunks ]

        # Executing the cross-encoder
        scores = self.rerank_model.predict(candidates_tuples)

        # Sorting the chunks by their scores and returning them
        scores_sorter = argsort(scores)
        return [ hyb_chunks[s] for s in flip(scores_sorter) ][:k]

if __name__ == '__main__':
    print(Reranking_Retriever().retrieve('Dame los datos de paro de 2023'))