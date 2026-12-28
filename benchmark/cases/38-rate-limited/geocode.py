def geocode(client, address):
    return client.get("/geocode", params={"q": address})
