from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from mangum import Mangum

from backend.report_ingest.router import router as reports_router
from backend.discom_integration.router import router as discom_router

app = FastAPI(
    title="BijliRadar API",
    description="Hyperlocal Power Intelligence API",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://bijliradar.amplify.app",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(reports_router)
app.include_router(discom_router)


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "BijliRadar API",
    }


handler = Mangum(app)
