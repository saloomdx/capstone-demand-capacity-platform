"""
Seed script for Ajman Municipality Demand & Capacity Planning Platform.

Run with:
    cd backend
    python -m app.services.seed
"""
import sys
import os
import csv
from datetime import date

# Ensure the backend directory is in sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.core.database import SessionLocal, engine
from app.models.base import Base
import app.models.models  # noqa: F401 — registers all models
from app.models.models import User, Service, HistoricalDemand, Resource, Scenario, UserRole
from app.core.security import hash_password


DATA_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))),
    "data", "sample_data.csv"
)


SERVICES_DEF = [
    {"name": "Building Permits",    "owner": "Planning Department",        "sla_hours": 72,  "channels": ["Online", "Walk-in"],          "aht_minutes": 45.0},
    {"name": "Business License",    "owner": "Economic Development",       "sla_hours": 48,  "channels": ["Online", "Walk-in", "Mobile"], "aht_minutes": 30.0},
    {"name": "Health Certificate",  "owner": "Health Services",            "sla_hours": 24,  "channels": ["Walk-in", "Mobile"],           "aht_minutes": 20.0},
    {"name": "Vehicle Registration","owner": "Transport Department",       "sla_hours": 4,   "channels": ["Online", "Walk-in"],           "aht_minutes": 15.0},
    {"name": "Marriage Certificate","owner": "Civil Affairs",              "sla_hours": 48,  "channels": ["Walk-in"],                     "aht_minutes": 35.0},
    {"name": "Birth Certificate",   "owner": "Civil Affairs",              "sla_hours": 24,  "channels": ["Walk-in", "Online"],           "aht_minutes": 25.0},
    {"name": "Death Certificate",   "owner": "Civil Affairs",              "sla_hours": 24,  "channels": ["Walk-in"],                     "aht_minutes": 20.0},
    {"name": "Trade License",       "owner": "Economic Development",       "sla_hours": 72,  "channels": ["Online", "Walk-in"],           "aht_minutes": 40.0},
    {"name": "Environmental Permit","owner": "Environment Department",     "sla_hours": 96,  "channels": ["Online"],                      "aht_minutes": 60.0},
    {"name": "Parking Permit",      "owner": "Transport Department",       "sla_hours": 8,   "channels": ["Online", "Mobile", "Walk-in"], "aht_minutes": 10.0},
]

DEPARTMENTS = [
    {"department": "Planning Department",    "staff_count": 25, "work_minutes_per_day": 480, "utilization_pct": 0.85},
    {"department": "Economic Development",   "staff_count": 30, "work_minutes_per_day": 480, "utilization_pct": 0.82},
    {"department": "Health Services",        "staff_count": 40, "work_minutes_per_day": 480, "utilization_pct": 0.88},
    {"department": "Transport Department",   "staff_count": 35, "work_minutes_per_day": 480, "utilization_pct": 0.87},
    {"department": "Civil Affairs",          "staff_count": 20, "work_minutes_per_day": 480, "utilization_pct": 0.80},
    {"department": "Environment Department", "staff_count": 15, "work_minutes_per_day": 480, "utilization_pct": 0.75},
]

SCENARIOS_DEF = [
    {"name": "Baseline",       "multiplier": 1.00, "description": "Normal operations — baseline demand forecast"},
    {"name": "Peak Season",    "multiplier": 1.20, "description": "Peak season — 20% demand increase (e.g., Ramadan, Eid)"},
    {"name": "Annual Growth",  "multiplier": 1.15, "description": "Annual growth projection — 15% year-on-year increase"},
]


def run_seed():
    print("Creating database tables...")
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        # ── Admin user ─────────────────────────────────────────────────────
        existing_admin = db.query(User).filter(User.username == "admin").first()
        if not existing_admin:
            admin = User(
                username="admin",
                email="admin@ajman.gov.ae",
                hashed_password=hash_password("admin123"),
                role=UserRole.admin,
                is_active=True
            )
            db.add(admin)
            print("Created admin user: admin / admin123")

            planner = User(
                username="planner",
                email="planner@ajman.gov.ae",
                hashed_password=hash_password("planner123"),
                role=UserRole.planner,
                is_active=True
            )
            db.add(planner)
            print("Created planner user: planner / planner123")

            viewer = User(
                username="viewer",
                email="viewer@ajman.gov.ae",
                hashed_password=hash_password("viewer123"),
                role=UserRole.viewer,
                is_active=True
            )
            db.add(viewer)
            print("Created viewer user: viewer / viewer123")
        else:
            print("Admin user already exists, skipping.")

        db.flush()

        # ── Services ────────────────────────────────────────────────────────
        service_map = {}
        for svc_def in SERVICES_DEF:
            existing = db.query(Service).filter(
                Service.name == svc_def["name"],
                Service.is_active == True
            ).first()
            if not existing:
                svc = Service(
                    name=svc_def["name"],
                    owner=svc_def["owner"],
                    sla_hours=svc_def["sla_hours"],
                    channels=svc_def["channels"],
                    aht_minutes=svc_def["aht_minutes"],
                    effective_date=date(2023, 1, 1),
                    version=1,
                    is_active=True
                )
                db.add(svc)
                db.flush()
                service_map[svc_def["name"]] = svc.id
                print(f"  Created service: {svc_def['name']}")
            else:
                service_map[svc_def["name"]] = existing.id

        db.flush()

        # ── Historical demand from CSV ───────────────────────────────────
        if os.path.exists(DATA_FILE):
            print(f"\nLoading historical demand from {DATA_FILE}...")
            loaded = 0
            with open(DATA_FILE, newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    svc_name = row.get("service_name", "").strip()
                    period = row.get("period", "").strip()
                    try:
                        tx_count = int(row.get("transaction_count", 0))
                    except ValueError:
                        continue

                    svc_id = service_map.get(svc_name)
                    if not svc_id:
                        continue

                    existing_rec = db.query(HistoricalDemand).filter(
                        HistoricalDemand.service_id == svc_id,
                        HistoricalDemand.period == period
                    ).first()
                    if not existing_rec:
                        db.add(HistoricalDemand(
                            service_id=svc_id,
                            period=period,
                            transaction_count=tx_count
                        ))
                        loaded += 1
            print(f"  Loaded {loaded} demand records.")
        else:
            print(f"  WARNING: sample_data.csv not found at {DATA_FILE}")

        # ── Resources ───────────────────────────────────────────────────────
        print("\nSeeding department resources...")
        for dept_def in DEPARTMENTS:
            existing = db.query(Resource).filter(Resource.department == dept_def["department"]).first()
            if not existing:
                db.add(Resource(**dept_def))
                print(f"  Created resource: {dept_def['department']}")
            else:
                print(f"  Resource already exists: {dept_def['department']}")

        # ── Scenarios ───────────────────────────────────────────────────────
        print("\nSeeding scenarios...")
        for sc_def in SCENARIOS_DEF:
            existing = db.query(Scenario).filter(Scenario.name == sc_def["name"]).first()
            if not existing:
                db.add(Scenario(**sc_def))
                print(f"  Created scenario: {sc_def['name']}")
            else:
                print(f"  Scenario already exists: {sc_def['name']}")

        db.commit()
        print("\nSeed completed successfully!")

    except Exception as e:
        db.rollback()
        print(f"Seed failed: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    run_seed()
