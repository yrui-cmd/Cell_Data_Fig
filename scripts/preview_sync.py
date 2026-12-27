"""Local coordination for a single gallery preview. Only filters and IDs cross this channel."""
from pathlib import Path
import json
import os
import tempfile
import time
import secrets


def directory():
    from library_store import library_home
    home = library_home()
    folder = home / "chooser-v1" if os.getenv("CDF_LIBRARY_HOME") else home.parent / "chooser-v1"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError("无法使用本地预览目录。")
    return folder


def _put(path, record):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        json.dump(record, f, ensure_ascii=False, separators=(",", ":"))
    try:
        for retry in range(4):
            try:
                os.replace(temp, path)
                return
            except PermissionError:
                if retry == 3:
                    raise
                time.sleep(.025)
    finally:
        temp.unlink(missing_ok=True)


def _get(path):
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 8192:
            return {}
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def pending(home, seen):
    data = _get(home/"view.json")
    token = data.get("request")
    if not isinstance(token,str) or len(token)!=32 or token==seen:
        return None
    if data.get("mode")=="dismiss":
        return data
    if (data.get("mode")!="show" or not isinstance(data.get("query"),str)
            or len(data["query"])>512 or not isinstance(data.get("ids"),list)
            or not 1<=len(data["ids"])<=9
            or not all(isinstance(k,str) and 1<=len(k)<=80 for k in data["ids"])
            or not isinstance(data.get("page"),int) or not 1<=data["page"]<=100000
            or not isinstance(data.get("builtin"),bool)):
        return None
    return data


def received(home, request, page, total, ids):
    _put(home/"shown.json",dict(request=request, pid=os.getpid(),page=page,total=total,ids=ids))


def display(executable, result, query, pick, builtin):
    """Request a view. An existing chooser gets the first chance to acknowledge it."""
    import launch
    home=directory()
    token=secrets.token_hex(16)
    ids=[entry["id"] for entry in result["choices"]]
    page=result.get("page",1)
    total=result.get("total",len(ids))
    if not ids or len(query)>512:
        raise ValueError("查询内容无法在选样窗口显示。")
    # Numeric shortcuts and aliases for individual starters resolve to the real canonical ID.
    if pick or (builtin and len(ids)==1):
        query=ids[0]
    _put(home/"view.json",dict(mode="show",request=token,query=query,
                               page=page,builtin=builtin,ids=ids))
    def check(timeout):
        stop=time.monotonic()+timeout
        while time.monotonic()<stop:
            ack=_get(home/"shown.json")
            if ack.get("request")==token:
                if (ack.get("ids")!=ids or ack.get("page")!=page or ack.get("total")!=total):
                    raise ValueError("窗口与当前预览编号不一致，请检查本机模板库版本。")
                return ack.get("pid")
            if _get(home/"view.json").get("request") not in (None,token):
                raise ValueError("已切换到更新的模板预览。")
            time.sleep(.045)
        return None
    pid=check(1.5) if (home/"chooser.lock").exists() else None
    reused=bool(pid)
    if not pid:
        try:
            launch.start([executable,"--preview"])
        except ValueError:
            pid=check(.5)
            if not pid:
                raise
        pid=pid or check(12)
    if not pid:
        raise ValueError("尚未收到选样窗口的显示确认，请检查系统启动提示。")
    return dict(mode="chooser",shown=True,app=str(executable),pid=pid,reused=reused,
                page=page,total=total,ids=ids)


def dismiss():
    """Only the managed preview dialog listens. An open data editor never consumes messages."""
    try:
        home=directory()
        if (home/"chooser.lock").exists():
            _put(home/"view.json", dict(mode="dismiss",request=secrets.token_hex(16)))
    except (OSError, ValueError):
        pass
