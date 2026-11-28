from fastapi import FastAPI
from uvicorn import run

app = FastAPI()

@app.get("/api/v1/health")
def health_check():
    return {"status": "ok"}

if __name__ == "__main__":
    run("main:app", reload=True)
