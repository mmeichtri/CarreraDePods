from fastapi import FastAPI
from mangum import Mangum

from app.api.routes import router

app = FastAPI(title="Carrera de Pods")

app.include_router(router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


handler = Mangum(app, lifespan="off")
