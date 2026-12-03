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
            result["default_load_increment"] = float(result["default_load_increment"])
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
        


# --- INSERT QUERIES --- #


def create_work_session(conn, temp_id: int, session_date: datetime, meso_name: str, curr_bw: float) -> int:
    with conn.cursor() as curr:
        curr.execute("""INSERT INTO WORK_SESSION (temp_id,session_date,meso_name,curr_bw)
        SELECT 			wt.temp_id,v.SESSION_DATE ,m.MESO_NAME,v.curr_bw 
        FROM (VALUES 	(%s,TIMESTAMP %s,%s,%s)
        )           AS v(temp_id,session_date,meso_name,curr_bw)
        JOIN WORKOUT_TEMPLATES WT ON wt.TEMP_ID = v.TEMP_ID 
        JOIN mesocycles m ON m.meso_name = v.MESO_NAME
        WHERE v.temp_id = %s and v.meso_name = %s
        ON CONFLICT DO NOTHING
        returning session_id
        """,(temp_id,session_date,meso_name,curr_bw,temp_id,meso_name))
        conn.commit()
        
        return curr.fetchone()[0]

    
def is_psycopg2_exception(_err):
    err_type, err_obj, traceback = sys.exc_info()
    print ("\npsycopg2 ERROR:", _err, "on line number:", traceback.tb_lineno)
    print ("psycopg2 traceback:", traceback, "-- type:", err_type)
    return err_type.__name__ in dir(errors)
        

def log_session_sets(conn, session_id: int, sets: list[dict]) -> int:
    dataset = []
    for x in sets:
        dataset.append(tuple(x.values())+(session_id,))

    with conn.cursor() as curr:
            curr.executemany("""INSERT INTO LOGGED_SETS (session_id,exercise_id,set_order,set_type,weight_kg,reps,rir)
            SELECT ex.SESSION_id,ex.exercise_id,v.SET_order,v.set_type,v.weight_kg,v.reps,v.rir
            FROM (VALUES (%s,%s,set_type1 %s,%s,%s,%s)
            ) AS v(exercise_name,set_order,set_type,weight_kg,reps,rir)
            JOIN ( SELECT ws.session_id,te.EXERCISE_ID,E.EXERCISE_NAME  FROM WORK_SESSION WS 
            JOIN WORKOUT_TEMPLATES WT ON wt.TEMP_ID  = ws.SESSION_ID
            JOIN TEMPLATE_EXERCISES TE  ON te.TEMP_ID  = ws.TEMP_ID
            JOIN EXERCISES E ON te.EXERCISE_ID = e.EXERCISE_ID 
            WHERE ws.SESSION_ID  = %s) AS ex ON v.EXERCISE_NAME = ex.EXERCISE_NAME
            ON CONFLICT (session_id,exercise_id,SET_order) DO UPDATE SET session_id = excluded.SESSION_ID , exercise_id = excluded.exercise_id, set_order = excluded.set_order,weight_kg=excluded.weight_kg; 
                                """,(dataset))

            #row_count = curr.rowcount()
            
            conn.commit()
            return 1
        
        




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
        "set_order": 2,
        "set_type": "working",
        "weight_kg": 111,
        "reps": 8,
        "rir": 2,
    },
]   

    # dataset = []
    # for x in sets:
    #     dataset.append(tuple(x.values().append(1)))

    #logging.info(dataset)
    logging.info(log_session_sets(conn,1,sets))

if __name__ == '__main__':
    main()