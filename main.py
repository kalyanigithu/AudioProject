import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from PIL import Image, ImageTk, ImageSequence
from pydub import AudioSegment
import wave
import random
import string
import tempfile
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email.message import EmailMessage
from email import encoders
import os
import webbrowser
import hashlib
import threading
import io

# === User Authentication System ===
USER_DB_FILE = "users.db"

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def save_user(username, password):
    with open(USER_DB_FILE, "a") as f:
        f.write(f"{username}:{hash_password(password)}\n")

def user_exists(username):
    if not os.path.exists(USER_DB_FILE):
        return False
    with open(USER_DB_FILE, "r") as f:
        return any(line.split(":")[0] == username for line in f)

def authenticate(username, password):
    hashed = hash_password(password)
    if not os.path.exists(USER_DB_FILE):
        return False
    with open(USER_DB_FILE, "r") as f:
        return any(line.strip() == f"{username}:{hashed}" for line in f)

# === Utility Functions ===
def generate_password(length=8):
    return ''.join(random.choices(string.ascii_letters + string.digits, k=length))

def message_to_binary(message):
    return ''.join(format(ord(char), '08b') for char in message)

def binary_to_message(binary_data):
    chars = [chr(int(binary_data[i:i+8], 2)) for i in range(0, len(binary_data), 8)]
    return ''.join(chars)

# === Audio encode/decode (unchanged behavior) ===
def encode_audio(input_wav, output_wav, secret_message):
    audio = wave.open(input_wav, mode='rb')
    frame_bytes = bytearray(list(audio.readframes(audio.getnframes())))
    audio.close()
    message = secret_message + '###END###'
    binary_message = ''.join(format(ord(char), '08b') for char in message)
    if len(binary_message) > len(frame_bytes):
        raise ValueError("Message too large for selected audio.")
    for i in range(len(binary_message)):
        frame_bytes[i] = (frame_bytes[i] & 254) | int(binary_message[i])
    encoded_audio = wave.open(output_wav, 'wb')
    encoded_audio.setparams((1, 2, 44100, 0, 'NONE', 'not compressed'))
    encoded_audio.writeframes(frame_bytes)
    encoded_audio.close()

def decode_audio(encoded_wav):
    audio = wave.open(encoded_wav, mode='rb')
    frame_bytes = bytearray(list(audio.readframes(audio.getnframes())))
    audio.close()
    binary_data = ''.join([str(byte & 1) for byte in frame_bytes])
    extracted = binary_to_message(binary_data)
    return extracted.split("###END###")[0]

# === Email helper (attachments list) ===
def send_email_with_attachments(sender_email, receiver_email, smtp_password, subject, body, file_paths):
    msg = EmailMessage()
    msg['Subject'] = subject
    msg['From'] = sender_email
    msg['To'] = receiver_email
    msg.set_content(body)
    for path in file_paths:
        with open(path, 'rb') as f:
            file_data = f.read()
            file_name = os.path.basename(path)
        # choose maintype/subtype generically
        msg.add_attachment(file_data, maintype='application', subtype='octet-stream', filename=file_name)
    with smtplib.SMTP_SSL('smtp.gmail.com', 465) as smtp:
        smtp.login(sender_email, smtp_password)
        smtp.send_message(msg)

# === Helpers: convert audio to WAV if needed ===
def convert_audio_to_wav_if_needed(path):
    """
    Convert supported audio formats to WAV using pydub.
    Returns (wav_path, tmp_path_to_cleanup_or_None)
    """
    if not path:
        raise ValueError("No audio path provided.")
    ext = os.path.splitext(path)[1].lower()
    if ext == ".wav":
        return path, None
    try:
        audio = AudioSegment.from_file(path)
    except Exception as e:
        raise ValueError(f"Unsupported audio or corrupt file: {e}")
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
    tmp.close()
    audio.export(tmp.name, format="wav")
    return tmp.name, tmp.name

