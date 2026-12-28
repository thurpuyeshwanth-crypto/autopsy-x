def monthly_report(pool, month):
    conn = pool.acquire()
    try:
        return conn.execute("SELECT * FROM orders WHERE month = %s", (month,))
    finally:
        pool.release(conn)
