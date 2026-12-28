def copy_rows(pool, table):
    source = pool.acquire()
    target = pool.acquire()
    try:
        for row in source.execute("SELECT * FROM " + table):
            target.execute("INSERT INTO archive VALUES (%s)", row)
    finally:
        pool.release(source)
