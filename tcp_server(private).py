import socket
import threading
import ssl
import hmac
import hashlib

SECRET_KEY = b"supersecretkey"
PASSWORD = "chat123"
clients = {}  # nickname -> socket

def secure_wrap(message: str):
    h = hmac.new(SECRET_KEY, message.encode(), hashlib.sha256).hexdigest()
    return f"{message}|HMAC:{h}"

def broadcast(message, sender_sock):
    for nick, sock in list(clients.items()):
        if sock != sender_sock:
            try:
                sock.sendall(secure_wrap(message).encode())
            except:
                sock.close()
                del clients[nick]

def private_message(target_nick, message, sender_sock):
    sock = clients.get(target_nick)
    if sock:
        sock.sendall(secure_wrap(message).encode())
    else:
        sender_sock.sendall(secure_wrap(f"[Server] ❌ User '{target_nick}' not found.").encode())

def handle_client(sock, addr):
    try:
        credentials = sock.recv(1024).decode()
        nickname, passwd = credentials.split("|")
        if passwd != PASSWORD:
            sock.sendall(secure_wrap("[Server] ❌ Authentication failed.").encode())
            sock.close()
            return

        clients[nickname] = sock
        print(f"[+] {nickname} connected from {addr}")

        while True:
            data = sock.recv(65536)
            if not data:
                break
            decoded = data.decode()

            try:
                msg, tag = decoded.rsplit('|HMAC:', 1)
                if hmac.new(SECRET_KEY, msg.encode(), hashlib.sha256).hexdigest() != tag:
                    continue
            except:
                continue

            if msg.startswith("***"):
                broadcast(msg, sock)
            elif msg.startswith("[voice]|"):
                broadcast(msg, sock)
            elif msg.startswith("@"):
                to, private_msg = msg[1:].split(" ", 1)
                private_message(to, f"[Private from {nickname}] {private_msg}", sock)
            else:
                broadcast(f"{nickname}: {msg}", sock)
    except Exception as e:
        print(f"[-] Error with client: {e}")
    finally:
        print(f"[-] {nickname} disconnected.")
        clients.pop(nickname, None)
        sock.close()

def main():
    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_sock.bind(('0.0.0.0', 9091))
    server_sock.listen(5)

    context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    context.load_cert_chain(certfile="server.crt", keyfile="server.key")

    print("🔐 Secure TCP Server running on port 9090...")

    while True:
        raw_sock, addr = server_sock.accept()
        conn = context.wrap_socket(raw_sock, server_side=True)
        threading.Thread(target=handle_client, args=(conn, addr), daemon=True).start()

if __name__ == "__main__":
    main()
