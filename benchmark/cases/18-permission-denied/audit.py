def append_audit(path, line):
    with open(path, "a") as handle:
        handle.write(line)
