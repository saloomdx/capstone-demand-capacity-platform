# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Running the Project

### Docker (recommended)
```bash
docker-compose up --build
docker-compose exec backend python -m app.services.seed   # first-time DB seeding
```

### Local development

**Backend:**
```bash
cd backend
python -m venv venv && venv/Scripts/activate   # Windows
pip install -r requirements.txt
cp .env.example .env                            # set DATABASE_URL to local Postgres
uvicorn app.main:app --reload --port 8000
python -m app.services.seed                    # seed data
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev        # http://localhost:3000
npm run build      # production build
```

### Database migrations
```bash
cd backend
alembic revision --autogenerate -m "description"
alembic upgrade head
```

Tables are also auto-created on startup via `Base.metadata.create_all(bind=engine)` in `app/main.py` — migrations are for schema changes only.

## Architecture

### Backend (`backend/app/`)

The backend is a **FastAPI** app with a layered structure:

- **`api/`** — Route handlers only. Each router is thin: validates input, calls service/ORM, returns response. Routers: `auth`, `catalogue`, `demand`, `forecasting`, `capacity`, `dashboard`.
- **`services/`** — Business logic decoupled from HTTP:
  - `forecasting.py` — `ForecastingEngine` class. Instantiate with a DataFrame (`period`, `transaction_count`), call `.run_all()` to get Moving Average + Holt-Winters + SARIMA results with MAE/RMSE/MAPE and auto-best selection.
  - `capacity.py` — `CapacityEngine.compute()` applies the four capacity formulas and returns `gap`, `required_fte`, `sla_risk`.
  - `seed.py` — Seeds all reference data; run once after DB creation.
- **`models/models.py`** — All 7 SQLAlchemy models in one file. `Service` versioning works by setting `is_active=False` on the old record and inserting a new one with `version+1`.
- **`schemas/`** — Pydantic v2 schemas (separate from models).
- **`core/`** — `config.py` (pydantic-settings), `database.py` (engine + `get_db` dependency), `security.py` (JWT + bcrypt).

**Auth pattern:** All protected routes use `Depends(get_current_user)` from `api/auth.py`. Role-gating uses `Depends(require_role([UserRole.admin, UserRole.planner]))`.

### Frontend (`frontend/src/`)

- **`api/client.js`** — Axios instance with base URL `/api`, auto-attaches `Authorization: Bearer` from localStorage, redirects to `/login` on 401.
- **`store/authStore.js`** — Zustand store; persists `token` and `user` to localStorage.
- **`pages/`** — One file per route. Pages use `@tanstack/react-query` for data fetching and `react-hook-form` for forms.
- **`components/PlotlyChart.jsx`** — Thin wrapper around `react-plotly.js`. Accepts `{ data, layout }` objects returned directly from backend chart endpoints.
- Vite proxy rewrites `/api/*` → `http://localhost:8000/*` so frontend calls go to `/api/catalogue/`, etc.

### Capacity Formulas (exact, do not change)
```
Available Minutes = Staff × WorkMinutes × Utilization
Required Minutes  = ForecastDemand × AHT
Gap               = Available − Required
Required FTE      = RequiredMinutes / (WorkMinutes × Utilization)

SLA Risk:  gap < 0              → "Overloaded"
           gap < Available×0.10 → "At Risk"
           otherwise            → "OK"
```

### Service Catalogue Versioning
`PUT /catalogue/{id}` does **not** update in place. It sets the existing record's `is_active=False` and inserts a new row with `version = old_version + 1`. `GET /catalogue/` returns only `is_active=True` records. `GET /catalogue/{id}/history` returns all versions by name.

### Forecasting Flow
1. Upload CSV via `POST /demand/upload` (columns: `service_name`, `period` YYYY-MM, `transaction_count`)
2. `POST /forecasting/run/{service_id}` → `ForecastingEngine.run_all()` → stores results in `forecasts` table
3. `GET /forecasting/chart/{service_id}` → returns Plotly `{ data, layout }` JSON used directly in `PlotlyChart`

### Default Credentials (seeded)
| Username | Password    | Role    |
|----------|-------------|---------|
| admin    | admin123    | admin   |
| planner  | planner123  | planner |
| viewer   | viewer123   | viewer  |

API docs (Swagger UI): http://localhost:8000/docs
