import sys
import subprocess
import os
import time
import random
import threading
import tkinter as tk
from tkinter import ttk, messagebox

# Auto install required packages if missing
def install_and_import(package):
    try:
        __import__(package)
    except ImportError:
        print(f"Installing {package} ...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", package])

for pkg in ["undetected_chromedriver", "selenium"]:
    install_and_import(pkg)

import undetected_chromedriver as uc
from selenium.webdriver.common.by import By

ACCOUNT_FILE = "accounts.txt"
PROXY_FILE = "proxies.txt"
UA_FILE = "user_agents.txt"
PROFILE_DIR = "profiles"
THREADS = 10

# Tạo file mẫu nếu chưa tồn tại
def ensure_txt_files():
    created = []
    if not os.path.exists(ACCOUNT_FILE):
        with open(ACCOUNT_FILE, "w", encoding="utf-8") as f:
            f.write("uid_fb1|pass_fb1\nmail_fb2@gmail.com|pass_fb2\n")
        created.append(ACCOUNT_FILE)
    if not os.path.exists(PROXY_FILE):
        with open(PROXY_FILE, "w", encoding="utf-8") as f:
            f.write("123.123.123.10:1080\n123.123.123.11:3128:user1:pass1\n")
        created.append(PROXY_FILE)
    if not os.path.exists(UA_FILE):
        with open(UA_FILE, "w", encoding="utf-8") as f:
            f.write("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/117.0.0.0 Safari/537.36\n")
        created.append(UA_FILE)
    if created:
        messagebox.showinfo("Khởi tạo file", "Đã tạo các file cấu hình mẫu:\n" + "\n".join(created) + "\nBạn cần điền lại thông tin nick, proxy cho đúng trước khi sử dụng.")

def load_accounts(path):
    accounts = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if "|" in line:
                uid, pw = line.split("|", 1)
                accounts.append({"uid": uid, "pass": pw})
    return accounts

def load_proxies(path):
    proxies = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                proxies.append(line)
    return proxies

def load_user_agents(path):
    uas = []
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            uas = [line.strip() for line in f if line.strip()]
    if not uas:
        uas = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/117.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/116.0.0.0 Safari/537.36",
        ]
    return uas

def random_window_size():
    sizes = [(800, 1200), (1024, 768), (1280, 900), (1440, 900)]
    w, h = random.choice(sizes)
    return w, h

def random_language():
    langs = ["en-US", "vi-VN", "fr-FR", "es-ES"]
    return random.choice(langs)

def build_chrome_options(profile_dir, proxy, ua):
    options = uc.ChromeOptions()
    options.add_argument(f'--user-data-dir={profile_dir}')
    options.add_argument(f'--proxy-server={proxy}')
    options.add_argument(f'--user-agent={ua}')
    w, h = random_window_size()
    options.add_argument(f'--window-size={w},{h}')
    options.add_argument(f'--lang={random_language()}')
    options.add_argument('--disable-blink-features=AutomationControlled')
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-gpu')
    return options

def slow_typing(element, text):
    for char in text:
        element.send_keys(char)
        time.sleep(random.uniform(0.09, 0.22))

class ProxyRotator:
    def __init__(self, proxies):
        self.proxies = proxies
        self.lock = threading.Lock()
        self.index = 0
        self.bad_ips = set()

    def get_proxy(self):
        with self.lock:
            while True:
                proxy = self.proxies[self.index % len(self.proxies)]
                self.index += 1
                if proxy not in self.bad_ips:
                    return proxy

    def mark_bad(self, proxy):
        with self.lock:
            self.bad_ips.add(proxy)

