from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.database.mongodb import connect_db, close_db

from app.routes.auth import router as auth_router
from app.routes.documents import router as document_router
from app.routes.chat import router as chat_router
from app.routes.research import router as research_router

app = FastAPI(title="AI Research & Document Agent")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def startup_db_client():
    await connect_db()

@app.on_event("shutdown")
async def shutdown_db_client():
    await close_db()

app.include_router(auth_router)
app.include_router(document_router)
app.include_router(chat_router)
app.include_router(research_router)

@app.get("/health")
async def health_check():
    return {"status": "healthy"}
