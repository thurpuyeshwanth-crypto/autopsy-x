def sync(client, attempts=3):
    for _ in range(attempts):
        if client.push():
            return True
    return False
