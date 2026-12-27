
import os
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
from app.api.profile import router as profile_router

from mcp.server.transport_security import TransportSecuritySettings

from app.mcp.server import mcp
from app.mcp.auth import MCPAuthMiddleware


# Public deployments set MCP_ALLOWED_HOSTS (comma separated) to restrict the Host header.
# Every MCP request needs a bearer token either way. Stateless mode ties each request to
# its own token, so one user's session can never be reused by another.
allowed_hosts = [h.strip() for h in os.getenv("MCP_ALLOWED_HOSTS", "").split(",") if h.strip()]
mcp_app = mcp.streamable_http_app(
    stateless_http=True,
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=bool(allowed_hosts),
        allowed_hosts=allowed_hosts,
        allowed_origins=[f"https://{h}" for h in allowed_hosts],
    ),
)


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
    allow_origins=os.getenv(
        "FRONTEND_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000",
    ).split(","),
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
app.include_router(profile_router)


app.mount(
    "/",
    MCPAuthMiddleware(mcp_app),
)
