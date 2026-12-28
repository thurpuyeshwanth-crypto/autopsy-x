def average(scores):
    return sum(scores) / len(scores)


def product_page(product):
    return {"name": product["name"], "rating": average(product["scores"])}
