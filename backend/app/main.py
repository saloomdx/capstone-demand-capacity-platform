from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api import auth, catalogue, demand, forecasting, capacity, dashboard
from app.core.database import engine
from app.models.base import Base

# Import all models so they are registered before create_all
import app.models.models  # noqa: F401

app = FastAPI(
    title="Demand & Capacity Planning Platform",
    description="Ajman Municipality — Demand & Capacity Planning Platform",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth.router, prefix="/auth", tags=["Authentication"])
app.include_router(catalogue.router, prefix="/catalogue", tags=["Service Catalogue"])
app.include_router(demand.router, prefix="/demand", tags=["Demand Data"])
app.include_router(forecasting.router, prefix="/forecasting", tags=["Forecasting"])
app.include_router(capacity.router, prefix="/capacity", tags=["Capacity Planning"])
app.include_router(dashboard.router, prefix="/dashboard", tags=["Dashboard"])


@app.on_event("startup")
async def startup():
    Base.metadata.create_all(bind=engine)


@app.get("/health", tags=["Health"])
def health():
    return {"status": "healthy", "service": "Demand & Capacity Planning Platform"}
