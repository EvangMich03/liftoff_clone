import logging
from fastapi.testclient import TestClient
logging.basicConfig(level=logging.INFO)
from unittest.mock import MagicMock
from unittest.mock import patch
from api.main import app, get_db
from core import progressions
from db import repositories
import pytest
import psycopg2
from fastapi import HTTPException
mock_session = MagicMock()

def override_get_db():
    try:
        yield mock_session
    finally:
        pass


app.dependency_overrides[get_db] = override_get_db

@pytest.fixture
def mock_db_session():
    return mock_session




client = TestClient(app)



def test_health():
    response = client.get('/health')
    assert response.status_code == 200

@patch('db.repositories.get_last_normal_session_sets')
@patch('db.repositories.get_exercise_prescription')
def test_progressions_hold(mock_get_exercise_prescription,mock_get_last_normal_session):
    mock_get_exercise_prescription.return_value ={'work_sets':2,'min_reps':6,'max_reps':8,'default_load_increment':1.25}
    mock_get_last_normal_session.return_value =[('warmup',60,8),('working',100,6)]
    response = client.get('/exercises/2/progression?temp_id=1')

    assert response.status_code == 200
    assert response.json() == {'status': 'HOLD_LOAD', 'suggested_weight_kg': 100.0, 'target_reps': 8, 'deficits': [2]}


@patch('db.repositories.get_last_normal_session_sets')
@patch('db.repositories.get_exercise_prescription')
def test_progressions_increase(mock_get_exercise_prescription,mock_get_last_normal_session):
    mock_get_exercise_prescription.return_value ={'work_sets':2,'min_reps':6,'max_reps':8,'default_load_increment':1.25}
    mock_get_last_normal_session.return_value =[('working',60,8),('working',100,8)]
    response = client.get('/exercises/2/progression?temp_id=1')

    assert response.status_code == 200
    assert response.json() == {'status': 'INCREASE_LOAD', 'suggested_weight_kg': 101.25, 'target_reps': 6, 'deficits': None}

@patch('db.repositories.get_last_normal_session_sets')
@patch('db.repositories.get_exercise_prescription')
def test_progressions_initial(mock_get_exercise_prescription,mock_get_last_normal_session):
    mock_get_exercise_prescription.return_value ={'work_sets':2,'min_reps':6,'max_reps':8,'default_load_increment':1.25}
    mock_get_last_normal_session.return_value =[('warmup',60,8),('warmup',100,6)]
    response = client.get('/exercises/2/progression?temp_id=1')

    assert response.status_code == 200
    assert response.json() == {'status': 'INITIAL_CALIBRATION', 'suggested_weight_kg': None, 'target_reps': 6, 'deficits': None}

@patch('db.repositories.get_last_normal_session_sets')
@patch('db.repositories.get_exercise_prescription')
def test_progressions_faulty(mock_get_exercise_prescription,mock_get_last_normal_session):
    mock_get_exercise_prescription.return_value = None
    mock_get_last_normal_session.return_value =[('warmup',60,8),('warmup',100,6)]
    response = client.get('/exercises/2/progression?temp_id=1')

    assert response.status_code == 404

@patch('db.repositories.get_latest_bodyweight')
@patch('core.progressions.calculate_e1rm')
def test_strength_metrics(mock_calculate_e1rm,mock_get_latest_bw,):
    mock_calculate_e1rm.return_value = 126.67
    mock_get_latest_bw.return_value = 74.3

    response = client.get('/exercises/2/strength-metrics?weight_kg=100&reps=8')
    assert response.status_code == 200
    assert response.json() == {
  "e1rm": 126.67,
  "relative_strength": 1.7
}
    
    
    mock_get_latest_bw.return_value = None
    response = client.get('/exercises/2/strength-metrics?weight_kg=100&reps=8')

    assert response.status_code == 200
    assert response.json() == {
        "e1rm" : 126.67,
        "relative_strength": None
    }

def test_strength_metrics_faulty():
        response = client.get('/exercises/2/strength-metrics?weight_kg=100&reps=0')
        assert response.status_code == 422

        response = client.get('/exercises/2/strength-metrics?weight_kg=-100&reps=10')
        assert response.status_code == 422






@patch('db.repositories.create_work_session')
def test_post_sessions(mock_create_work_sessions):
    mock_create_work_sessions.return_value = 1
    response = client.post('/sessions', json={"temp_id": 1,"session_date": "2026-12-05","meso_name": "shoulder focus", "curr_bw": 70}
    )

    assert response.status_code == 201

@patch('db.repositories.create_work_session')
def test_post_sessions_invalid(mock_create_work_sessions):
    
        mock_create_work_sessions.side_effect = psycopg2.IntegrityError("fk_violation")
        response = client.post('/sessions', json={"temp_id": 1,"session_date": "2026-12-05","meso_name": "chest_focus", "curr_bw": 70}
        )
        assert response.status_code == 409
@patch('db.repositories.log_session_sets')
def test_session_sets(mock_session_sets):
    mock_session_sets.return_value = 1
    response = client.post('/sessions/2/sets', json = [
  {
    "exercise_name": "bench press",
    "set_order": 1,
    "set_type": "warmup",
    "weight_kg": 50,
    "reps": 10,
    "rir": 5
  }
])
    assert response.status_code == 201 

@patch('db.repositories.log_session_sets')
def test_session_sets_faulty(mock_session_sets):
    response = client.post('/sessions/2/sets', json = [
  {
    "exercise_name": "bench press",
    "set_order": 1,
    "set_type": "warmup",
    "weight_kg": 50,
    "reps": 0,
    "rir": 5
  }
])

    assert response.status_code == 422

    mock_session_sets.side_effect = psycopg2.IntegrityError('fk violation')
    response = client.post('/sessions/2/sets', json = [
  {
    "exercise_name": "bench press",
    "set_order": 1,
    "set_type": "warmup",
    "weight_kg": 50,
    "reps": 10,
    "rir": 5
  }
])
    assert response.status_code == 409

# def main():

#     $logging.info(client.post('https:///sessions', json={"temp_id": "1","session_date": "2026-12-05","meso_name": "shoulder focus", "curr_bw": "70"}))

# main()    