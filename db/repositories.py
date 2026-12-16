import psycopg2
import logging
import dotenv
import psycopg2.extras
import datetime
logging.basicConfig(level=logging.INFO)

from psycopg2 import errors






def get_last_normal_session_sets(conn,exercise_id: int) -> list[tuple[str,float,int]]:

    with conn.cursor() as curr:
        curr.execute("""SELECT ls.set_type, ls.weight_kg,ls.reps FROM LOGGED_SETS LS 
JOIN (
SELECT ws.session_id,ws.session_date,m.meso_name,ls.exercise_id FROM WORK_SESSION WS 
JOIN MESOCYCLES M ON m.MESO_NAME  = ws.MESO_NAME 
JOIN LOGGED_SETS LS ON ls.SESSION_ID = ws.SESSION_ID 
WHERE m.CURRENT_STATUS != 'deload' AND ls.EXERCISE_ID = %s
ORDER BY ws.SESSION_DATE DESC
LIMIT 1) w1 ON ls.SESSION_ID  = w1.SESSION_ID
WHERE ls.EXERCISE_ID = %s ORDER BY ls.SET_ORDER ASC
;  """, (exercise_id,exercise_id))

        result = curr.fetchall()
        result = [(set_type,float(weight_kg),reps) for (set_type,weight_kg,reps) in result ]
        
        return result


def get_mesocycle_sets(conn, meso_name: str) -> list[dict]:
    
    with conn.cursor(cursor_factory=psycopg2.extras.DictCursor) as curr:

        curr.execute("""SELECT ls.set_type,e.primary_muscle_group,e.secondary_muscle_groups,m.current_status FROM logged_sets ls
                        JOIN work_session ws on ws.session_id = ls.session_id
                        JOIN exercises e on e.exercise_id = ls.exercise_id
                        JOIN mesocycles m on m.meso_name = ws.meso_name
                        WHERE m.meso_name = %s;""",(meso_name,))

        result = curr.fetchall()

        result1 = []
        for row in result:
            result1.append(dict(row))
        
        return result1


def get_exercise_prescription(conn,temp_id:int, exercise_id: int) -> dict | None:
    with conn.cursor(cursor_factory=psycopg2.extras.DictCursor) as curr:

        curr.execute(""" select te.work_sets,te.min_reps,te.max_reps,e.default_load_increment from template_exercises te
        JOIN exercises e on te.exercise_id = e.exercise_id
        WHERE e.exercise_id = %s and te.temp_id = %s;
        """,(exercise_id,temp_id))

        result = curr.fetchone()
        if result is None:
            return None
        else: 
            result = dict(result)
            #result["default_load_increment"] = float(result["default_load_increment"])
            return result


def get_latest_bodyweight(conn) -> float| None:
    
    with conn.cursor() as curr:
        curr.execute("""SELECT curr_bw from work_session ws 
                    ORDER BY session_date DESC, session_id DESC LIMIT 1;""")
        result = curr.fetchall()
        
        if len(result) != 0:
            curr_bw = float(result[0][0])
            return curr_bw
        else:
            return None
        

def get_user_by_email(conn, email:str) -> dict | None:
    with conn.cursor(cursor_factory=psycopg2.extras.DictCursor) as curr:
        curr.execute("""SELECT * FROM USERS WHERE email = %s""", (email,))
        result = curr.fetchone()

        if result is not None:
            return dict(result)
        else:
            return None

        
def get_user_by_id(conn, user_id:int) -> dict | None:
    with conn.cursor(cursor_factory=psycopg2.extras.DictCursor) as curr:
        curr.execute("""SELECT * FROM USERS WHERE user_id = %s""", (user_id,))
        result = curr.fetchone()
        if result is not None:
            
            return dict(result)   
        else:
            return None


def get_user_profile(conn, user_id:int)->dict | None:
    with conn.cursor(cursor_factory = psycopg2.extras.DictCursor) as curr:
        curr.execute("""SELECT user_id,bw_kg::float,height_cm,gender,age,experience_level,
                training_goal,weekly_freq,preferred_modality,preferred_volume,group_focus::text[],injuries FROM user_profiles where user_id = %s""", (user_id,))
        result = curr.fetchone()
        if result is not None:
            return dict(result)
        else:
            return None

def get_active_mesocycle(conn, user_id:int) -> dict | None:
    with conn.cursor(cursor_factory = psycopg2.extras.DictCursor) as curr:
        try:
            curr.execute("""SELECT meso_id,meso_name,starting_date,current_status from mesocycles 
            where user_id = %s and current_status = 'active' """, (user_id,))
            conn.commit()
            return curr.fetchall()
        except Exception:
            raise    


# --- INSERT QUERIES --- #


def create_work_session(conn, temp_id: int, session_date: datetime, meso_name: str, curr_bw: float) -> int:
    with conn.cursor() as curr:
        try:
            curr.execute("""INSERT INTO WORK_SESSION (temp_id,session_date,meso_name,curr_bw)
            values(%s,%s,%s,%s) returning session_id;
            """,(temp_id,session_date,meso_name,curr_bw))
            conn.commit()
            
            return curr.fetchone()[0]
        except Exception:
            conn.rollback()
            raise

def create_user(conn, email: str, pass_hash: str)-> int:
    with conn.cursor() as curr:
        try:
            curr.execute("""INSERT INTO users (email,pass_hash,creation) VALUES (%s,%s, NOW()) returning user_id""",(email,pass_hash))
            conn.commit()
            return curr.fetchone()[0]
        
        except Exception:
            conn.rollback()
            raise 


