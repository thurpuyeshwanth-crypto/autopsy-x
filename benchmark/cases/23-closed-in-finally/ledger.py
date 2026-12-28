def post_entry(pool, entry):
    conn = pool.getconn()
    try:
        conn.execute("INSERT INTO ledger VALUES (%s)", (entry,))
        conn.commit()
    finally:
        conn.close()
