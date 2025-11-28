import socket
import ssl
import threading
from datetime import datetime
from tkinter import simpledialog
import ttkbootstrap as ttk
from ttkbootstrap.constants import *
import sounddevice as sd
from scipy.io.wavfile import write
import tempfile
import base64
import os
import hmac
import hashlib

SECRET_KEY = b"supersecretkey"  # Shared secret for HMAC

class SecureTCPChatClient:
    def __init__(self, master):
        self.master = master
        self.master.title("Secure TCP Chat")
        self.client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

        self.stealth_enabled = simpledialog.askstring("Stealth Mode", "Enable stealth mode? (yes/no):", parent=master)
        self.stealth_enabled = self.stealth_enabled and self.stealth_enabled.strip().lower() == "yes"

        self.server_ip = simpledialog.askstring("Server IP", "Enter Server IP:", parent=master)
        self.nickname = simpledialog.askstring("Nickname", "Your nickname:", parent=master)
        self.password = simpledialog.askstring("Password", "Enter shared password:", parent=master)
        self.recipient = simpledialog.askstring("Recipient", "Recipient nickname (optional):", parent=master)

        context = ssl.create_default_context()
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE

        try:
            wrapped_socket = context.wrap_socket(self.client, server_hostname=self.server_ip)
            wrapped_socket.connect((self.server_ip, 9091))
            self.client = wrapped_socket
            self.client.sendall(f"{self.nickname}|{self.password}".encode())
        except Exception as e:
            print(f"❌ Connection error: {e}")
            return

        self.build_gui()
        threading.Thread(target=self.receive, daemon=True).start()

        if not self.stealth_enabled:
            try:
                self.send_secure(f"*** {self.nickname} joined the chat ***")
            except:
                self.display_message("❌ Join message failed")

    def build_gui(self):
        self.chat_frame = ttk.Frame(self.master, padding=10)
        self.chat_frame.pack(fill=BOTH, expand=True)

        self.text_area = ttk.Text(self.chat_frame, wrap="word", height=20, font=("Consolas", 10),
                                  foreground="#00ffcc", background="#101010", state="disabled")
        self.text_area.pack(fill=BOTH, expand=True)

        self.entry = ttk.Entry(self.chat_frame, font=("Consolas", 10))
        self.entry.pack(fill=X, pady=(5, 0))
        self.entry.bind("<Return>", self.send_message)

        self.controls = ttk.Frame(self.chat_frame)
        self.controls.pack(fill=X, pady=5)

        self.voice_btn = ttk.Button(self.controls, text="🎤 Start VM", bootstyle="success-outline",
                                    command=self.toggle_voice_recording)
        self.voice_btn.pack(side=LEFT, expand=True, fill=X, padx=2)

        self.stealth_var = ttk.IntVar(value=1 if self.stealth_enabled else 0)
        self.stealth_check = ttk.Checkbutton(self.controls, text="🦇 Stealth Mode",
                                             variable=self.stealth_var, bootstyle="danger-toolbutton")
        self.stealth_check.pack(side=LEFT, padx=5)

        self.is_recording = False
        self.audio_buffer = None

    def secure_wrap(self, message: str):
        hmac_digest = hmac.new(SECRET_KEY, message.encode(), hashlib.sha256).hexdigest()
        return f"{message}|HMAC:{hmac_digest}"

    def send_secure(self, msg):
        secured_msg = self.secure_wrap(msg)
        self.client.sendall(secured_msg.encode())

    def verify_hmac(self, data: str):
        try:
            message, tag = data.rsplit('|HMAC:', 1)
            expected = hmac.new(SECRET_KEY, message.encode(), hashlib.sha256).hexdigest()
            return expected == tag, message
        except Exception:
            return False, data

    def send_message(self, event=None):
        msg = self.entry.get()
        if msg:
            full_msg = f"@{self.recipient} {msg}" if self.recipient else msg
            self.send_secure(full_msg)
            self.display_message(f"{self.nickname}: {msg}")
            self.entry.delete(0, 'end')

    def toggle_voice_recording(self):
        if not self.is_recording:
            self.start_voice_recording()
        else:
            self.stop_voice_recording()

    def start_voice_recording(self):
        self.fs = 22050
        self.seconds = 15
        self.is_recording = True
        self.voice_btn.config(text="⏹ End VM")
        self.audio_buffer = sd.rec(int(self.seconds * self.fs), samplerate=self.fs, channels=1)
        sd.wait()

    def stop_voice_recording(self):
        sd.stop()
        self.voice_btn.config(text="🎤 Start VM")
        self.is_recording = False

        if self.audio_buffer is None or not self.audio_buffer.any():
            self.display_message("⚠ No audio recorded.")
            return

        path = os.path.join(tempfile.gettempdir(), "secure_voice.wav")
        write(path, self.fs, self.audio_buffer)
        with open(path, "rb") as f:
            encoded = base64.b64encode(f.read()).decode()

        voice_label = f"[voice]|{self.nickname}|{encoded}"
        self.send_secure(voice_label)
        self.display_message("📤 Voice message sent.")

    def receive(self):
        while True:
            try:
                data = self.client.recv(65536)
                if not data:
                    break
                decoded = data.decode()
                valid, message = self.verify_hmac(decoded)
                if not valid:
                    self.display_message("⚠ Integrity check failed. Message discarded.")
                    continue

                if message.startswith("[voice]|"):
                    _, name, b64data = message.split("|", 2)
                    filename = os.path.join(tempfile.gettempdir(), f"{name}_recv.wav")
                    with open(filename, "wb") as f:
                        f.write(base64.b64decode(b64data))
                    self.display_message(f"🎧 {name} sent a voice message: {filename}")
                else:
                    self.display_message(message)
            except Exception as e:
                self.display_message(f"❌ Receive error: {e}")
                break

    def display_message(self, msg):
        timestamp = datetime.now().strftime("[%H:%M:%S]")
        self.text_area.config(state="normal")
        self.text_area.insert("end", f"{timestamp} {msg}\n")
        self.text_area.config(state="disabled")
        self.text_area.yview("end")


if __name__ == "__main__":
    root = ttk.Window(themename="cyborg")
    app = SecureTCPChatClient(root)
    root.mainloop()
