import os
import logging
from dotenv import load_dotenv
from pydantic import BaseModel
from pydantic_ai import Agent, RunContext
from pydantic_ai.tools import ToolDefinition
from pydantic_ai.usage import UsageLimits
from pydantic_ai.exceptions import UsageLimitExceeded, ModelContextWindowExceededError
from src.prompts.agent_prompt import AGENT_PROMPT
from src.tools.rag_tool import rag_tool
from src.tools.api_tool import ine_unemployment_tool, ree_pvpc_tool
from src.tools.chart_tool import chart_tool
from src.tools.sql_tool import sql_tool
from src.utils.logging_config import setup_logging
from src.output_types.final_answer import FinalAnswer
from src.retrieval.bm25 import BM25_Retriever
from src.agent.dependencies import Dependencies
from src.agent.limits import MAX_RAG_CALLS
import sqlite3
import time
from pydantic_ai import AgentRunResultEvent, FunctionToolCallEvent, FunctionToolResultEvent

setup_logging()
logger = logging.getLogger(__name__)

load_dotenv()

USAGE_LIMITS = UsageLimits(tool_calls_limit=15, request_limit=20)   # backstop for any runaway loop
LIMIT_MESSAGE = FinalAnswer(answer='No he podido completar la respuesta: he necesitado demasiadas consultas. Prueba a reformular la pregunta de forma más concreta.',
                            sources=[], can_answer=False)


async def _limit_rag_calls(ctx: RunContext[Dependencies], tool_def: ToolDefinition) -> ToolDefinition | None:
    """Hides the RAG tool once it has been used MAX_RAG_CALLS times in the current question."""
    return tool_def if ctx.deps.rag_calls < MAX_RAG_CALLS else None


async def _limit_chart_calls(ctx: RunContext[Dependencies], tool_def: ToolDefinition) -> ToolDefinition | None:
    """Hides the chart tool once a chart has been generated in the current question (only 1 chart per answer)."""
    return tool_def if not ctx.deps.charts else None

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
        self.agent.tool(rag_tool, retries=3, prepare=_limit_rag_calls)
        self.agent.tool(ine_unemployment_tool, retries=3)
        self.agent.tool(ree_pvpc_tool, retries=3)
        self.agent.tool(chart_tool, retries=3, prepare=_limit_chart_calls)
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
        self.deps.rag_calls = 0

        try:
            result = self.agent.run_sync(user_prompt, deps=self.deps, usage_limits=USAGE_LIMITS)
        except (UsageLimitExceeded, ModelContextWindowExceededError):
            self.last_usage, self.last_tools = None, []
            return LIMIT_MESSAGE
        logger.info('Tokens used: %s', result.usage)

        # Kept for the evaluation: the tools called and the usage of the last question
        self.last_usage = result.usage
        self.last_tools = [part.tool_name for m in result.all_messages() for part in m.parts if part.part_kind == 'tool-call' and part.tool_name != 'final_result']

        return result.output

    async def ask_stream(self, user_prompt: str):
        """
        Asks a question to the agent and yields events while it works: each tool call, each tool result and the final answer.

        Params:
            user_prompt: The question of the user.

        Yields:
            dict: Events with a 'type' key: 'tool_call', 'tool_result' or 'final'.
        """

        self.deps.charts.clear()
        self.deps.rag_calls = 0
        start = time.time()

        try:
            async with self.agent.run_stream_events(user_prompt, deps=self.deps, usage_limits=USAGE_LIMITS) as events:
                async for event in events:
                    if isinstance(event, FunctionToolCallEvent):
                        yield {'type': 'tool_call', 'id': event.part.tool_call_id, 'tool': event.part.tool_name, 'args': event.part.args_as_dict()}

                    elif isinstance(event, FunctionToolResultEvent):
                        yield {'type': 'tool_result', 'id': event.tool_call_id, 'tool': event.part.tool_name,
                               'ok': event.part.part_kind == 'tool-return', 'summary': self._summarize(event.part)}

                    elif isinstance(event, AgentRunResultEvent):
                        out = event.result.output
                        usage = event.result.usage
                        yield {'type': 'final', 'answer': out.answer, 'can_answer': out.can_answer,
                               'sources': [s.model_dump() for s in out.sources],
                               'charts': ['/charts/' + os.path.basename(c.file_path) for c in self.deps.charts],
                               'seconds': round(time.time() - start, 1), 'tokens': usage.input_tokens + usage.output_tokens}
        except (UsageLimitExceeded, ModelContextWindowExceededError):
            yield {'type': 'final', 'answer': LIMIT_MESSAGE.answer, 'can_answer': False, 'sources': [], 'charts': [],
                   'seconds': round(time.time() - start, 1), 'tokens': 0}

    @staticmethod
    def _summarize(result) -> str:
        """Short text that describes what a tool returned (for the interface)."""

        if result.part_kind != 'tool-return':
            return 'Reintentando con otra consulta'
        data = result.content
        if hasattr(data, 'row_count'):
            return f"{data.row_count} filas" + (' (truncado)' if data.truncated else '')
        if hasattr(data, 'chunks'):
            if not data.chunks:
                return 'Límite de búsquedas alcanzado'
            return f"{len(data.chunks)} fragmentos"
        if hasattr(data, 'rows'):
            return f"{len(data.rows)} datos"
        if hasattr(data, 'series'):
            return data.title
        return 'Hecho'


if __name__ == "__main__":
    cost_compass_agent = CostCompassAgent(f"openai:{os.getenv('GPT_LIGHT_MODEL')}")

    answer = cost_compass_agent.ask("Dime la evolución del desempleo por sexos desde 2020 hasta el día de hoy 2026. Haz una gráfica que lo ejemplifique.")
    print(answer)