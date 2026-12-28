import os


def database_url():
    return os.environ["BILLING_DATABASE_URL"]


def boot():
    return database_url()