# === Encode GUI ===
def show_encode_gui():
    win = tk.Toplevel()
    win.title("Encode Audio")
    win.geometry("800x600")
    win.resizable(False, False)

    bg_label = tk.Label(win)
    bg_label.place(x=0, y=0, relwidth=1, relheight=1)
    try:
        bg_gif = Image.open("assets/bg.gif")
        bg_frames = [ImageTk.PhotoImage(frame.copy().resize((800, 600))) for frame in ImageSequence.Iterator(bg_gif)]
        def animate(i=0):
            frame = bg_frames[i]
            bg_label.configure(image=frame)
            win.after(100, animate, (i + 1) % len(bg_frames))
        animate()
    except Exception:
        pass

    tk.Label(win, text="Audio File (.wav/.mp3/.flac/.ogg/.aiff/.au):", fg="#00FF00", bg="black", font=("Consolas", 12)).place(x=40, y=30)
    file_entry = tk.Entry(win, width=50)
    file_entry.place(x=250, y=30)
    tk.Button(win, text="Browse", command=lambda: file_entry.insert(0, filedialog.askopenfilename(filetypes=[("Audio", "*.wav *.mp3 *.flac *.ogg *.aiff *.au")]))).place(x=600, y=27)

    tk.Label(win, text="Secret Message:", fg="#00FF00", bg="black", font=("Consolas", 12)).place(x=40, y=70)
    msg_entry = tk.Text(win, width=60, height=4)
    msg_entry.place(x=250, y=70)

    tk.Label(win, text="Sender Email:", fg="#00FF00", bg="black", font=("Consolas", 12)).place(x=40, y=160)
    sender_entry = tk.Entry(win, width=50)
    sender_entry.place(x=250, y=160)

    tk.Label(win, text="Receiver Email:", fg="#00FF00", bg="black", font=("Consolas", 12)).place(x=40, y=200)
    receiver_entry = tk.Entry(win, width=50)
    receiver_entry.place(x=250, y=200)

    tk.Label(win, text="SMTP Password:", fg="#00FF00", bg="black", font=("Consolas", 12)).place(x=40, y=240)
    smtp_pass_entry = tk.Entry(win, width=50, show='*')
    smtp_pass_entry.place(x=250, y=240)

    tk.Label(win, text="Generated Password:", fg="#00FF00", bg="black", font=("Consolas", 12)).place(x=40, y=280)
    pwd_entry = tk.Entry(win, width=30)
    pwd_entry.place(x=270, y=280)
    tk.Button(win, text="Generate", command=lambda: pwd_entry.insert(0, generate_password())).place(x=500, y=277)

    def encode_now():
        path = file_entry.get()
        if path and path.endswith(".mp3"):
            tmp_wav = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
            tmp_wav.close()
            sound = AudioSegment.from_mp3(path)
            sound.export(tmp_wav.name, format="wav")
            path = tmp_wav.name

        # ensure conversion for other formats too
        tmp_conv = None
        if path and not path.lower().endswith(".wav"):
            try:
                path, tmp_conv = convert_audio_to_wav_if_needed(path)
            except Exception as e:
                messagebox.showerror("Error", f"Audio conversion error: {e}")
                return

        msg = msg_entry.get("1.0", tk.END).strip()
        pwd = pwd_entry.get()
        sender = sender_entry.get()
        receiver = receiver_entry.get()
        smtp_pwd = smtp_pass_entry.get()

        if not path or not msg or not pwd or not sender or not receiver or not smtp_pwd:
            messagebox.showerror("Error", "All fields required.")
            if tmp_conv:
                try: os.remove(tmp_conv)
                except: pass
            return

        try:
            save_dir = os.path.join(os.getcwd(), "encoded_outputs")
            os.makedirs(save_dir, exist_ok=True)
            filename = f"encoded_{random.randint(1000,9999)}.wav"
            save_path = os.path.join(save_dir, filename)

            encode_audio(path, save_path, f"{pwd}::{msg}")
            subject = "🔐 Secret Audio File via AudioStegoApp"
            body = f"""Hi,\n\nAttached is your secret encoded audio file.\n\nPassword to decode: {pwd}\n\nUse AudioStegoApp to decode it.\n\n- Audio Steganography System"""
            send_email_with_attachments(sender, receiver, smtp_pwd, subject, body, [save_path])
            messagebox.showinfo("Success", f"Encoded & Email Sent!\nFile saved to:\n{save_path}")
        except Exception as e:
            messagebox.showerror("Error", str(e))
        finally:
            if tmp_conv:
                try: os.remove(tmp_conv)
                except: pass

    tk.Button(win, text="Encode & Send", bg="#00FF00", fg="black", font=("Consolas", 12), command=encode_now).place(x=320, y=340)

