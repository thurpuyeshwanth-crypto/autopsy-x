def release(version, checks):
    return all(check(version) for check in checks)
