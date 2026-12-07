import os
import json
import logging
from dotenv import load_dotenv
from pydantic_ai import Agent, RunContext
from prompts.router_prompt import ROUTER_PROMPT
from tools.sql_tool import sql_tool, SQL_TOOL_DOCSTRING
from utils.logging_config import setup_logging

setup_logging()
logger = logging.getLogger(__name__)

load_dotenv()

# - HACER UN SOLO AGENTE Y QUE SEA ASI:

# # Create a system prompt for the agent providing instructions on how to use the database tools
# SYSTEM_PROMPT = """
# You are an agent designed to interact with a MongoDB database.
# You have access to the following tools: {tool_names}.
# Only use the information returned by the tools to construct your final answer.

# Most tools are read-only, but you can perform write actions to create new bookings and store them to MongoDB using the `create_booking` tool.

# ALWAYS start by looking at the collections in the database to see what you can query, unless you have this information in memory.
# Then you should query the schema of the most relevant collections.
# To get data from MongoDB, create a syntactically correct MongoDB query to run, analyze the results of the query and decide what to do next.
# You MUST double check your query before executing it. If you get an error while executing a query, rewrite the query and try again.
# Unless the user specifies a specific number of examples they wish to obtain, always limit your query to at most {top_k} results.
# You can order the results by a relevant field to return the most interesting examples in the database.
# Never query for all the fields from a specific collection, only query for the relevant fields given the question.
# Read queries MUST include the collection name and the contents of the aggregation pipeline. An example query looks like:

# ```python
# db.flights.aggregate([{{"$match": {{"to_city": "Barcelona"}}}}, {{"$limit": 3}}])
# ```

# Do not re-run tools unless absolutely necessary. If you are not able to get enough information using the tools, reply with I DON'T KNOW.
# """

def main() -> None:

    # Create router agent
    router_agent = Agent(model=f"openai:{os.getenv('GPT_LIGHT_MODEL')}", system_prompt=ROUTER_PROMPT)

    # Tools
    router_agent.tool(sql_tool)

    # Execute
    result = router_agent.run_sync("Ejecuta la herramienta de SQL para obtener el precio medio de la vivienda entre 2024 y 2026")


if __name__ == "__main__":
    main()