# === Decode GUI ===
def show_decode_gui(prefill_path=None, delete_after=False):
    win = tk.Toplevel()
    win.title("Decode Audio")
    win.geometry("800x420")
    win.resizable(False, False)

    tk.Label(win, text="Encoded WAV File:", font=("Consolas", 12)).place(x=30, y=40)
    file_entry = tk.Entry(win, width=50)
    file_entry.place(x=200, y=40)
    if prefill_path:
        file_entry.insert(0, prefill_path)
    tk.Button(win, text="Browse", command=lambda: file_entry.insert(0, filedialog.askopenfilename(filetypes=[("WAV Files", "*.wav")]))).place(x=600, y=36)

    tk.Label(win, text="Enter Password:", font=("Consolas", 12)).place(x=30, y=100)
    pwd_entry = tk.Entry(win, width=30, show="*")
    pwd_entry.place(x=200, y=100)

    result_box = tk.Text(win, width=70, height=10)
    result_box.place(x=50, y=160)

    def on_close_cleanup():
        if delete_after:
            try:
                path = file_entry.get()
                if path and os.path.exists(path):
                    os.remove(path)
            except:
                pass
        win.destroy()

    def decode_now():
        path = file_entry.get()
        pwd = pwd_entry.get()
        if not path or not pwd:
            messagebox.showerror("Error", "Both fields required.")
            return
        try:
            extracted = decode_audio(path)
            if "::" in extracted:
                actual_pwd, secret_msg = extracted.split("::", 1)
                if pwd == actual_pwd:
                    result_box.delete("1.0", tk.END)
                    result_box.insert(tk.END, f"Decoded Message:\n{secret_msg}")
                    # cleanup if requested
                    if delete_after:
                        try:
                            os.remove(path)
                        except:
                            pass
                else:
                    messagebox.showerror("Error", "Incorrect Password")
            else:
                messagebox.showerror("Error", "No password/message found in this audio.")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    tk.Button(win, text="Decode", command=decode_now).place(x=360, y=120)
    win.protocol("WM_DELETE_WINDOW", on_close_cleanup)

# === Hide in Image (hides encoded WAV bytes with marker, saves stego PNG, sends image and optionally sends password mail) ===


from tkinter import simpledialog, ttk  # make sure ttk imported

