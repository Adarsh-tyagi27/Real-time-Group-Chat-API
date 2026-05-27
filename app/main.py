from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import auth_router, groups_router, messages_router, ws_router

app = FastAPI(
    title="Real-time Group Chat API",
    description="A high-performance real-time group chat REST API featuring WebSockets, async SQLAlchemy, and PostgreSQL compatibility.",
    version="1.0.0"
)

# CORS middleware configuration (allows all origins for local development)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth_router)
app.include_router(groups_router)
app.include_router(messages_router)
app.include_router(ws_router)

@app.get("/health", tags=["health"])
async def health_check():
    """
    Health check endpoint to verify that the service is running successfully.
    """
    return {"status": "ok", "service": "chat-api"}
