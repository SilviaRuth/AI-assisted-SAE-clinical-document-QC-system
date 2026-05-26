from fastapi import FastAPI

from app.api.routes import router


app = FastAPI(
    title="AI-assisted SAE Clinical Document QC",
    version="0.1.0",
    description="MVP API for evidence-grounded SAE document extraction and comparison.",
)

app.include_router(router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
