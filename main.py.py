"""DroneGuard: Smart Drone Fleet And Mission Management API
CEN 3001 - Advanced Computer Programming - Project 1
Run with:  fastapi dev main.py   (docs at /docs and /redoc)
"""
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from enum import Enum
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query
from sqlmodel import Field, Session, SQLModel, create_engine, select


# ----------------------------------------------------------------- Database
database_file = Path(__file__).with_name("droneguard.db")
engine = create_engine(f"sqlite:///{database_file}", connect_args={"check_same_thread": False})


def get_session():
    with Session(engine) as session:
        yield session


# ------------------------------------------------------------------- Enums
class DroneStatus(str, Enum):
    available = "available"
    on_mission = "on_mission"
    charging = "charging"
    maintenance = "maintenance"


class MissionStatus(str, Enum):
    planned = "planned"
    in_progress = "in_progress"
    completed = "completed"
    aborted = "aborted"


class MissionType(str, Enum):
    surveillance = "surveillance"
    delivery = "delivery"
    inspection = "inspection"
    mapping = "mapping"
    search_rescue = "search_rescue"


# ------------------------------------------------------------------ Models
class DroneBase(SQLModel):
    name: str = Field(index=True, unique=True, min_length=2, max_length=50)
    model: str
    max_flight_minutes: int = Field(gt=0)
    payload_kg: float = Field(ge=0)


