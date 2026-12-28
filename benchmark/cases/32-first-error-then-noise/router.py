def route(message, tables):
    return tables[message["region"]]
