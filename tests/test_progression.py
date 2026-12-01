import pytest
from collections import defaultdict

from core import progressions




WEIGHT = 100
INVALID_WEIGHT = -10
def test_1rm():
    assert(progressions.calculate_e1rm(WEIGHT,1)) == WEIGHT
    

def test_epley():
    assert(progressions.calculate_e1rm(WEIGHT,8)) == round(126.67,2)  


def test_1rm_invalid_reps():
    with pytest.raises(ValueError):
        progressions.calculate_e1rm(WEIGHT,0)
    with pytest.raises(ValueError):
            progressions.calculate_e1rm(WEIGHT,-3)    


def test_1rm_invalid_weight():
    with pytest.raises(ValueError):
        progressions.calculate_e1rm(INVALID_WEIGHT,10)

def test_relative_strength():
    with pytest.raises(ValueError):
        progressions.calculate_relative_strength(WEIGHT,0)
    with pytest.raises(ValueError):
        progressions.calculate_relative_strength(WEIGHT,-1.0)
    assert progressions.calculate_relative_strength(120.0, 80.0) == 1.5

def test_initial_calibration():
    assert(progressions.evaluate_progression(2,10,12,2.5,[])) == ("INITIAL_CALIBRATION",None, 10)


def test_increase_calibration():
    assert(progressions.evaluate_progression(2,10,12,2.5,[('working',80,12),('working',80,12)])) == ("INCREASE_LOAD",80+2.5, 10)
    assert(progressions.evaluate_progression(2,10,12,2.5,[('warmup',80,12),('working',80,12),('working',85,12)])) == ("INCREASE_LOAD",87.5,10)

def test_hold_calibration():
    assert(progressions.evaluate_progression(2,10,12,2.5,[('working',80,12),('working',80,11)])) == ("HOLD_LOAD",80, [0,1])
    assert(progressions.evaluate_progression(2,10,12,2.5,[('working',80,13),('working',80,11)])) == ("HOLD_LOAD",80, [0,1])
    assert(progressions.evaluate_progression(2,10,12,2.5,[('warmup',80,12),('working',80,12)])) == ("HOLD_LOAD",80, [0])

def test_weekly_volume():
    assert(progressions.aggregate_weekly_volume([{
    "set_type": "working",
    "primary_muscle_group": "chest",
    "secondary_muscle_groups" : ["triceps","shoulders"],
    "current_status": "active"
},
{
    "set_type": "working",
    "primary_muscle_group": "shoulders",
    "secondary_muscle_groups" : None,
    "current_status": "active"
},
{
    "set_type": "working",
    "primary_muscle_group": "chest",
    "secondary_muscle_groups" : None,
    "current_status": "active"
},
{
    "set_type": "working",
    "primary_muscle_group": "quadriceps",
    "secondary_muscle_groups" : ["hamstrings"],
    "current_status": "active"
},
{
    "set_type": "working",
    "primary_muscle_group": "biceps",
    "secondary_muscle_groups" :None,
    "current_status": "active"
},
{
    "set_type": "working",
    "primary_muscle_group": "triceps",
    "secondary_muscle_groups" :None,
    "current_status": "deload"
},
{
    "set_type": "working",
    "primary_muscle_group": "biceps",
    "secondary_muscle_groups" :['triceps','back'],
    "current_status": "deload"
},{
    "set_type": "warmup",
    "primary_muscle_group": "biceps",
    "secondary_muscle_groups" :None,
    "current_status": "deload"
}
])) == {'active': {"chest":2.0,"shoulders":1.5,"triceps":0.5,"quadriceps":1.0,"hamstrings":0.5,"biceps":1.0},'deload':{'triceps':1.5,'biceps':1.0,'back':0.5}}


        
