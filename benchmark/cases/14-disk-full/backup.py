def write_backup(handle, chunks):
    for chunk in chunks:
        handle.write(chunk)
