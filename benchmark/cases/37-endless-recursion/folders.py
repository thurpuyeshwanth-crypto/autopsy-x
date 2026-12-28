def depth(folder):
    return 1 + depth(folder["parent"])
