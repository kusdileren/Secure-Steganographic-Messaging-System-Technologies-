import socket
import threading
import json
import base64
import struct
import os
from utils import stego_extract, des_decrypt, des_encrypt

HOST = '127.0.0.1'
PORT = 12345

# --- SUNUCU GİZLİ ANAHTARI (Veritabanını şifrelemek için) ---
# JSON dosyasını açan kişi artık mesajları okuyamaz!
SERVER_MASTER_KEY = "SERVER99" 

# --- VERİTABANI DOSYALARI ---
DB_USERS = "db_users.json"
DB_HISTORY = "db_history.json" 

active_clients = {} 

def load_db(filename):
    if not os.path.exists(filename): return {}
    with open(filename, 'r') as f: return json.load(f)

def save_db(filename, data):
    with open(filename, 'w') as f: json.dump(data, f, indent=4)

users_keys = load_db(DB_USERS)       
chat_history_db = load_db(DB_HISTORY) 

def get_chat_id(user1, user2):
    users = sorted([user1, user2])
    return f"{users[0]}-{users[1]}"

# --- İLETİŞİM ---
def send_msg(sock, data):
    try:
        msg_bytes = json.dumps(data).encode('utf-8')
        header = struct.pack('>I', len(msg_bytes))
        sock.sendall(header + msg_bytes)
    except: pass

def recv_msg(sock):
    try:
        raw_msglen = recvall(sock, 4)
        if not raw_msglen: return None
        msglen = struct.unpack('>I', raw_msglen)[0]
        return json.loads(recvall(sock, msglen).decode('utf-8'))
    except: return None

def recvall(sock, n):
    data = b''
    while len(data) < n:
        packet = sock.recv(n - len(data))
        if not packet: return None
        data += packet
    return data

def handle_client(client_socket):
    current_user = None
    try:
        while True:
            payload = recv_msg(client_socket)
            if not payload: break
            
            action = payload.get('action')

            if action == 'REGISTER':
                username = payload['username']
                img_b64 = payload['image_data']
                
                if username in users_keys:
                    send_msg(client_socket, {"status": "ERR", "msg": "Kullanici adi dolu!"})
                    continue

                try:
                    img_bytes = base64.b64decode(img_b64)
                    extracted_password = stego_extract(img_bytes)
                    users_keys[username] = extracted_password
                    save_db(DB_USERS, users_keys)
                    
                    current_user = username
                    active_clients[username] = client_socket
                    send_msg(client_socket, {"status": "OK", "msg": "Kayit Basarili"})
                except Exception as e:
                    send_msg(client_socket, {"status": "ERR", "msg": f"Hata: {str(e)}"})

            elif action == 'LOGIN':
                username = payload['username']
                password = payload['password']
                
                if username in users_keys and users_keys[username] == password:
                    current_user = username
                    active_clients[username] = client_socket
                    print(f"[GIRIS] {username}")
                    send_msg(client_socket, {"status": "OK", "msg": "Giris Basarili"})
                else:
                    send_msg(client_socket, {"status": "ERR", "msg": "Hatali bilgi!"})

            elif action == 'GET_USERS':
                users = list(users_keys.keys())
                send_msg(client_socket, {"action": "USER_LIST", "users": users})

            # --- GEÇMİŞİ İSTEME ---
            elif action == 'GET_HISTORY':
                target_user = payload['with']
                chat_id = get_chat_id(current_user, target_user)
                
                history = chat_history_db.get(chat_id, [])
                
                encrypted_history = []
                requester_key = users_keys[current_user]
                
                for record in history:
                    # 1. Önce veritabanındaki (Sunucu Anahtarlı) şifreyi çöz
                    db_encrypted_text = record["text"]
                    plain_text = des_decrypt(db_encrypted_text, SERVER_MASTER_KEY)
                    
                    # 2. Sonra isteyen kişinin anahtarıyla tekrar şifrele
                    user_encrypted_text = des_encrypt(plain_text, requester_key)
                    
                    encrypted_history.append({"sender": record["sender"], "content": user_encrypted_text})
                
                send_msg(client_socket, {"action": "HISTORY_DATA", "with": target_user, "data": encrypted_history})

            # --- MESAJ GÖNDERME ---
            elif action == 'SEND_MSG':
                target_user = payload['to']
                encrypted_msg_from_sender = payload['message']
                
                try:
                    # 1. Gönderenin anahtarıyla gelen paketi çöz
                    sender_key = users_keys[current_user]
                    plain_text = des_decrypt(encrypted_msg_from_sender, sender_key)
                    
                    # 2. Veritabanına kaydederken SUNUCU ANAHTARIYLA ŞİFRELE
                    # İşte senin istediğin güvenlik burası!
                    db_safe_text = des_encrypt(plain_text, SERVER_MASTER_KEY)
                    
                    chat_id = get_chat_id(current_user, target_user)
                    if chat_id not in chat_history_db: chat_history_db[chat_id] = []
                    
                    # JSON'a şifreli halini yazıyoruz
                    chat_history_db[chat_id].append({"sender": current_user, "text": db_safe_text})
                    save_db(DB_HISTORY, chat_history_db)
                    
                    # 3. Karşı taraf online ise onun anahtarıyla şifrele ve yolla
                    if target_user in active_clients:
                        if target_user in users_keys:
                            target_key = users_keys[target_user]
                            re_encrypted = des_encrypt(plain_text, target_key)
                            msg_packet = {"from": current_user, "content": re_encrypted}
                            send_msg(active_clients[target_user], {"action": "INCOMING", "data": msg_packet})

                    send_msg(client_socket, {"action": "MSG_SENT_OK", "to": target_user})

                except Exception as e:
                    print(f"Mesaj hatasi: {e}")

    except Exception as e:
        print(f"Hata: {e}")
    finally:
        if current_user in active_clients: del active_clients[current_user]
        client_socket.close()

def start_server():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try: server.bind((HOST, PORT))
    except: 
        print(f"Port {PORT} dolu!")
        return
    server.listen(5)
    print(f"Sunucu {HOST}:{PORT} (Sifreli Veritabani Modu) devrede...")
    while True:
        client, addr = server.accept()
        threading.Thread(target=handle_client, args=(client,)).start()

if __name__ == "__main__":
    start_server()