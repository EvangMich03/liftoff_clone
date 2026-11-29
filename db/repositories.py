import psycopg2
import logging
import dotenv
import psycopg2.extras

logging.basicConfig(level=logging.INFO)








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

    

    logging.info(get_mesocycle_sets(conn,"shoulder meso"))

if __name__ == '__main__':
    main()