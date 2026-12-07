import os
import logging
from dotenv import load_dotenv
from pydantic_ai import Agent
from src.prompts.agent_prompt import AGENT_PROMPT
from src.tools.rag_tool import rag_tool
from src.tools.api_tool import ine_unemployment_tool, ree_pvpc_tool
from src.tools.chart_tool import chart_tool
from src.tools.sql_tool import sql_tool
from src.utils.logging_config import setup_logging
from src.output_types.final_answer import FinalAnswer
from src.retrieval.bm25 import BM25_Retriever
from src.agent.dependencies import Dependencies
import sqlite3

setup_logging()
logger = logging.getLogger(__name__)

load_dotenv()

class CostCompassAgent():
    def __init__(self, model):

        # Creating dependencies
        ## Establishing the connection with the DB and creating a cursor
        con = sqlite3.connect(f'file:{os.getenv('DB_FILE_PATH')}?mode=ro', uri=True)
        self.cur = con.cursor()
        ## Initializing the retriever to avoid long times in each response
        self.deps = Dependencies(retriever=BM25_Retriever(), db_cur=self.cur)
        
        # Initializing the agent
        self.agent = Agent(model=model, 
                           deps_type=Dependencies,
                           system_prompt=AGENT_PROMPT,
                           output_type=FinalAnswer)

        # Assigning the tools
        self.agent.tool(rag_tool, retries=3)
        self.agent.tool(ine_unemployment_tool, retries=3)
        self.agent.tool(ree_pvpc_tool, retries=3)
        self.agent.tool(chart_tool, retries=3)
        self.agent.tool(sql_tool, retries=3)

    def ask(self, user_prompt: str) -> FinalAnswer:
        """
        Asks a question to the agent and waits for its final answer.

        Params:
            user_prompt: The question of the user.

        Returns:
            FinalAnswer: The answer of the agent, with its sources.
        """

        # Removing the charts of the previous question
        self.deps.charts.clear()

        result = self.agent.run_sync(user_prompt, deps=self.deps)
        logger.info('Tokens used: %s', result.usage)

        # Kept for the evaluation: the tools called and the usage of the last question
        self.last_usage = result.usage
        self.last_tools = [part.tool_name for m in result.all_messages() for part in m.parts if part.part_kind == 'tool-call' and part.tool_name != 'final_result']

        return result.output


if __name__ == "__main__":
    cost_compass_agent = CostCompassAgent(f"openai:{os.getenv('GPT_LIGHT_MODEL')}")

    answer = cost_compass_agent.ask("Quiero que me hagas un análisis del desempleo con respecto al precio de la vivienda desde 2020 hasta 2023. Utiliza todas las herramientas posibles. Incluye un gráfico de la relación que generes.")
    print(answer)