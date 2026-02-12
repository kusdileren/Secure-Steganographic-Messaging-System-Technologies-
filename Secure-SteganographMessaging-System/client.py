import socket
import threading
import json
import base64
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import os
import struct
from utils import stego_embed, des_encrypt, des_decrypt

HOST = '127.0.0.1'
PORT = 12345

COLOR_BG_DARK = "#1F2C33"
COLOR_LIST_BG = "#111B21"
COLOR_CHAT_BG = "#0B141A"
COLOR_ACCENT = "#00A884"
FONT_MAIN = ("Helvetica", 10)
FONT_BOLD = ("Helvetica", 11, "bold")
FONT_HEADER = ("Helvetica", 12, "bold")

class SecureChatClient:
    def __init__(self, root):
        self.root = root
        self.root.title("Guvenli Mesajlasma")
        self.root.geometry("950x650")
        self.root.configure(bg=COLOR_BG_DARK)
        
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.my_password = "" 
        self.username = ""
        self.selected_image_path = None
        self.current_chat_partner = None
        self.chat_buffer = [] 

        try:
            self.sock.connect((HOST, PORT))
        except:
            messagebox.showerror("Hata", "Sunucu kapali!")
            root.destroy()
            return

        self.build_auth_ui()
        self.running = True
        self.listen_thread = threading.Thread(target=self.listen_server, daemon=True)
        self.listen_thread.start()

    def send_msg(self, data):
        try:
            msg_bytes = json.dumps(data).encode('utf-8')
            header = struct.pack('>I', len(msg_bytes))
            self.sock.sendall(header + msg_bytes)
        except: pass

    def recv_msg(self):
        try:
            raw_msglen = self.recvall(4)
            if not raw_msglen: return None
            msglen = struct.unpack('>I', raw_msglen)[0]
            return json.loads(self.recvall(msglen).decode('utf-8'))
        except: return None

    def recvall(self, n):
        data = b''
        while len(data) < n:
            try:
                packet = self.sock.recv(n - len(data))
                if not packet: return None
                data += packet
            except: return None
        return data

    # --- ARAYÜZ KISIMLARI ---
    def build_auth_ui(self):
        self.auth_frame = tk.Frame(self.root, bg=COLOR_BG_DARK)
        self.auth_frame.place(relx=0.5, rely=0.5, anchor="center")

        self.notebook = ttk.Notebook(self.auth_frame)
        self.notebook.pack(pady=10, padx=10)

        # GİRİŞ SEKME
        self.tab_login = tk.Frame(self.notebook, bg=COLOR_BG_DARK)
        self.notebook.add(self.tab_login, text="GİRİŞ YAP")
        tk.Label(self.tab_login, text="Kullanıcı Adı:", bg=COLOR_BG_DARK, fg="white").pack(pady=5)
        self.entry_log_user = tk.Entry(self.tab_login)
        self.entry_log_user.pack(pady=5)
        tk.Label(self.tab_login, text="Parola:", bg=COLOR_BG_DARK, fg="white").pack(pady=5)
        self.entry_log_pass = tk.Entry(self.tab_login, show="*")
        self.entry_log_pass.pack(pady=5)
        tk.Button(self.tab_login, text="GİRİŞ", command=self.do_login, bg=COLOR_ACCENT, fg="white").pack(pady=20, fill="x")

        # KAYIT SEKME
        self.tab_register = tk.Frame(self.notebook, bg=COLOR_BG_DARK)
        self.notebook.add(self.tab_register, text="YENİ KAYIT")
        tk.Label(self.tab_register, text="Yeni Kullanıcı Adı:", bg=COLOR_BG_DARK, fg="white").pack(pady=5)
        self.entry_reg_user = tk.Entry(self.tab_register)
        self.entry_reg_user.pack(pady=5)
        tk.Label(self.tab_register, text="Parola:", bg=COLOR_BG_DARK, fg="white").pack(pady=5)
        self.entry_reg_pass = tk.Entry(self.tab_register, show="*")
        self.entry_reg_pass.pack(pady=5)
        self.btn_img = tk.Button(self.tab_register, text="Resim Seç", command=self.select_image)
        self.btn_img.pack(pady=10)
        self.lbl_img_path = tk.Label(self.tab_register, text="", bg=COLOR_BG_DARK, fg="gray")
        self.lbl_img_path.pack()
        tk.Button(self.tab_register, text="KAYIT OL", command=self.do_register, bg="#E67E22", fg="white").pack(pady=20, fill="x")

    def build_chat_ui(self):
        if hasattr(self, 'auth_frame'): self.auth_frame.destroy()
        
        self.root.title(f"Guvenli Mesajlasma - {self.username}")

        self.main_container = tk.Frame(self.root, bg=COLOR_CHAT_BG)
        self.main_container.pack(fill="both", expand=True)

        # SOL PANEL
        self.left_panel = tk.Frame(self.main_container, bg=COLOR_LIST_BG, width=220)
        self.left_panel.pack(side="left", fill="y")
        
        # --- KENDİ İSMİNİ GÖSTEREN BÖLÜM (GÜNCELLENDİ) ---
        profile_frame = tk.Frame(self.left_panel, bg="#202C33", pady=10)
        profile_frame.pack(fill="x")
        # BURASI DEĞİŞTİ: "BEN" YERİNE "KULLANICI" YAZIYOR ARTIK
        tk.Label(profile_frame, text="KULLANICI:", bg="#202C33", fg="#8696A0", font=("Helvetica", 8)).pack()
        tk.Label(profile_frame, text=self.username, bg="#202C33", fg=COLOR_ACCENT, font=FONT_HEADER).pack()
        # --------------------------------------------------

        tk.Label(self.left_panel, text="KİŞİLER LİSTESİ", bg=COLOR_LIST_BG, fg="white", font=FONT_BOLD).pack(pady=(20, 5))
        
        tk.Button(self.left_panel, text="↻ Yenile", command=self.refresh_users, bg="#2A3942", fg="white", relief="flat").pack(fill="x", padx=5)
        
        self.listbox_users = tk.Listbox(self.left_panel, bg=COLOR_LIST_BG, fg="white", font=FONT_MAIN, borderwidth=0, highlightthickness=0)
        self.listbox_users.pack(fill="both", expand=True, padx=10, pady=10)
        self.listbox_users.bind('<<ListboxSelect>>', self.on_user_select)

        # SAĞ PANEL
        self.right_panel = tk.Frame(self.main_container, bg=COLOR_CHAT_BG)
        self.right_panel.pack(side="right", fill="both", expand=True)

        # Chat Başlığı
        self.lbl_header = tk.Label(self.right_panel, text="Kimse Seçilmedi", bg="#202C33", fg="white", font=FONT_BOLD, height=3, anchor="w", padx=20)
        self.lbl_header.pack(fill="x")

        self.txt_chat = tk.Text(self.right_panel, bg=COLOR_CHAT_BG, fg="white", font=FONT_MAIN, state="disabled", padx=10, pady=10, bd=0)
        self.txt_chat.pack(fill="both", expand=True)
        self.txt_chat.tag_config('sent', foreground="#90EE90", justify="right")
        self.txt_chat.tag_config('recv', foreground="white", justify="left")

        bottom = tk.Frame(self.right_panel, bg="#202C33", height=60)
        bottom.pack(fill="x")
        bottom.pack_propagate(False)

        self.entry_msg = tk.Entry(bottom, font=("Helvetica", 12), bg="#2A3942", fg="white", insertbackground="white", relief="flat")
        self.entry_msg.pack(side="left", fill="both", expand=True, padx=15, pady=10)
        self.entry_msg.bind("<Return>", lambda event: self.send_message())
        
        tk.Button(bottom, text="GÖNDER", command=self.send_message, bg=COLOR_ACCENT, fg="white", font=FONT_BOLD, relief="flat").pack(side="right", padx=15)

        self.refresh_users()

    def select_image(self):
        filename = filedialog.askopenfilename(initialdir=os.getcwd(), title="Resim Seç", filetypes=[("Resim", "*.png *.jpg *.jpeg")])
        if filename:
            self.selected_image_path = filename
            self.lbl_img_path.config(text="Seçildi ✓", fg=COLOR_ACCENT)

    def do_register(self):
        user = self.entry_reg_user.get()
        pwd = self.entry_reg_pass.get()
        if not user or not pwd or not self.selected_image_path: return
        self.my_password = pwd
        self.username = user
        try:
            stego = stego_embed(self.selected_image_path, pwd)
            img_b64 = base64.b64encode(stego).decode('utf-8')
            self.send_msg({"action": "REGISTER", "username": user, "image_data": img_b64})
        except Exception as e: messagebox.showerror("Hata", str(e))

    def do_login(self):
        user = self.entry_log_user.get()
        pwd = self.entry_log_pass.get()
        if not user or not pwd: return
        self.my_password = pwd
        self.username = user
        self.send_msg({"action": "LOGIN", "username": user, "password": pwd})

    def refresh_users(self):
        self.send_msg({"action": "GET_USERS"})

    def on_user_select(self, event):
        sel = self.listbox_users.curselection()
        if not sel: return
        target = self.listbox_users.get(sel[0])
        self.current_chat_partner = target
        self.lbl_header.config(text=f"👤 {target} (Yükleniyor...)")
        self.send_msg({"action": "GET_HISTORY", "with": target})

    def send_message(self):
        if not self.current_chat_partner: return
        plain = self.entry_msg.get()
        if not plain: return
        
        try:
            enc = des_encrypt(plain, self.my_password)
            self.send_msg({"action": "SEND_MSG", "to": self.current_chat_partner, "message": enc})
            self.entry_msg.delete(0, tk.END)
        except Exception as e:
            print(f"Hata: {e}")

    def listen_server(self):
        while self.running:
            try:
                resp = self.recv_msg()
                if not resp: break
                
                action = resp.get("action")
                
                if resp.get("status") == "OK" and ("Basarili" in resp.get("msg", "")):
                    self.root.after(0, self.build_chat_ui)

                elif resp.get("status") == "ERR":
                    messagebox.showerror("Hata", resp["msg"])

                elif action == "USER_LIST":
                    users = resp["users"]
                    self.listbox_users.delete(0, tk.END)
                    for u in users:
                        if u != self.username: self.listbox_users.insert(tk.END, u)

                elif action == "HISTORY_DATA":
                    if resp["with"] == self.current_chat_partner:
                        self.chat_buffer = resp["data"]
                        self.root.after(0, self.update_chat_window)

                elif action == "MSG_SENT_OK":
                    if self.current_chat_partner == resp["to"]:
                        self.send_msg({"action": "GET_HISTORY", "with": self.current_chat_partner})

                elif action == "INCOMING":
                    data = resp["data"]
                    sender = data["from"]
                    if sender == self.current_chat_partner:
                         self.send_msg({"action": "GET_HISTORY", "with": sender})
                    else:
                        print(f"Yeni mesaj: {sender}")

            except Exception as e:
                print(f"Dinleme hatasi: {e}")
                break

    def update_chat_window(self):
        self.lbl_header.config(text=f"👤 {self.current_chat_partner}")
        self.txt_chat.config(state="normal")
        self.txt_chat.delete("1.0", tk.END)
        
        for record in self.chat_buffer:
            sender = record["sender"]
            encrypted_content = record["content"]
            try:
                plain_text = des_decrypt(encrypted_content, self.my_password)
                tag = 'sent' if sender == self.username else 'recv'
                self.txt_chat.insert(tk.END, f"{plain_text}\n", tag)
            except:
                self.txt_chat.insert(tk.END, "[Sifre Cozulemedi]\n", 'recv')
        
        self.txt_chat.config(state="disabled")
        self.txt_chat.see(tk.END)

if __name__ == "__main__":
    root = tk.Tk()
    client = SecureChatClient(root)
    root.mainloop()