def create_mesocyle(conn, user_id: int, meso_name: str, 
                    starting_date: datetime.datetime, current_status: str = 'active') -> int:
    with conn.cursor() as curr:
        try:
            curr.execute("""INSERT INTO mesocycles (meso_name,user_id,starting_date,current_status)
            VALUES (%s,%s,TIMESTAMP %s,%s) RETURNING meso_id;""",(meso_name,user_id,starting_date,current_status))

            conn.commit()
            return curr.fetchone()[0]
        except psycopg2.IntegrityError as exc:
            conn.rollback()
            raise

def update_mesocycle_status(conn, user_id: int, meso_id: int, new_status: str) -> bool:        
        with conn.cursor() as curr:
            try:
                curr.execute("""UPDATE mesocycles SET CURRENT_STATUS = %s where user_id = %s and meso_id = %s;""",(new_status,user_id,meso_id))
                conn.commit()
                row_count1 = curr.rowcount
                curr.execute("""UPDATE mesocycles SET ending_date = NOW() where user_id = %s and meso_id = %s and current_status = 'completed'""",(user_id,meso_id))
                conn.commit()
                row_count2 = curr.rowcount

                if row_count1 is not None or row_count2 is not None:
                    return True
                else:
                    return False 
            except Exception:
                raise    
def log_session_sets(conn, session_id: int, sets: list[dict]) -> int:
    dataset = []
    for x in sets:
        dataset.append((x['exercise_name'],x['set_order'],x['set_type'],x['weight_kg'],x['reps'],x.get('rir'),session_id))
    with conn.cursor() as curr:
            try:
                curr.executemany("""INSERT INTO LOGGED_SETS (session_id,exercise_id,set_order,set_type,weight_kg,reps,rir)
                SELECT v.session_id,v.exercise_id,v.SET_order,v.set_type,v.weight_kg,v.reps,v.rir
                FROM (VALUES ((SELECT exercise_id FROM exercises WHERE exercise_name = %s),%s,set_type1 %s,%s,%s,%s::integer,%s)
                ) AS v(exercise_id,set_order,set_type,weight_kg,reps,rir,session_id)
                ON CONFLICT (session_id,exercise_id,SET_order) DO UPDATE SET session_id = excluded.SESSION_ID , exercise_id = excluded.exercise_id, 
                set_order = excluded.set_order,weight_kg=excluded.weight_kg, reps= excluded.reps, set_type = excluded.set_type,rir=excluded.rir; 
                                    """,(dataset))

                row_count = curr.rowcount
                
                conn.commit()
                return row_count
            except Exception:
                conn.rollback();
                raise 


def upsert_user_profile(conn, user_id:int, profile:dict) -> dict:
    with conn.cursor() as curr:
        try:
            curr.execute("""
                INSERT INTO user_profiles (user_id,bw_kg,height_cm,gender,age,experience_level,
                training_goal,weekly_freq,preferred_modality,preferred_volume,group_focus,injuries)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::muscle_group[],%s)
                ON CONFLICT (user_id) DO UPDATE SET
                    bw_kg = EXCLUDED.bw_kg,
                    height_cm = EXCLUDED.height_cm,
                    gender = EXCLUDED.gender,
                    age = EXCLUDED.age,
                    experience_level = EXCLUDED.experience_level,
                    training_goal = EXCLUDED.training_goal,
                    weekly_freq = EXCLUDED.weekly_freq,
                    preferred_modality = EXCLUDED.preferred_modality,
                    preferred_volume = EXCLUDED.preferred_volume,
                    group_focus = EXCLUDED.group_focus,
                    injuries = EXCLUDED.injuries;""",
                                        (user_id,profile['bw_kg'], profile['height_cm'], profile['gender'], 
                                        profile['age'], profile.get('experience_level'), profile.get('training_goal'),
                                        profile.get('weekly_freq'), profile.get('preferred_modality'), profile.get('preferred_volume'), 
                                        profile.get('group_focus'), profile.get('injuries')))
            conn.commit()
            return profile
        except Exception:
            conn.rollback()
            raise
def main():
    dotenv.load_dotenv()
    config = dotenv.dotenv_values()
    conn = psycopg2.connect(
        dbname = config.get("dbname"),
        user = config.get("username"),
        password = config.get("password"),
        host = "localhost",
        port = config.get("port")
        )



    sets = [
    {
        "exercise_name": "barbell bench",
        "set_order": 1,
        "set_type": "working",
        "weight_kg": 100,
        "reps": 8,
        "rir": 2,
    },
    {
        "exercise_name": "barbell bench",
        "set_order": 2,
        "set_type": "working",
        "weight_kg": 110,
        "reps": 8,
        "rir": 2,
    },
    {
        "exercise_name": "bicep curl",
        "set_order": 3,
        "set_type": "working",
        "weight_kg": 111,
        "reps": 8,
        "rir": 2,
    },
        {
        "exercise_name": "bicep curl",
        "set_order": 4,
        "set_type": "working",
        "weight_kg": 30,
        "reps": 10,
        "rir": 2,
    }
]   
    profile = {
        'bw_kg': 75,
        'height_cm': 180,
        'gender': 'male',
        'age': 18,
        'experience_level': None,
        'training_goal': None,
        'weekly_freq': None,
        'preferred_modality': None,
        'preferred_volume': 'low volume',
        'group_focus': ['chest','arms'],
        'injuries': None,
    }
    #logging.info(tuple(profile['group_focus']))
    #logging.info(get_user_by_id(conn,3))
    #logging.info(upsert_user_profile(conn,3, profile))
    logging.info(update_mesocycle_status(conn,3,3,'completed'))

if __name__ == '__main__':
    main()