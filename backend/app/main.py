
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.restaurants import router as restaurants_router
from app.api.dishes import router as dishes_router
from app.api.carts import router as carts_router
from app.api.auth import router as auth_router
from app.api.evaluation import router as evaluation_router
from app.api.orders import router as orders_router
from app.api.genie import router as genie_router

from app.mcp.server import mcp
from app.mcp.auth import MCPAuthMiddleware


mcp_app = mcp.streamable_http_app()


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with mcp.session_manager.run():
        yield


app = FastAPI(
    title="Twiggy Genie API",
    description="AI-powered food ordering and MCP commerce platform",
    version="1.0.0",
    lifespan=lifespan,
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {
        "message": "Welcome to Twiggy Genie API!",
        "status": "running",
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


app.include_router(restaurants_router)
app.include_router(dishes_router)
app.include_router(carts_router)
app.include_router(auth_router)
app.include_router(evaluation_router)
app.include_router(orders_router)
app.include_router(genie_router)


app.mount(
    "/",
    MCPAuthMiddleware(mcp_app),
)
