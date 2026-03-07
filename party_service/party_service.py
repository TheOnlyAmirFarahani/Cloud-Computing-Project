from fastapi import FastAPI
from routes.heroes import router as heroes_router
from routes.items import router as items_router
from routes.parties import router as parties_router

app = FastAPI(title="Party Service", version="1.0.0")

app.include_router(heroes_router)
app.include_router(items_router)
app.include_router(parties_router)


@app.get("/health")
def health():
    return {"status": "ok", "service": "party"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("party_service:app", host="0.0.0.0", port=8000, reload=False)
