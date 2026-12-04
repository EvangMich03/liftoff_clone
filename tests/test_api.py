import logging
from api.main import app
from fastapi.testclient import TestClient
logging.basicConfig(level=logging.info)







client = TestClient(app)



def test_health():
    response = client.get('/health')
    assert response.status_code == 200



def test_progressions():
    response_hold = client.get('/exercises/2/progression?temp_id=1')
    logging.info('got here')
    assert response_hold.status_code == 200
    assert response_hold.json() == {
        'status': 'HOLD_LOAD',
        'suggested_weight_kg':100,
        'target_reps':8,
        'deficits':[0]
    }



def main():
    test_progressions()

main()    