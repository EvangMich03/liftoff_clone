from collections import defaultdict


logged_sets = [{
    "set_type": "working",
    "primary_muscle_group": "chest",
    "secondary_muscle_groups" : ["triceps","shoulders"],
    "current_status": "active"
},
{
    "set_type": "working",
    "primary_muscle_group": "shoulders",
    "secondary_muscle_groups" : None,
    "current_status": "deload"
},{
    "set_type": "working",
    "primary_muscle_group": "chest",
    "secondary_muscle_groups" : None,
    "current_status": "active"
},{
    "set_type": "working",
    "primary_muscle_group": "quadriceps",
    "secondary_muscle_groups" : ["hamstrings"],
    "current_status": "active"
},{
    "set_type": "working",
    "primary_muscle_group": "biceps",
    "secondary_muscle_groups" :None,
    "current_status": "active"
},
]






def main():
    result = {
        "active": defaultdict(float),
        "deload": defaultdict(float)
    }
    for x in logged_sets:
        if x["set_type"] == "warmup":
            continue
        else:
            if x["current_status"] == "active":
                muscle_group = x["primary_muscle_group"]
                result["active"][muscle_group] +=1.0
                if x["secondary_muscle_groups"] != None:
                    secondary = x["secondary_muscle_groups"]
                    for k in secondary:
                        result["active"][k] += 0.5
            else:
                muscle_group = x["primary_muscle_group"]
                result["deload"][muscle_group] +=1.0
                if x["secondary_muscle_groups"] != None:
                    secondary = x["secondary_muscle_groups"]
                    for k in secondary:
                        result["deload"][k] += 0.5       
    result = dict(result)                    
    print(result)

if __name__ == '__main__':
    main()