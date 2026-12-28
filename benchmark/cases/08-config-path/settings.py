import json


def load_settings(path="config/settings.json"):
    with open(path) as handle:
        return json.load(handle)
