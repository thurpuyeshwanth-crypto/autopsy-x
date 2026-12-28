def checkout(pool, order):
    return save_order(pool, order)


def save_order(pool, order):
    conn = pool.acquire()
    try:
        return conn.write(order)
    finally:
        pool.release(conn)
