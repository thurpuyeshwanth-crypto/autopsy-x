import io


def export_orders(pool):
    conn = pool.acquire()
    out = io.StringIO()
    for row in conn.execute("SELECT * FROM orders"):
        out.write(str(row))
    size = out.tell()
    out.close()
    return size
