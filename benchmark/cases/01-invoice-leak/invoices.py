def load_invoice(pool, invoice_id):
    conn = pool.getconn()
    rows = conn.execute("SELECT * FROM invoices WHERE id = %s", (invoice_id,))
    return rows[0]


def handle_request(pool, invoice_id):
    return load_invoice(pool, invoice_id)
