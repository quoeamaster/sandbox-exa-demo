"""report service: turns an Exa response into a PDF. Internal only (called by search)."""

from fastapi import FastAPI

app = FastAPI(title="report")


@app.get("/health")
def health() -> dict[str, str]:
    """Report that the service is up."""
    return {"status": "ok"}
