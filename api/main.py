from typing import Any,Annotated,Literal,Optional
import logging
import dotenv
import psycopg2
from fastapi import FastAPI,HTTPException,Depends,Query,responses,status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jwt.exceptions import InvalidTokenError

from db import repositories
from core import progressions
from core import security
from pydantic import BaseModel,Field,AliasChoices

import datetime

import requests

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



class SessionsCreate(BaseModel):
    temp_id:int
    session_date:datetime.date
    meso_name:str
    curr_bw:float = Field(gt=0)

class SetLogItem(BaseModel):
    exercise_name:str
    set_order:int= Field(gt=0)
    set_type: Literal['warmup','working']
    weight_kg: float = Field(ge=0)
    reps: Optional[int] = Field(ge=1)
    rir: Optional[int] = Field(None,ge=0,le=5)
    
class registerItem(BaseModel):
    email:str
    password: str = Field(min_length=6,max_length=20)

class User(BaseModel):
    user_id:int
    email: str
    hash_pass:str
    creation:datetime.date



class UserProfile(BaseModel):
    user_id:int
    bw_kg: float
    height_cm:int
    age:int
    experience_level:Optional[int]
    training_goal:Optional[str]
    weekly_freq:Optional[int]
    injuries:Optional[list]
    gender:Optional[Literal['male','female']]
    preferred_modality:Optional[Literal['house','gym','calisthenics','mix','crossfit']]
    preferred_volume: Optional[Literal['low volume', 'high volume']]
    group_focus: Optional[Literal['chest','legs','shoulders','back','abs','arms']]

class Token(BaseModel):
    token:str
    token_type:str

dotenv.load_dotenv()
config = dotenv.dotenv_values()



app = FastAPI()

def get_db():
    logging.info("I got into here")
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


# --- POST Enpoints --- #

@app.post('/sessions',status_code=201)
def post_sessions(db:Conn, payload:SessionsCreate):
    try:
        logging.info(payload.temp_id)
        result = repositories.create_work_session(db,payload.temp_id,payload.session_date,payload.meso_name,payload.curr_bw)
        logging.info(result)
        return {'session_id' : result}
    except psycopg2.IntegrityError as exc:
         raise HTTPException(status_code=409, detail=str(exc))


@app.post('/sessions/{session_id}/sets',status_code=201)
def post_sets(db:Conn, session_id: int, sets: list[SetLogItem]):
    try:
        repositories.log_session_sets(db,session_id,[s.model_dump() for s in sets])
        return {'session_id':session_id, 'sets_logged': len(sets)}
    except psycopg2.IntegrityError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@app.post('/auth/register',status_code=201)
def register_acc(db:Conn, payload:registerItem):
    try:
        repositories.create_user(db,payload.email, security.hash_password(payload.password))
        return responses.JSONResponse(status_code=201,content="Created")
    except psycopg2.IntegrityError as exc:
        raise HTTPException(status_code=409, detail=str(exc))

@app.post('/auth/login',status_code=200, response_model=Token)
def login_acc(db:Conn, payload:registerItem):
    try:
        logged_in = security.verify_password(payload.password, repositories.get_user_by_email(db, payload.email)['pass_hash'])

        if logged_in:
            access_token = security.create_access_token(repositories.get_user_by_email(db,payload.email)['user_id'])
            return {'token': access_token, 'token_type': "bearer"}
        else:
                    raise  HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},)
    except Exception as exc:
        raise



# --- PUT Endpoints --- #
oauth2_scheme = OAuth2PasswordBearer(tokenUrl='/auth/login')


async def get_current_user(db:Conn, token: Annotated[str, Depends(oauth2_scheme)]):
        try:
            logging.info(token)
            user_id = security.decode_access_token(token)
            logging.info(user_id)
            if user_id is None:
                raise
                
        except InvalidTokenError:
            raise 
        user = repositories.get_user_by_id(db, user_id)
        if user is None:
            raise 
        return user



@app.get('/users/me/profile')
def get_user(db:Conn, user:Annotated[User, Depends(get_current_user)]): 
    logging.info("I got into the get")
    return repositories.get_user_by_id(db,user['user_id'])    

# def main():
#     logging.info(requests.post('/sessions', data={"temp_id": "1","session_date": "2026-12-05","meso_name": "shoulder focus", "curr_bw": "70"}))


# main()