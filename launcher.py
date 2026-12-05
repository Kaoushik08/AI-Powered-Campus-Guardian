"""Windows desktop entry point. Paths are passed directly as arguments."""
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path
from tkinter import Tk, filedialog

def browser_when_ready(process):
    for _ in range(100):
        if process.poll() is not None:
            return
        try:
            with urllib.request.urlopen("http://127.0.0.1:5000/api/status",timeout=.3):
                webbrowser.open("http://127.0.0.1:5000/")
                return
        except OSError:
            time.sleep(.15)

def main():
    print("Campus Guardian\n1  Camera\n2  Recorded video\n3  Scripted review replay")
    choice=input("Choose 1, 2 or 3: ").strip()
    if choice=="1":
        index=input("Camera number [0]: ").strip() or "0"
        args=["--camera",index]
    elif choice=="2":
        root=Tk()
        root.withdraw()
        path=filedialog.askopenfilename(title="Open campus video",filetypes=[
            ("Video","*.mp4 *.avi *.mov *.mkv *.m4v"),("All files","*.*")])
        root.destroy()
        if not path:
            return 0
        args=["--video",path]
    elif choice=="3":
        args=["--demo"]
    else:
        print("Choose 1, 2 or 3 when opening the launcher.")
        return 1
    process=subprocess.Popen([sys.executable,"app.py",*args],cwd=Path(__file__).resolve().parent)
    threading.Thread(target=browser_when_ready,args=(process,),daemon=True).start()
    try:
        return process.wait()
    except KeyboardInterrupt:
        process.terminate()
        return process.wait()

if __name__=="__main__":
    sys.exit(main())
