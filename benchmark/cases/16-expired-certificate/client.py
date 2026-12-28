def fetch_rates(session, url):
    return session.get(url, timeout=5).json()
