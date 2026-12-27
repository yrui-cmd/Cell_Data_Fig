"""Run the verified native board without blocking the Codex conversation."""
from pathlib import Path
import hashlib
import os
import subprocess
import sys

EXE_DIGEST = "c862a760cb579df2081a90734683f48592aa6a2ab6653ade137f678930ec3689"

def binary(root):
    if sys.platform == "darwin":
        check = subprocess.run(["/bin/sh",str(Path(root)/"macos.sh"),"--prepare"],
            capture_output=True,text=True,encoding="utf-8",timeout=240)
        if check.returncode:
            raise ValueError(check.stderr.strip() or "请从完整 Skill 包恢复 Mac 画板。")
        app = Path(check.stdout.strip())
        if (not app.is_absolute() or app.name != "Cell_Data_Fig.app" or app.is_symlink()
                or not (app/"Contents/MacOS/Cell_Data_Fig").is_file()):
            raise ValueError("Mac 画板未就绪。")
        return app
    app = Path(root) / "Cell_Data_Fig.exe"
    if app.is_symlink() or not app.is_file() or app.resolve().parent != Path(root).resolve():
        raise ValueError("随包画板缺失。请从同版安装包恢复 Cell_Data_Fig.exe。")
    h = hashlib.sha256()
    with app.open("rb") as f:
        for data in iter(lambda:f.read(1024*1024), b""):
            h.update(data)
    if h.hexdigest() != EXE_DIGEST:
        raise ValueError("内置画板和模板不属于同一版本，已停止启动。请恢复随包 EXE。")
    return app.resolve()

def start(command):
    opts = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, close_fds=True)
    if sys.platform == "win32":
        opts["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS
    else:
        opts["start_new_session"] = True
    # The board runs offline. It does not need the account key or the caller's Qt plugin paths.
    env = dict(os.environ)
    for name in ("XIAOMIAO_API_KEY", "QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH",
                 "PYTHONHOME", "PYTHONPATH", "_MEIPASS2"):
        env.pop(name, None)
    if Path(command[0]).suffix.lower() == ".exe" and Path(command[0]).name.lower() != "python.exe":
        env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    if sys.platform=="darwin" and Path(command[0]).suffix==".app":
        argv=["/usr/bin/open","-n",str(command[0])]
        if len(command)>1:
            argv.extend(["--args",*map(str,command[1:])])
        status=subprocess.run(argv,env=env,timeout=30,capture_output=True)
        if status.returncode:
            raise ValueError("Mac 未能打开画板。请核对应用完整性和系统提示。"+status.stderr.decode("utf-8","replace")[-240:])
        # LaunchServices returns the opener status, not the app PID.
        return None
    proc = subprocess.Popen([str(i) for i in command],env=env,**opts)
    try:
        rc = proc.wait(timeout=0.3)
    except subprocess.TimeoutExpired:
        return proc.pid
    raise ValueError(f"画板启动后立即退出，退出码 {rc}。请检查安装包和图形环境。")