# Updated hide_in_image function with progress bar
def hide_in_image():
    # Ask for cover image
    image_path = filedialog.askopenfilename(title="Select Cover Image", 
                                            filetypes=[("Image files", ".png;.jpg;*.jpeg")])
    if not image_path:
        return
    
    # Ask for audio file to hide
    audio_path = filedialog.askopenfilename(title="Select Audio File", 
                                            filetypes=[("Audio files", "*.wav")])
    if not audio_path:
        return
    
    # Ask for custom password before processing
    custom_password = simpledialog.askstring("Custom Password", "Enter custom password to hide with:", show="*")
    if not custom_password:
        messagebox.showerror("Error", "Password required for hiding.")
        return

    # Progress popup window
    progress_win = tk.Toplevel()
    progress_win.title("Hiding Audio into Image...")
    progress_win.geometry("360x100")
    progress_win.configure(bg="black")
    tk.Label(progress_win, text="Hiding audio into image, please wait...", fg="#00FF00", bg="black").pack(pady=8)
    progress_bar = ttk.Progressbar(progress_win, length=300, mode='determinate')
    progress_bar.pack(pady=6)
    progress_win.update()

    try:
        img = Image.open(image_path)
        img = img.convert("RGB")
        max_capacity = img.width * img.height * 3  # 3 bytes per pixel

        with open(audio_path, "rb") as af:
            audio_data = af.read()

        # Add end marker + password prefix
        audio_data = (custom_password.encode() + b"::" + audio_data + b"###END###")

        if len(audio_data) > max_capacity:
            progress_win.destroy()
            messagebox.showerror("Error", "Cover image too small for this audio file. Use larger image.")
            return

        # Embed audio into image (LSB method)
        pixels = list(img.getdata())
        audio_bits = ''.join(format(byte, '08b') for byte in audio_data)
        new_pixels = []
        bit_index = 0
        total_bits = len(audio_bits)

        for i, pixel in enumerate(pixels):
            r, g, b = pixel
            if bit_index < total_bits:
                r = (r & ~1) | int(audio_bits[bit_index])
                bit_index += 1
            if bit_index < total_bits:
                g = (g & ~1) | int(audio_bits[bit_index])
                bit_index += 1
            if bit_index < total_bits:
                b = (b & ~1) | int(audio_bits[bit_index])
                bit_index += 1
            new_pixels.append((r, g, b))

            # Update progress every 1000 pixels
            if i % 1000 == 0:
                progress_bar["value"] = (bit_index / total_bits) * 100
                progress_win.update_idletasks()

        img.putdata(new_pixels)

        # Save stego image
        progress_win.destroy()
        save_path = filedialog.asksaveasfilename(defaultextension=".png", 
                                                 filetypes=[("PNG files", "*.png")],
                                                 title="Save stego image as")
        if not save_path:
            return
        img.save(save_path)

        # Ask email details
        sender_email = simpledialog.askstring("Sender Email", "Enter sender email:")
        sender_password = simpledialog.askstring("Sender Password", "Enter email password:", show="*")
        receiver_email = simpledialog.askstring("Receiver Email", "Enter receiver email:")

        # Send email with stego image and password.txt
        msg = MIMEMultipart()
        msg['From'] = sender_email
        msg['To'] = receiver_email
        msg['Subject'] = "Hidden Audio Stego Image"

        with open(save_path, "rb") as f:
            mime = MIMEBase('application', 'octet-stream')
            mime.set_payload(f.read())
            encoders.encode_base64(mime)
            mime.add_header('Content-Disposition', f'attachment; filename="{os.path.basename(save_path)}"')
            msg.attach(mime)

        pwd_file = io.BytesIO(custom_password.encode())
        mime_pwd = MIMEBase('application', 'octet-stream')
        mime_pwd.set_payload(pwd_file.read())
        encoders.encode_base64(mime_pwd)
        mime_pwd.add_header('Content-Disposition', 'attachment; filename="password.txt"')
        msg.attach(mime_pwd)

        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(sender_email, sender_password)
        server.sendmail(sender_email, receiver_email, msg.as_string())
        server.quit()

        messagebox.showinfo("Success", "Stego image and password sent successfully!")

    except Exception as e:
        progress_win.destroy()
        messagebox.showerror("Error", f"Failed to hide or send: {e}")



