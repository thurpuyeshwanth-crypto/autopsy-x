def theme(settings):
    try:
        return settings["theme"]
    except KeyError:
        return "light"
