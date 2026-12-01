import requests
import logging
import sys
import dotenv
import psycopg2
dotenv.load_dotenv()
config = dotenv.dotenv_values()
conn = psycopg2.connect(
    dbname = config.get("dbname"),
    user = config.get("username"),
    password = config.get("password"),
    host = "localhost",
    port = config.get("port")
    )
sys.path.insert(1,'/home/evangelosge84puv/liftoff_clone/db')
sys.path.insert(1,'/home/evangelosge84puv/liftoff_clone/core')

from fastapi import FastAPI
import repositories
import progressions
logging.basicConfig(level=logging.INFO)

app = FastAPI()


@app.get("/health")
async def get_health():
    return {"status" : "ok"}


@app.get("/exercises/{exercise_id}/progression")
async def get_progression(exercise_id ,temp_id: int | None = None):
    logging.info(exercise_id)
    logging.info(temp_id)
    e_id = exercise_id
    t_id = temp_id
    prescription = repositories.get_exercise_prescription(conn,t_id,e_id)
    logging.info('hi')
    logging.info(prescription)
    return prescription



