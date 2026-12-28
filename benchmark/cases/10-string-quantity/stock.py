def reserve(stock, quantity):
    return stock - quantity


def handle_form(form, stock):
    return reserve(stock, form["quantity"])
