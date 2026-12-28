import asyncio


async def touch_session(pool, session_id):
    conn = await pool.acquire()
    conn.execute("UPDATE sessions SET seen = now() WHERE id = $1", session_id)


def refresh(pool, session_id):
    asyncio.run(touch_session(pool, session_id))
