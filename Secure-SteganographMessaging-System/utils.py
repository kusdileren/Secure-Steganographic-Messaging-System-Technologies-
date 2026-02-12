import base64
from Crypto.Cipher import DES
from Crypto.Util.Padding import pad, unpad
from PIL import Image
import io

# --- KRİPTOGRAFİ (DES) MODÜLÜ ---

def get_valid_des_key(password):
    """
    DES anahtarı tam 8 byte olmalıdır. 
    Parola kısaysa doldurur, uzunsa kırpar.
    """
    if len(password) > 8:
        return password[:8].encode('utf-8')
    else:
        return password.ljust(8, ' ').encode('utf-8')

def des_encrypt(plain_text, password):
    """Metni verilen parola ile DES kullanarak şifreler."""
    key = get_valid_des_key(password)
    cipher = DES.new(key, DES.MODE_ECB)
    # Veriyi byte'a çevir ve 8'in katı olacak şekilde padding yap
    padded_text = pad(plain_text.encode('utf-8'), DES.block_size)
    encrypted_bytes = cipher.encrypt(padded_text)
    # Ağda taşınabilir olması için Base64 string'e çeviriyoruz
    return base64.b64encode(encrypted_bytes).decode('utf-8')

def des_decrypt(encrypted_text_base64, password):
    """Şifreli metni verilen parola ile çözer."""
    try:
        key = get_valid_des_key(password)
        cipher = DES.new(key, DES.MODE_ECB)
        encrypted_bytes = base64.b64decode(encrypted_text_base64)
        decrypted_padded = cipher.decrypt(encrypted_bytes)
        return unpad(decrypted_padded, DES.block_size).decode('utf-8')
    except Exception as e:
        return f"[HATA] Şifre çözülemedi: {e}"

# --- STEGANOGRAFİ (LSB) MODÜLÜ ---

def stego_embed(image_path, secret_text):
    """
    Görüntü dosyasının içine metni saklar (LSB Yöntemi).
    Geriye, içine veri saklanmış olan resmin byte verisini döner.
    """
    img = Image.open(image_path)
    img = img.convert("RGB")  # RGB formatına zorla
    
    # Mesajın bittiğini anlamak için özel bir sonlandırıcı ekliyoruz
    secret_text += "#####" 
    binary_message = ''.join(format(ord(i), '08b') for i in secret_text)
    data_len = len(binary_message)
    
    pixels = list(img.getdata())
    new_pixels = []
    
    idx = 0
    for pixel in pixels:
        if idx < data_len:
            r, g, b = pixel
            # Mavinin (Blue) son bitini değiştir
            b_bin = format(b, '08b')
            new_b_bin = b_bin[:-1] + binary_message[idx]
            new_b = int(new_b_bin, 2)
            new_pixels.append((r, g, new_b))
            idx += 1
        else:
            new_pixels.append(pixel)
            
    img.putdata(new_pixels)
    
    # Resmi bellekte (RAM) byte dizisi olarak kaydet
    img_byte_arr = io.BytesIO()
    img.save(img_byte_arr, format='PNG')
    return img_byte_arr.getvalue()

def stego_extract(image_bytes):
    """
    Byte olarak gelen resmin içindeki saklı metni çıkarır.
    """
    img = Image.open(io.BytesIO(image_bytes))
    img = img.convert("RGB")
    pixels = list(img.getdata())
    
    binary_data = ""
    for pixel in pixels:
        r, g, b = pixel
        # Sadece mavi kanalın son bitini al
        binary_data += format(b, '08b')[-1]
    
    # Binary'i karaktere çevir
    all_text = ""
    for i in range(0, len(binary_data), 8):
        byte = binary_data[i:i+8]
        if len(byte) < 8: break
        char = chr(int(byte, 2))
        all_text += char
        # Sonlandırıcıyı kontrol et
        if all_text.endswith("#####"):
            return all_text[:-5] # Sonlandırıcıyı sil ve döndür
    return "" # Bulunamazsa boş dön
