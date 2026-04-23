from fastapi import FastAPI

from app.routers import documents, health, index_mgmt, query, seed

app = FastAPI(
    title="TeloHive Venue Knowledge Assistant",
    version="0.1.0",
    description="RAG API over venue documents with pgvector hybrid retrieval.",
)

app.include_router(health.router)
app.include_router(documents.router)
app.include_router(index_mgmt.router)
app.include_router(query.router)
app.include_router(seed.router)


@app.get("/")
def root() -> dict:
    return {
        "service": "venue-knowledge-assistant",
        "docs": "/docs",
        "health": "/health",
    }
