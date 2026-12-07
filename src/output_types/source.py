from pydantic import BaseModel, Field

class Source(BaseModel):
    title: str = Field(description="Título de la fuente o cita.")
    publisher: str = Field(description="El organismo o persona que publicó la información.") 
    url: str = Field(description="Dirección url de la fuente.")
    notes: str = Field(description="Información adicional sobre la cita.")