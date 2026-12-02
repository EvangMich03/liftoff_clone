from typing import Any,Annotated
import logging
import dotenv
import psycopg2
from fastapi import FastAPI,HTTPException,Depends
from db import repositories
from core import progressions
from pydantic import BaseModel,Field



logging.basicConfig(level=logging.INFO)


class ProgressionResponse(BaseModel):
    status: str
    suggested_weight_kg: float | None
    target_reps: int
    deficits:list | None


class VolumeResponse(BaseModel):
    active : dict
    deload : dict


class StrengthMetricResponse(BaseModel):
    e1rm:float
    relative_strength:float | None


dotenv.load_dotenv()
config = dotenv.dotenv_values()



app = FastAPI()

def get_db():
    db =psycopg2.connect(
        dbname = config.get("dbname"),
        user = config.get("username"),
        password = config.get("password"),
        host = "localhost",
        port = config.get("port")
        )
    try:
        yield db
    finally:
        db.close()    

Conn = Annotated[psycopg2.extensions.connection, Depends(get_db)]

@app.get("/health")
def get_health():
    return {"status" : "ok"}


@app.get("/exercises/{exercise_id}/progression")
def get_progression(exercise_id: int ,temp_id: int,db: Conn) -> ProgressionResponse:
    
    prescription = repositories.get_exercise_prescription(db,temp_id,exercise_id)
    if prescription is None:
        raise HTTPException(status_code=404, detail='no valid set')
    last_normal_session = repositories.get_last_normal_session_sets(db,exercise_id)

    tmp = progressions.evaluate_progression(prescription['work_sets'],prescription['min_reps'],prescription['max_reps'],prescription['default_load_increment'],last_normal_session)
    if tmp[0] == 'INITIAL_CALIBRATION':
        return {'status':tmp[0],'suggested_weight_kg':None,'target_reps':prescription['min_reps'],'deficits':None}
    if tmp[0] == 'HOLD_LOAD':
        return {'status':tmp[0],'suggested_weight_kg':tmp[1],'target_reps':prescription['max_reps'],'deficits':tmp[2]}
    else:
        return {'status':tmp[0],'suggested_weight_kg':tmp[1],'target_reps':prescription['min_reps'],'deficits':None}

@app.get("/mesocycles/{meso_name}/volume")
def get_meso(meso_name: str,db: Conn) -> VolumeResponse: 
    logged_sets = repositories.get_mesocycle_sets(db, meso_name)
    result = progressions.aggregate_weekly_volume(logged_sets)
    return result

@app.get('/exercises/{exercise_id}/strength-metrics')
def get_metrics(exercise_id: int, weight_kg: float, reps:int,db: Conn) -> StrengthMetricResponse:
    try:
        e1rm =  progressions.calculate_e1rm(weight_kg, reps)
    except ValueError as exc:    
        raise HTTPException(status_code=422, detail= str(exc))
    latest_bw = repositories.get_latest_bodyweight(db)

    if latest_bw is None:
        return {"e1rm":e1rm, "relative_strength":None}
    else:
        return {"e1rm":e1rm,"relative_strength":progressions.calculate_relative_strength(e1rm,latest_bw)}



