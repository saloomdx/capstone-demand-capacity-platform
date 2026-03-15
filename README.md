# Ajman Municipality — Demand & Capacity Planning Platform

A full-stack web application for demand forecasting and workforce capacity planning across Ajman Municipality government services.

## Architecture

| Layer     | Technology                          |
|-----------|-------------------------------------|
| Backend   | FastAPI + SQLAlchemy + PostgreSQL    |
| Frontend  | React 18 + Vite + TailwindCSS       |
| ML        | statsmodels (SARIMA, Holt-Winters)  |
| Charts    | Plotly.js + react-plotly.js         |
| Auth      | JWT (python-jose) + bcrypt          |
| Container | Docker + Docker Compose             |

## Quick Start (Docker)

```bash
# Clone / enter project directory
cd Capston_Project

# Build and start all services
docker-compose up --build

# In a separate terminal, seed the database
docker-compose exec backend python -m app.services.seed
```

Access:
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- API Docs (Swagger): http://localhost:8000/docs

## Default Credentials

| Username | Password   | Role    |
|----------|------------|---------|
| admin    | admin123   | Admin   |
| planner  | planner123 | Planner |
| viewer   | viewer123  | Viewer  |

## Local Development (without Docker)

### Backend

```bash
cd backend
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

pip install -r requirements.txt

# Create .env file
cp .env.example .env
# Edit .env: set DATABASE_URL to your local PostgreSQL

# Run migrations (optional — startup auto-creates tables)
alembic upgrade head

# Start server
uvicorn app.main:app --reload --port 8000

# Seed data
python -m app.services.seed
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

## API Endpoints

### Authentication
- `POST /auth/login` — Get JWT token
- `POST /auth/register` — Register user (admin only)
- `GET /auth/me` — Current user

### Service Catalogue
- `GET /catalogue/` — List services
- `POST /catalogue/` — Create service
- `PUT /catalogue/{id}` — Update (creates new version)
- `DELETE /catalogue/{id}` — Soft delete

### Demand Data
- `POST /demand/upload` — Upload CSV
- `GET /demand/` — List all demand records
- `GET /demand/services/{id}` — Demand for one service

### Forecasting
- `POST /forecasting/run/{service_id}` — Run all models
- `GET /forecasting/results/{service_id}` — Get stored results
- `GET /forecasting/chart/{service_id}` — Plotly JSON chart
- `GET /forecasting/download/{service_id}` — CSV download

### Capacity
- `POST /capacity/resources` — Create/update department resource
- `GET /capacity/resources` — List resources
- `POST /capacity/compute/{service_id}` — Compute capacity
- `GET /capacity/results` — List results
- `GET /capacity/compute/scenario/{service_id}` — Scenario comparison

### Dashboard
- `GET /dashboard/summary` — Overview stats
- `GET /dashboard/recommendations` — Rule-based recommendations
- `GET /dashboard/heatmap` — Capacity gap heatmap (Plotly JSON)
- `GET /dashboard/scenarios` — Scenario comparison
- `GET /dashboard/charts/waterfall/{service_id}` — Waterfall chart

## Forecasting Models

1. **Moving Average** — Rolling 3-period mean
2. **Exponential Smoothing (Holt-Winters)** — Trend + seasonal components
3. **SARIMA** — Seasonal ARIMA (1,1,1)×(1,1,1,12) for 24+ months

Best model selected automatically by lowest MAPE.

## Capacity Formula

```
Available Minutes = Staff × Work Minutes/Day × Utilization %
Required Minutes  = Forecast Demand × AHT (minutes)
Gap               = Available Minutes − Required Minutes
Required FTE      = Required Minutes / (Work Minutes × Utilization)

SLA Risk:
  gap < 0                        → Overloaded
  gap < Available Minutes × 10%  → At Risk
  otherwise                      → OK
```

## Project Structure

```
Capston_Project/
├── backend/
│   ├── app/
│   │   ├── api/          # FastAPI routers
│   │   ├── core/         # Config, DB, security
│   │   ├── models/       # SQLAlchemy models
│   │   ├── schemas/      # Pydantic schemas
│   │   ├── services/     # Forecasting, capacity, seed
│   │   └── main.py
│   ├── alembic/          # Database migrations
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── api/          # Axios client
│   │   ├── components/   # Shared components
│   │   ├── pages/        # Route pages
│   │   ├── store/        # Zustand auth store
│   │   └── App.jsx
│   ├── package.json
│   └── Dockerfile
├── data/
│   └── sample_data.csv   # 10 services × 24 months
├── docker-compose.yml
└── README.md
```
