import json


def read_forecast(body):
    return json.loads(body)["days"]
