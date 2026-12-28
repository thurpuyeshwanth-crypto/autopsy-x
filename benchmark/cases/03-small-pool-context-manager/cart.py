def save_cart(pool, cart):
    with pool.acquire() as conn:
        conn.execute("INSERT INTO carts VALUES (%s)", (cart,))
        conn.commit()
