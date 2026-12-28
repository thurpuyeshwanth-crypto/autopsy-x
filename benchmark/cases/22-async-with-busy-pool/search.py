import asyncio


async def query(pool, text):
    async with pool.acquire() as conn:
        return conn.execute("SELECT * FROM docs WHERE body ~ $1", text)


def search(pool, text):
    return asyncio.run(query(pool, text))
