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
    bw_kg: float = Field(gt=0)
    height_cm:int = Field(gt=0)
    age:int = Field(gt=0)
    gender:Literal['male','female']
    experience_level: int | None = None
    training_goal: str | None = None
    weekly_freq: int | None = None
    injuries: list | None = None
    preferred_modality: Literal['house','gym','calisthenics','mix','crossfit'] | None = None
    preferred_volume: Literal['low volume', 'high volume'] | None = None
    group_focus: list[Literal['chest','legs','shoulders','back','abs','arms']] | None = None 

class Token(BaseModel):
    access_token:str
    token_type:str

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
def login_acc(db:Conn, form_data: Annotated[OAuth2PasswordRequestForm, Depends()]):
    try:
        user = repositories.get_user_by_email(db, form_data.username)
        if user is None:
            raise HTTPException(status_code= status.HTTP_401_UNAUTHORIZED,headers={"WWW-Authenticate": "Bearer"})
        else:
            logged_in = security.verify_password(form_data.password, user['pass_hash'])
        if logged_in:
            access_token = security.create_access_token(user['user_id'])
            return {'access_token': access_token, 'token_type': "bearer"}
        else:
            raise  HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},)
    except Exception as exc:
        raise



# --- PUT Endpoints --- #
oauth2_scheme = OAuth2PasswordBearer(tokenUrl='/auth/login')


async def get_current_user(db:Conn,token: Annotated[str, Depends(oauth2_scheme)]):
        
        try:
            user_id = security.decode_access_token(token)
            user = repositories.get_user_by_id(db, user_id)
            if user is not None:

                return user_id
            else:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,detail='user was not authenticated')
            
                
        except InvalidTokenError:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Could not validate Credentials'
                                ,headers={"WWW-Authenticate": "Bearer"})


user_dependency = Annotated[int, Depends(get_current_user)]

@app.put('/users/me/profile')
def upsert_users(db: Conn, user: user_dependency, profile: UserProfile):
    try:
        upserted_profile = repositories.upsert_user_profile(db, user, profile.model_dump())
        return upserted_profile
    except psycopg2.IntegrityError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    
   

@app.get('/users/me/profile')
def get_user(db:Conn, user:user_dependency): 
    
        user_profile = repositories.get_user_profile(db, user)
        if user_profile is not None:
            return user_profile
        else:
            raise HTTPException(status_code=404, detail= 'User was not found')
# def main():
#     logging.info(requests.post('/sessions', data={"temp_id": "1","session_date": "2026-12-05","meso_name": "shoulder focus", "curr_bw": "70"}))


# main()