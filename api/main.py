import requests
import logging
import sys
import dotenv
import psycopg2
from fastapi import FastAPI,HTTPException,Depends
from db import repositories
from core import progressions

logging.basicConfig(level=logging.INFO)





dotenv.load_dotenv()
config = dotenv.dotenv_values()

conn = psycopg2.connect(
    dbname = config.get("dbname"),
    user = config.get("username"),
    password = config.get("password"),
    host = "localhost",
    port = config.get("port")
    )



app = FastAPI()

def get_db():
    db = psycopg2.connect(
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


@app.get("/health")
def get_health():
    return {"status" : "ok"}


@app.get("/exercises/{exercise_id}/progression")
def get_progression(exercise_id: int ,temp_id: int | None = None,db: requests.Session = Depends(get_db)):
    
    prescription = repositories.get_exercise_prescription(db,temp_id,exercise_id)
    if prescription is None:
        raise HTTPException(status_code=404, detail='no valid set')
    last_normal_session = repositories.get_last_normal_session_sets(db,exercise_id)

    result = progressions.evaluate_progression(prescription['work_sets'],prescription['min_reps'],prescription['max_reps'],prescription['default_load_increment'],last_normal_session)

    return result

@app.get("/mesocycles/{meso_name}/volume")
def get_meso(meso_name: str,db: requests.Session = Depends(get_db)): 
    logged_sets = repositories.get_mesocycle_sets(db, meso_name)
    result = progressions.aggregate_weekly_volume(logged_sets)
    return result

@app.get('/exercises/{exercise_id}/strength-metrics')
def get_metrics(weight_kg: float, reps:int,db: requests.Session = Depends(get_db)):
    try:
        e1rm =  progressions.calculate_e1rm(weight_kg, reps)
    except ValueError as exc:    
        raise HTTPException(status_code=422, detail= str(exc))
    latest_bw = repositories.get_latest_bodyweight(db)

    if latest_bw is None:
        return {"e1rm":e1rm, "relative_strength":None}
    else:
        return e1rm,progressions.calculate_relative_strength(e1rm,latest_bw)



