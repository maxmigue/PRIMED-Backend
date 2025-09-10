from pydantic import BaseModel

class PatologyRead(BaseModel):
    id: int
    nombre: str
    
class PatologyCreate(BaseModel):
    nombre: str