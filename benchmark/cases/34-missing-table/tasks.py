import sqlite3


def open_tasks():
    db = sqlite3.connect(":memory:")
    return db.execute("SELECT * FROM tasks WHERE done = 0").fetchall()
