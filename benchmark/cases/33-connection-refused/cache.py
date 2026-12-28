import socket


def connect_cache(host, port):
    return socket.create_connection((host, port), timeout=5)
