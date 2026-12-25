from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import ORIGINS
from app.database import Base, engine
from app.routers import (
    admin_analytics,
    auth,
    cart,
    dynamic_pricing,
    hybrid_search,
    orders,
    products,
    reviews,
    semantic_search,
    wishlist,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield
    engine.dispose()


app = FastAPI(
    lifespan=lifespan,
    title="Cake House API",
    description="AI-Powered E-Commerce Platform",
    version="1.0.0",
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


for module in (
    auth,
    products,
    reviews,
    wishlist,
    cart,
    orders,
    semantic_search,
    hybrid_search,
    dynamic_pricing,
    admin_analytics,
):
    app.include_router(module.router)


@app.get("/")
def home():
    return {
        "message": "Cake House API is working",
        "status": "success",
    }
