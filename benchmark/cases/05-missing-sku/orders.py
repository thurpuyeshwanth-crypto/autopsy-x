def line_total(item, prices):
    return prices[item["sku"]] * item["qty"]


def order_total(order, prices):
    return sum(line_total(i, prices) for i in order["items"])
