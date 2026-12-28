def connect(pool):
    return pool.acquire()


def count_users(pool):
    conn = connect(pool)
    try:
        return len(conn.execute("SELECT * FROM users"))
    finally:
        pool.release(conn)
