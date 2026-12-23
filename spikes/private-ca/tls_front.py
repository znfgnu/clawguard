"""HTTPS in front of the unchanged order desk: PORT CERT KEY DESK_PORT. Notes every completed TLS handshake."""

import socket
import ssl
import sys
import threading

port, cert, key, desk = int(sys.argv[1]), sys.argv[2], sys.argv[3], int(sys.argv[4])
context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
context.load_cert_chain(cert, key)


def copy(source, target):
    try:
        while data := source.recv(65536):
            target.sendall(data)
        target.shutdown(socket.SHUT_WR)
    except OSError:
        pass


def serve(raw):
    try:
        with context.wrap_socket(raw, server_side=True) as client, socket.create_connection(("127.0.0.1", desk)) as inner:
            print("handshake", client.version(), flush=True)
            back = threading.Thread(target=copy, args=(inner, client))
            back.start()
            copy(client, inner)
            back.join()
    except OSError as error:
        print("refused", type(error).__name__, getattr(error, "reason", ""), flush=True)


listener = socket.create_server(("127.0.0.1", port))
while True:
    threading.Thread(target=serve, args=(listener.accept()[0],), daemon=True).start()
