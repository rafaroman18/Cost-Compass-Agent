from pydantic import BaseModel, Field
from src.output_types.source import Source

class FinalAnswer(BaseModel):
    answer: str = Field(description="La respuesta final, breve y en español. No incluye la lista de fuentes, que va en 'sources'.")
    sources: list[Source] = Field(description="Las fuentes que se han usado de verdad para responder, copiadas tal como las devolvieron las herramientas.")
    can_answer: bool = Field(description="True solo si se ha podido responder a la pregunta completa. False si la información no aparece en los resultados.")