class FBMultiLoginGUI:
    def __init__(self, master):
        self.master = master
        master.title("lytrongan v1 - Facebook MultiLogin Tool")

        self.accounts = load_accounts(ACCOUNT_FILE)
        self.proxies = load_proxies(PROXY_FILE)
        self.uas = load_user_agents(UA_FILE)
        self.proxy_rotator = ProxyRotator(self.proxies)
        self.running = False

        # Treeview bảng trạng thái
        self.tree = ttk.Treeview(master, columns=("UID/MAIL", "PASS", "STATUS", "COOKIE"), show="headings")
        self.tree.heading("UID/MAIL", text="UID/MAIL")
        self.tree.heading("PASS", text="PASS")
        self.tree.heading("STATUS", text="LIVE/DIE")
        self.tree.heading("COOKIE", text="COOKIE")
        self.tree.grid(row=0, column=0, columnspan=4, sticky="nsew")

        style = ttk.Style()
        style.map('Treeview', foreground=self.fixed_map('foreground', style),
                  background=self.fixed_map('background', style))
        self.tree.tag_configure('LIVE', foreground='white', background='green')
        self.tree.tag_configure('DIE', foreground='white', background='red')

        self.start_btn = tk.Button(master, text="Bắt đầu", command=self.start)
        self.start_btn.grid(row=1, column=0, pady=10)

        tk.Label(master, text="Luồng:").grid(row=1, column=1)
        self.thread_entry = tk.Entry(master, width=4)
        self.thread_entry.insert(0, str(THREADS))
        self.thread_entry.grid(row=1, column=2)

        self.status_lbl = tk.Label(master, text="LIVE: 0 | DIE: 0 | Đang chạy: 0")
        self.status_lbl.grid(row=1, column=3, padx=10)

        self.rows = []
        for acc in self.accounts:
            idx = self.tree.insert("", tk.END, values=(acc["uid"], acc["pass"], "WAIT", ""), tags=())
            self.rows.append(idx)

        self.live_count = 0
        self.die_count = 0
        self.running_threads = 0

    def fixed_map(self, option, style):
        return [elm for elm in style.map('Treeview', query_opt=option) if
                elm[:2] != ('!disabled', '!selected')]

    def update_status(self):
        self.status_lbl.config(text=f"LIVE: {self.live_count} | DIE: {self.die_count} | Đang chạy: {self.running_threads}")

    def start(self):
        try:
            thread_num = int(self.thread_entry.get())
            assert 1 <= thread_num <= 100
        except:
            thread_num = THREADS
        self.running_threads = 0
        self.live_count = 0
        self.die_count = 0
        self.update_status()
        jobs = []
        for i, acc in enumerate(self.accounts):
            proxy = self.proxy_rotator.get_proxy()
            ua = random.choice(self.uas)
            profile_dir = os.path.join(PROFILE_DIR, acc["uid"].replace("@", "_"))
            os.makedirs(profile_dir, exist_ok=True)
            jobs.append((i, acc["uid"], acc["pass"], proxy, ua, profile_dir))
            self.tree.item(self.rows[i], tags=())
            self.tree.set(self.rows[i], "STATUS", "WAIT")
            self.tree.set(self.rows[i], "COOKIE", "")
        def worker(job):
            idx, uid, pw, proxy, ua, profile_dir = job
            self.running_threads += 1
            self.update_status()
            options = build_chrome_options(profile_dir, proxy, ua)
            status, cookie_str = "DIE", ""
            try:
                driver = uc.Chrome(options=options)
                driver.set_page_load_timeout(60)
                driver.get("https://www.facebook.com/login")
                time.sleep(random.uniform(3,7))
                slow_typing(driver.find_element(By.NAME, "email"), uid)
                time.sleep(random.uniform(0.5,1.2))
                slow_typing(driver.find_element(By.NAME, "pass"), pw)
                time.sleep(random.uniform(0.5,1.2))
                driver.find_element(By.NAME, "login").click()
                time.sleep(random.uniform(5,8))
                cookies = driver.get_cookies()
                if any(c['name'] == 'c_user' for c in cookies):
                    status = "LIVE"
                    cookie_str = "; ".join([f"{c['name']}={c['value']}" for c in cookies])
                    with open("live.txt", "a", encoding="utf-8") as f:
                        f.write(f"{uid}|{pw}|{cookie_str}|{uid}\n")
                else:
                    status = "DIE"
                    if "checkpoint" in driver.page_source or "help" in driver.current_url:
                        self.proxy_rotator.mark_bad(proxy)
                driver.quit()
            except Exception as e:
                status = "DIE"
                self.proxy_rotator.mark_bad(proxy)
            self.running_threads -= 1
            if status == "LIVE":
                self.live_count += 1
                self.tree.item(self.rows[idx], tags=('LIVE',))
            else:
                self.die_count += 1
                self.tree.item(self.rows[idx], tags=('DIE',))
            self.tree.set(self.rows[idx], "STATUS", status)
            self.tree.set(self.rows[idx], "COOKIE", cookie_str[:50] + ("..." if len(cookie_str)>50 else ""))
            self.update_status()
        def thread_manager():
            threads = []
            for job in jobs:
                while threading.active_count() > thread_num:
                    time.sleep(0.2)
                t = threading.Thread(target=worker, args=(job,))
                t.start()
                threads.append(t)
            for t in threads: t.join()
        threading.Thread(target=thread_manager).start()

if __name__ == "__main__":
    if not os.path.exists(PROFILE_DIR):
        os.makedirs(PROFILE_DIR)
    ensure_txt_files()
    root = tk.Tk()
    app = FBMultiLoginGUI(root)
    root.mainloop()