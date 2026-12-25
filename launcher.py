import os, subprocess, sys, tkinter as tk
from tkinter import ttk, messagebox

if getattr(sys, "frozen", False):
    FIXDIR = os.path.dirname(os.path.dirname(os.path.abspath(sys.executable)))
else:
    FIXDIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_BACKEND = "pegasus-remover-9000.onrender.com"
GAME_EXE = r"C:\Program Files (x86)\Steam\steamapps\common\BigfootContent\Bigfoot\Binaries\Win64\BIGFOOT-Win64-Shipping.exe"

def write_ini(host):
    with open(os.path.join(FIXDIR, "bigfoot_backend.ini"), "w") as f:
        f.write("[backend]\n")
        f.write(f"server={host}\n")

def launch_game():
    host = host_var.get().strip() or DEFAULT_BACKEND
    write_ini(host)
    injector = os.path.join(FIXDIR, "harness", "injector.exe")
    dll = os.path.join(FIXDIR, "OnlineFix.dll")
    game_dir = os.path.dirname(GAME_EXE)
    if not os.path.exists(injector) or not os.path.exists(dll) or not os.path.exists(GAME_EXE):
        messagebox.showerror("Missing files", "injector.exe / OnlineFix.dll / game exe not found.")
        return
    subprocess.Popen([injector, GAME_EXE, dll, game_dir])
    status.set(f"Launched game -> {host}")

def wake_backend():
    import urllib.request
    host = host_var.get().strip() or DEFAULT_BACKEND
    url = f"https://{host}/health/live"
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            status.set(f"Backend awake: {r.status}")
    except Exception as e:
        status.set(f"Wake failed: {e}")

root = tk.Tk()
root.title("Pegasus Remover 9000 - Launcher")
root.geometry("420x200")

tk.Label(root, text="Backend host:").pack(pady=(10,0))
host_var = tk.StringVar(value=DEFAULT_BACKEND)
ttk.Entry(root, textvariable=host_var, width=40).pack()

status = tk.StringVar(value="Ready")
tk.Label(root, textvariable=status, fg="gray").pack(pady=5)

btns = tk.Frame(root)
btns.pack(pady=10)
ttk.Button(btns, text="Wake Backend", command=wake_backend).grid(row=0, column=0, padx=5)
ttk.Button(btns, text="Launch Game", command=launch_game).grid(row=0, column=1, padx=5)

root.mainloop()
