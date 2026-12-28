def rate_for(payload):
    try:
        return payload["currency"]["rate"]
    except KeyError as error:
        raise RuntimeError("could not convert the amount") from error