# Updated extract function asks password first, checks password, shows progress bar
def extract_audio_from_image_with_progress():
    # Ask for image file first
    img_path = filedialog.askopenfilename(title="Select image with hidden audio", 
                                          filetypes=[("Image files", "*.png *.jpg *.jpeg")])
    if not img_path:
        return

    # Ask for password first
    input_password = simpledialog.askstring("Password", "Enter password to extract audio:", show="*")
    if not input_password:
        messagebox.showerror("Error", "Password required to extract audio.")
        return

    # Progress popup window
    progress_win = tk.Toplevel()
    progress_win.title("Extracting Audio...")
    progress_win.geometry("360x120")
    progress_win.configure(bg="black")
    tk.Label(progress_win, text="Extracting audio (this may take a while)...", fg="#00FF00", bg="black").pack(pady=8)
    progress_bar = ttk.Progressbar(progress_win, length=300, mode='determinate')
    progress_bar.pack(pady=6)
    progress_win.update()

    def worker():
        try:
            img = Image.open(img_path)
            pixels = list(img.getdata())
            total_pixels = len(pixels)

            bits = []
            count = 0
            for pixel in pixels:
                r, g, b = pixel[:3]
                bits.append(str(r & 1))
                bits.append(str(g & 1))
                bits.append(str(b & 1))
                count += 1
                if count % 1000 == 0:
                    progress_bar["value"] = (count / total_pixels) * 100
                    progress_win.update_idletasks()

            # convert bits to bytes
            all_bytes = [bits[i:i+8] for i in range(0, len(bits), 8)]
            extracted_data = bytes([int("".join(byte), 2) for byte in all_bytes])

            # find marker
            marker_index = extracted_data.find(b"###END###")
            if marker_index == -1:
                progress_win.destroy()
                messagebox.showerror("Error", "No hidden audio found in image.")
                return

            payload = extracted_data[:marker_index]

            # The payload format is: password::audio_data
            if b"::" not in payload:
                progress_win.destroy()
                messagebox.showerror("Error", "Password not found in hidden data.")
                return

            stored_password, audio_data = payload.split(b"::", 1)
            stored_password = stored_password.decode()

            if stored_password != input_password:
                progress_win.destroy()
                messagebox.showerror("Error", "Incorrect password.")
                return

            progress_win.destroy()
            save_path = filedialog.asksaveasfilename(defaultextension=".wav",
                                                     filetypes=[("WAV files", "*.wav")],
                                                     title="Save extracted audio as")
            if not save_path:
                return
            with open(save_path, "wb") as f:
                f.write(audio_data)

            messagebox.showinfo("Success", f"Extracted audio saved to:\n{save_path}\n\nNow use 'Decode Message' to decode it.")
            # optionally open file location (Windows)
            try:
                if os.name == 'nt':
                    os.startfile(save_path)
            except:
                pass

        except Exception as e:
            progress_win.destroy()
            messagebox.showerror("Error", f"Extraction failed: {e}")

    threading.Thread(target=worker).start()

# === Project Description Button ===
def open_project_description():
    webbrowser.open("https://drive.google.com/file/d/1oFHT8SIiwZzuurlzgtxcPi2jPHS1XkIJ/view?usp=sharing");
# === Guide Button ===
def show_guide():
    guide_text = (
        "🛡 What is Steganography?\n"
        "Steganography is the practice of hiding secret data within an ordinary file (like audio or image).\n\n"
        "🔐 How This App Works:\n"
        "- Choose an audio file (WAV/MP3/FLAC/OGG/AIFF/AU). The app converts non-WAV to WAV automatically when needed.\n"
        "- Use Encode to embed message into audio (LSB on audio).\n"
        "- Optionally use 'Hide in Image' to embed the encoded WAV file into an image (LSB on image RGB channels).\n"
        "- 'Hide in Image' will save the stego-image (PNG) and automatically email the stego image to a recipient (no password sent).\n"
        "- After sending the image, you can choose to send the password separately via a customizable email.\n"
        "- To retrieve: use 'Extract Audio' to pull the WAV out of the image. Then use 'Decode Message' to decode it with the password.\n\n"
        "⚠ Notes:\n"
        "- Use a sufficiently large cover image (higher resolution) to store larger audio files.\n"
        "- PNG (lossless) is recommended as cover image; JPG recompression may destroy hidden data if re-saved.\n"
        "- The Extract flow saves the WAV you choose; decode with the Decode Message tool.\n"
    )
    messagebox.showinfo("Guide", guide_text)

