def charge(gateway, card, amount):
    response = gateway.charge(card, amount)
    return response.status
