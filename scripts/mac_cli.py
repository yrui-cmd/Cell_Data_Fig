"""Trusted macOS launch targets run under the application's isolated interpreter."""
from pathlib import Path
import os
import runpy
import sys

def cli():
    scripts=Path(__file__).resolve().parent
    runtime=Path(sys.executable).resolve().parents[1]
    pkgs=runtime/"packages"
    if sys.platform!="darwin" or runtime.parent.name!="runtime" or not pkgs.is_dir():
        raise SystemExit("请通过 /bin/sh macos.sh 使用随包画板。")
    sys.path[:0]=[str(scripts),str(pkgs)]
    plugins=pkgs/"PyQt5/Qt5/plugins"
    os.environ["QT_PLUGIN_PATH"]=str(plugins)
    os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"]=str(plugins/"platforms")
    os.environ.setdefault("SSL_CERT_FILE",str(runtime/"cacert.pem"))
    targets={"--calculate":scripts/"calculations.py","--install":scripts.parent/"install.py","--delivery":scripts/"delivery.py",
             "--library":scripts/"library_store.py","--reference":scripts/"reference.py",
             "--build":scripts/"board.py"}
    path=scripts.parent/"图库.py"
    if len(sys.argv)>1 and sys.argv[1] in targets:
        path=targets[sys.argv.pop(1)]
    if path != scripts/"delivery.py":
        os.environ.pop("XIAOMIAO_API_KEY",None)
    sys.argv[0]=str(path)
    runpy.run_path(str(path),init_globals={"_CDF_EMBEDDED":True},run_name="__main__")

if __name__=="__main__":
    cli()