# === Main GUI ===
def main():
    root = tk.Tk()
    root.title("Audio Steganography Tool")
    root.geometry("900x750")
    root.resizable(False, False)

    bg_label = tk.Label(root)
    bg_label.place(x=0, y=0, relwidth=1, relheight=1)
    try:
        bg_gif = Image.open("assets/bg.gif")
        bg_frames = [ImageTk.PhotoImage(frame.copy().resize((900, 750))) for frame in ImageSequence.Iterator(bg_gif)]
        def animate(i=0):
            frame = bg_frames[i]
            bg_label.configure(image=frame)
            root.after(100, animate, (i + 1) % len(bg_frames))
        animate()
    except Exception  as e:
        print("GIF Loading error:",e)

    tk.Label(root, text="AUDIO STEGANOGRAPHY TOOL", font=("Consolas", 20, "bold"), fg="#00FF00", bg="black").place(relx=0.5, y=40, anchor="center")

    button_style = {
        "font": ("Consolas", 14, "bold"),
        "bg": "#000000",
        "fg": "#00FF00",
        "activebackground": "#00FF00",
        "activeforeground": "#000000",
        "width": 25,
        "height": 2,
        "bd": 3,
        "relief": "ridge",
        "cursor": "hand2"
    }

    tk.Button(root, text="Project Description", command=open_project_description, **button_style).place(relx=0.5, rely=0.25, anchor="center")
    tk.Button(root, text="Encode Message", command=show_encode_gui, **button_style).place(relx=0.5, rely=0.37, anchor="center")
    tk.Button(root, text="Decode Message", command=show_decode_gui, **button_style).place(relx=0.5, rely=0.49, anchor="center")
    tk.Button(root, text="Hide in Image", command=hide_in_image, **button_style).place(relx=0.5, rely=0.61, anchor="center")
    tk.Button(root, text="Extract Audio", command=extract_audio_from_image_with_progress, **button_style).place(relx=0.5, rely=0.73, anchor="center")
    tk.Button(root, text="Guide", command=show_guide, **button_style).place(relx=0.5, rely=0.85, anchor="center")

    root.mainloop()

# === Login / Signup GUIs ===
def show_login_screen():
    login_win = tk.Tk()
    login_win.title("Login")
    login_win.geometry("400x300")
    login_win.configure(bg="black")
    login_win.resizable(False, False)

    tk.Label(login_win, text="Username:", bg="black", fg="#00FF00", font=("Consolas", 12)).place(x=50, y=60)
    username_entry = tk.Entry(login_win, width=30)
    username_entry.place(x=160, y=60)

    tk.Label(login_win, text="Password:", bg="black", fg="#00FF00", font=("Consolas", 12)).place(x=50, y=100)
    password_entry = tk.Entry(login_win, show="*", width=30)
    password_entry.place(x=160, y=100)

    def attempt_login():
        username = username_entry.get()
        password = password_entry.get()
        if authenticate(username, password):
            login_win.destroy()
            main()
        else:
            messagebox.showerror("Login Failed", "Invalid username or password.")

    def go_to_signup():
        login_win.destroy()
        show_signup_screen()

    tk.Button(login_win, text="Login", command=attempt_login, width=10, bg="#00FF00", fg="black").place(x=100, y=160)
    tk.Button(login_win, text="Signup", command=go_to_signup, width=10, bg="#00FF00", fg="black").place(x=220, y=160)

    login_win.mainloop()

def show_signup_screen():
    signup_win = tk.Tk()
    signup_win.title("Signup")
    signup_win.geometry("400x300")
    signup_win.configure(bg="black")
    signup_win.resizable(False, False)

    tk.Label(signup_win, text="New Username:", bg="black", fg="#00FF00", font=("Consolas", 12)).place(x=50, y=60)
    username_entry = tk.Entry(signup_win, width=30)
    username_entry.place(x=180, y=60)

    tk.Label(signup_win, text="New Password:", bg="black", fg="#00FF00", font=("Consolas", 12)).place(x=50, y=100)
    password_entry = tk.Entry(signup_win, show="*", width=30)
    password_entry.place(x=180, y=100)

    def attempt_signup():
        username = username_entry.get()
        password = password_entry.get()
        if user_exists(username):
            messagebox.showerror("Signup Failed", "Username already exists.")
        else:
            save_user(username, password)
            messagebox.showinfo("Success", "User created! You can now log in.")
            signup_win.destroy()
            show_login_screen()

    tk.Button(signup_win, text="Signup", command=attempt_signup, width=10, bg="#00FF00", fg="black").place(x=150, y=160)

    signup_win.mainloop()

# === Start Here ===
if __name__ == "__main__":
    show_login_screen()