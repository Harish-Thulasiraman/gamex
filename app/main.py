from fastapi import FastAPI

app = FastAPI(title="GAMEX")


@app.get("/health")
def health():
    return {"status": "ok"}