class Drone(DroneBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    battery: int = Field(default=100, ge=0, le=100)
    status: DroneStatus = DroneStatus.available
    total_flight_hours: float = 0.0


class DroneCreate(DroneBase):
    pass


class DroneUpdate(SQLModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=50)
    model: Optional[str] = None
    max_flight_minutes: Optional[int] = Field(default=None, gt=0)
    payload_kg: Optional[float] = Field(default=None, ge=0)
    battery: Optional[int] = Field(default=None, ge=0, le=100)
    status: Optional[DroneStatus] = None


class PilotBase(SQLModel):
    full_name: str = Field(min_length=2)
    license_no: str = Field(index=True, unique=True)
    experience_years: int = Field(default=0, ge=0)


class Pilot(PilotBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    active: bool = True


class PilotCreate(PilotBase):
    pass


class PilotUpdate(SQLModel):
    full_name: Optional[str] = Field(default=None, min_length=2)
    experience_years: Optional[int] = Field(default=None, ge=0)
    active: Optional[bool] = None


class MissionBase(SQLModel):
    title: str = Field(min_length=3)
    mission_type: MissionType
    target_area: str
    planned_minutes: int = Field(gt=0)
    drone_id: int = Field(foreign_key="drone.id")
    pilot_id: int = Field(foreign_key="pilot.id")


class Mission(MissionBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    status: MissionStatus = MissionStatus.planned
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None


class MissionCreate(MissionBase):
    pass


class TelemetryBase(SQLModel):
    battery: int = Field(ge=0, le=100)
    altitude_m: float = Field(ge=0)
    speed_kmh: float = Field(ge=0)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class Telemetry(TelemetryBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    mission_id: int = Field(foreign_key="mission.id", index=True)
    recorded_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# --------------------------------------------------------------------- App
@asynccontextmanager
async def lifespan(app: FastAPI):
    SQLModel.metadata.create_all(engine)
    yield


app = FastAPI(
    title="DroneGuard: Smart Drone Fleet And Mission Management API",
    description="Manage drones, pilots, missions and live telemetry with safety rules.",
    version="1.1.0",
    lifespan=lifespan,
)

MIN_BATTERY_TO_START = 30   # safety rule: drone needs at least 30% battery to launch
LOW_BATTERY_ALERT = 20      # telemetry below this triggers an alert


def get_or_404(session: Session, model, item_id: int):
    item = session.get(model, item_id)
    if not item:
        raise HTTPException(404, f"{model.__name__} {item_id} not found")
    return item


@app.get("/", tags=["General"])
async def read_root():
    return {"app": "DroneGuard", "docs": "/docs", "redoc": "/redoc"}


# ------------------------------------------------------------------ Drones
@app.post("/drones", response_model=Drone, status_code=201, tags=["Drones"])
def create_drone(data: DroneCreate, session: Session = Depends(get_session)):
    if session.exec(select(Drone).where(Drone.name == data.name)).first():
        raise HTTPException(409, "A drone with this name already exists")
    drone = Drone.model_validate(data)
    session.add(drone)
    session.commit()
    session.refresh(drone)
    return drone


@app.get("/drones", response_model=list[Drone], tags=["Drones"])
def list_drones(
    status: Optional[DroneStatus] = None,
    min_battery: int = Query(0, ge=0, le=100),
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    session: Session = Depends(get_session),
):
    query = select(Drone).where(Drone.battery >= min_battery)
    if status:
        query = query.where(Drone.status == status)
    return session.exec(query.order_by(Drone.id).offset(offset).limit(limit)).all()


@app.get("/drones/{drone_id}", response_model=Drone, tags=["Drones"])
def get_drone(drone_id: int, session: Session = Depends(get_session)):
    return get_or_404(session, Drone, drone_id)


@app.patch("/drones/{drone_id}", response_model=Drone, tags=["Drones"])
def update_drone(drone_id: int, data: DroneUpdate, session: Session = Depends(get_session)):
    drone = get_or_404(session, Drone, drone_id)
    changes = data.model_dump(exclude_unset=True)
    if any(value is None for value in changes.values()):
        raise HTTPException(422, "Drone fields cannot be null")
    if "name" in changes:
        duplicate = select(Drone).where(Drone.name == changes["name"], Drone.id != drone_id)
        if session.exec(duplicate).first():
            raise HTTPException(409, "A drone with this name already exists")
    if data.status is not None and data.status != drone.status:
        if DroneStatus.on_mission in (data.status, drone.status):
            raise HTTPException(409, "Use the mission endpoints to change on-mission status")
    drone.sqlmodel_update(changes)
    session.add(drone)
    session.commit()
    session.refresh(drone)
    return drone


@app.delete("/drones/{drone_id}", status_code=204, tags=["Drones"])
def delete_drone(drone_id: int, session: Session = Depends(get_session)):
    drone = get_or_404(session, Drone, drone_id)
    if drone.status == DroneStatus.on_mission:
        raise HTTPException(409, "Cannot delete a drone that is on a mission")
    if session.exec(select(Mission).where(Mission.drone_id == drone_id)).first():
        raise HTTPException(409, "Drone is referenced by a mission")
    session.delete(drone)
    session.commit()


@app.post("/drones/{drone_id}/charge", response_model=Drone, tags=["Drones"])
def charge_drone(drone_id: int, session: Session = Depends(get_session)):
    drone = get_or_404(session, Drone, drone_id)
    if drone.status == DroneStatus.on_mission:
        raise HTTPException(409, "Drone is on a mission")
    drone.battery, drone.status = 100, DroneStatus.available
    session.add(drone)
    session.commit()
    session.refresh(drone)
    return drone


# ------------------------------------------------------------------ Pilots
@app.post("/pilots", response_model=Pilot, status_code=201, tags=["Pilots"])
def create_pilot(data: PilotCreate, session: Session = Depends(get_session)):
    if session.exec(select(Pilot).where(Pilot.license_no == data.license_no)).first():
        raise HTTPException(409, "License number already registered")
    pilot = Pilot.model_validate(data)
    session.add(pilot)
    session.commit()
    session.refresh(pilot)
    return pilot


@app.get("/pilots", response_model=list[Pilot], tags=["Pilots"])
def list_pilots(active: Optional[bool] = None, session: Session = Depends(get_session)):
    query = select(Pilot)
    if active is not None:
        query = query.where(Pilot.active == active)
    return session.exec(query).all()


@app.get("/pilots/{pilot_id}", response_model=Pilot, tags=["Pilots"])
def get_pilot(pilot_id: int, session: Session = Depends(get_session)):
    return get_or_404(session, Pilot, pilot_id)


@app.patch("/pilots/{pilot_id}", response_model=Pilot, tags=["Pilots"])
def update_pilot(pilot_id: int, data: PilotUpdate, session: Session = Depends(get_session)):
    pilot = get_or_404(session, Pilot, pilot_id)
    changes = data.model_dump(exclude_unset=True)
    if any(value is None for value in changes.values()):
        raise HTTPException(422, "Pilot fields cannot be null")
    pilot.sqlmodel_update(changes)
    session.add(pilot)
    session.commit()
    session.refresh(pilot)
    return pilot


@app.delete("/pilots/{pilot_id}", status_code=204, tags=["Pilots"])
def delete_pilot(pilot_id: int, session: Session = Depends(get_session)):
    pilot = get_or_404(session, Pilot, pilot_id)
    if session.exec(select(Mission).where(Mission.pilot_id == pilot_id)).first():
        raise HTTPException(409, "Pilot is referenced by a mission")
    session.delete(pilot)
    session.commit()


# ---------------------------------------------------------------- Missions
@app.post("/missions", response_model=Mission, status_code=201, tags=["Missions"])
def create_mission(data: MissionCreate, session: Session = Depends(get_session)):
    drone = get_or_404(session, Drone, data.drone_id)
    pilot = get_or_404(session, Pilot, data.pilot_id)
    if not pilot.active:
        raise HTTPException(400, "Pilot is not active")
    if drone.status in (DroneStatus.maintenance, DroneStatus.charging):
        raise HTTPException(400, f"Drone is {drone.status.value}")
    if data.planned_minutes > drone.max_flight_minutes:
        raise HTTPException(400, "Planned time exceeds the drone's max flight time")
    mission = Mission.model_validate(data)
    session.add(mission)
    session.commit()
    session.refresh(mission)
    return mission


@app.get("/missions", response_model=list[Mission], tags=["Missions"])
def list_missions(
    status: Optional[MissionStatus] = None,
    mission_type: Optional[MissionType] = None,
    drone_id: Optional[int] = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    session: Session = Depends(get_session),
):
    query = select(Mission)
    if status:
        query = query.where(Mission.status == status)
    if mission_type:
        query = query.where(Mission.mission_type == mission_type)
    if drone_id:
        query = query.where(Mission.drone_id == drone_id)
    return session.exec(query.order_by(Mission.id).offset(offset).limit(limit)).all()


@app.get("/missions/{mission_id}", response_model=Mission, tags=["Missions"])
def get_mission(mission_id: int, session: Session = Depends(get_session)):
    return get_or_404(session, Mission, mission_id)


@app.post("/missions/{mission_id}/start", response_model=Mission, tags=["Missions"])
def start_mission(mission_id: int, session: Session = Depends(get_session)):
    mission = get_or_404(session, Mission, mission_id)
    drone = get_or_404(session, Drone, mission.drone_id)
    if mission.status != MissionStatus.planned:
        raise HTTPException(400, f"Mission is already {mission.status.value}")
    if drone.status != DroneStatus.available:
        raise HTTPException(400, f"Drone is {drone.status.value}, not available")
    if drone.battery < MIN_BATTERY_TO_START:
        raise HTTPException(400, f"Battery too low ({drone.battery}%). Minimum is {MIN_BATTERY_TO_START}%")
    pilot = get_or_404(session, Pilot, mission.pilot_id)
    if not pilot.active:
        raise HTTPException(400, "Pilot is not active")
    if mission.planned_minutes > drone.max_flight_minutes:
        raise HTTPException(400, "Planned time exceeds the drone's max flight time")
    drone.status = DroneStatus.on_mission
    mission.status, mission.started_at = MissionStatus.in_progress, datetime.now(timezone.utc)
    session.add_all([drone, mission])
    session.commit()
    session.refresh(mission)
    return mission


def finish_mission(session: Session, mission_id: int, final: MissionStatus) -> Mission:
    mission = get_or_404(session, Mission, mission_id)
    if mission.status != MissionStatus.in_progress:
        raise HTTPException(400, "Only in-progress missions can be finished")
    drone = get_or_404(session, Drone, mission.drone_id)
    mission.status, mission.ended_at = final, datetime.now(timezone.utc)
    hours = (mission.ended_at - mission.started_at).total_seconds() / 3600
    drone.total_flight_hours = round(drone.total_flight_hours + hours, 4)
    drone.status = DroneStatus.charging if drone.battery < 50 else DroneStatus.available
    session.add_all([drone, mission])
    session.commit()
    session.refresh(mission)
    return mission


@app.post("/missions/{mission_id}/complete", response_model=Mission, tags=["Missions"])
def complete_mission(mission_id: int, session: Session = Depends(get_session)):
    return finish_mission(session, mission_id, MissionStatus.completed)


@app.post("/missions/{mission_id}/abort", response_model=Mission, tags=["Missions"])
def abort_mission(mission_id: int, session: Session = Depends(get_session)):
    return finish_mission(session, mission_id, MissionStatus.aborted)


# --------------------------------------------------------------- Telemetry
@app.post("/missions/{mission_id}/telemetry", tags=["Telemetry"], status_code=201)
def add_telemetry(mission_id: int, data: TelemetryBase, session: Session = Depends(get_session)):
    mission = get_or_404(session, Mission, mission_id)
    if mission.status != MissionStatus.in_progress:
        raise HTTPException(400, "Telemetry is only accepted for in-progress missions")
    drone = get_or_404(session, Drone, mission.drone_id)
    record = Telemetry(mission_id=mission_id, **data.model_dump())
    drone.battery = data.battery
    session.add_all([record, drone])
    session.commit()
    session.refresh(record)
    alert = None
    if data.battery < LOW_BATTERY_ALERT:
        alert = "LOW BATTERY: return to home immediately"
    return {"telemetry": record, "alert": alert}


@app.get("/missions/{mission_id}/telemetry", response_model=list[Telemetry], tags=["Telemetry"])
def get_telemetry(mission_id: int, session: Session = Depends(get_session)):
    get_or_404(session, Mission, mission_id)
    return session.exec(select(Telemetry).where(Telemetry.mission_id == mission_id)).all()


# --------------------------------------------------------------- Analytics
@app.get("/fleet/summary", tags=["Analytics"])
def fleet_summary(session: Session = Depends(get_session)):
    drones = session.exec(select(Drone)).all()
    missions = session.exec(select(Mission)).all()
    by_status = {s.value: sum(d.status == s for d in drones) for s in DroneStatus}
    mission_stats = {s.value: sum(m.status == s for m in missions) for s in MissionStatus}
    return {
        "total_drones": len(drones),
        "drones_by_status": by_status,
        "average_battery": round(sum(d.battery for d in drones) / len(drones), 1) if drones else 0,
        "total_flight_hours": round(sum(d.total_flight_hours for d in drones), 2),
        "missions_by_status": mission_stats,
        "low_battery_drones": [d.name for d in drones if d.battery < LOW_BATTERY_ALERT],
    }


@app.post("/seed", tags=["General"])
def seed_demo_data(session: Session = Depends(get_session)):
    """Add missing demo records while preserving existing records."""
    drones = [
        Drone(name="Falcon-1", model="DJI Matrice 300", max_flight_minutes=55, payload_kg=2.7),
        Drone(name="Hawk-2", model="Autel EVO II", max_flight_minutes=40, payload_kg=1.0, battery=25),
        Drone(name="Eagle-3", model="Skydio X10", max_flight_minutes=35, payload_kg=0.5),
    ]
    pilots = [
        Pilot(full_name="Ayse Yilmaz", license_no="TR-DRN-001", experience_years=5),
        Pilot(full_name="Mehmet Demir", license_no="TR-DRN-002", experience_years=2),
    ]
    added_drones = 0
    added_pilots = 0
    for drone in drones:
        if not session.exec(select(Drone).where(Drone.name == drone.name)).first():
            session.add(drone)
            added_drones += 1
    for pilot in pilots:
        if not session.exec(select(Pilot).where(Pilot.license_no == pilot.license_no)).first():
            session.add(pilot)
            added_pilots += 1
    session.commit()
    return {"drones_added": added_drones, "pilots_added": added_pilots}
