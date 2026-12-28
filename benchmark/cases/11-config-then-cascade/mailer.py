def load_template(name):
    with open("templates/" + name) as handle:
        return handle.read()


def start_mailer():
    return load_template("receipt.html")
