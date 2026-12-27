"""Optional local installer for a freshly unpacked, trusted Cell_Data_Fig release."""
import argparse
import os
from pathlib import Path
import runpy
import shutil
import sys
import tempfile

NAME = "Cell_Data_Fig"
SOURCE = Path(__file__).resolve().parent


def install(skills):
    base = skills.expanduser().resolve()
    target = base / NAME
    required = ("SKILL.md", "图库.py", "references/欢迎语.md", "scripts/welcome.py",
                "Cell_Data_Fig.json", "模板一览.png", "Cell_Data_Fig.exe", "Cell_Data_Fig.app.zip", "macos.sh", "scripts/mac_files.sha256")
    if not all((SOURCE / name).is_file() for name in required):
        raise SystemExit("安装包不完整，请先完整解压 Cell_Data_Fig.zip。")
    if sys.platform == "darwin":
        import subprocess
        subprocess.run(["/bin/sh", str(SOURCE/"macos.sh"), "--prepare"],check=True,stdout=subprocess.DEVNULL)
    if SOURCE != target:
        if target.exists() or target.is_symlink():
            raise SystemExit("此处已有 Cell_Data_Fig，未覆盖。可在已安装目录运行 python -B -X utf8 图库.py --welcome 查看说明。")
        if base.is_relative_to(SOURCE):
            raise SystemExit("安装位置应在解压目录之外。")
        base.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=base, prefix=".cdf-install-") as staging:
            tmp = Path(staging) / NAME
            ignored = shutil.ignore_patterns(
                "__pycache__", "*.pyc", "*.part", "*.zip", "*.seen", "device-v1.bin", ".env*")
            def selected(directory,names):
                skip = ignored(directory,names)
                if Path(directory) == SOURCE:
                    skip.discard('Cell_Data_Fig.app.zip')
                return skip
            shutil.copytree(SOURCE,tmp,ignore=selected)
            tmp.rename(target)
    show = runpy.run_path(str(target / "scripts" / "welcome.py"))["welcome"]
    return show(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="在本机安装 Cell_Data_Fig 并显示首次使用说明。")
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    parser.add_argument("--skills-dir", type=Path, default=home / "skills",
                        help="Codex 的 skills 父目录，已有同名安装时保留原文件。")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(install(args.skills_dir))
