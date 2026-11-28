import psycopg2
import logging
import dotenv
import psycopg2.extras

logging.basicConfig(level=logging.INFO)


dotenv.load_dotenv()
config = dotenv.dotenv_values()

conn = psycopg2.connect(
    database = config.get("dbname"),
    user = config.get("username"),
    host = "localhost",
    port = config.get("port"),
    password = config.get("password")
)




def get_last_normal_session_set(exercise_id: int) -> list[tuple[str,float,int]]:
    # conn = psycopg2.connect(
    #     database = config.get("dbname"),
    #     user = config.get("username"),
    #     host = "localhost",
    #     port = config.get("port"),
    #     password = config.get("password")
    # )
    curr = conn.cursor()
    curr.execute("""SELECT ls.set_type,ls.weight_kg,ls.reps FROM logged_sets ls
    JOIN work_session ws on ws.session_id = ls.session_id 
    JOIN mesocycles m on ws.meso_name = m.meso_name 
    WHERE m.current_status != 'deload' and ls.exercise_id = %s
    ORDER BY session_date DESC,set_order ASC
    FETCH FIRST 1 ROWS ONLY;""", exercise_id)

    result = curr.fetchall()
    conn.commit()
    conn.close()
    return result


def get_mesocyle_sets(meso_name: str) -> list[dict]:
    curr = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)

    curr.execute("""SELECT ls.set_type,e.primary_muscle_group,e.secondary_muscle_groups,m.current_status FROM logged_sets ls
                    JOIN work_session ws on ws.session_id = ls.session_id
                    JOIN exercises e on e.exercise_id = ls.exercise_id
                    JOIN mesocycles m on m.meso_name = ws.meso_name
                    WHERE m.meso_name = %s;""",meso_name)

    result = curr.fetchall()

    result1 = []
    for row in result:
        result1.append(dict(row))
    conn.commit()
    conn.close()
    return result1


def get_exercise_prescription(temp_id:int, exercise_id: int) -> dict | None:
    curr = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)

    curr.execute(""" select te.work_sets,te.min_reps,te.max_reps,e.default_load_increment from template_exercises te
    JOIN exercises e on te.exercise_id = e.exercise_id
    WHERE e.exercise_id = %s and te.temp_id = %s;
""",(exercise_id,temp_id))

    result = curr.fetchall()
    conn.commit()
    conn.close()
    return result


def get_latest_bodyweight() -> float| None:
    curr = conn.cursor()

    curr.execute("""SELECT curr_bw from work_session ws 
                   ORDER BY session_date DESC, session_id DESC LIMIT 1;""")
    result = curr.fetchall()
    conn.commit()
    conn.close()
    if len(result) != 0:
        curr_bw = float(result[0][0])
        return curr_bw
    else:
        return None
