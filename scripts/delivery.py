"""Small, opt-in client for the Cell_Data_Fig template archive. No code installation."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import getpass
import hashlib
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import shutil
import secrets
import subprocess
import tempfile
import sys
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener
import zipfile

API_PATH = "/api/data-figure-templates"
BASE = "https://xiaomiao-ai.com" + API_PATH
KEY_ENV = "XIAOMIAO_API_KEY"
COST = 15
DEFAULT_OUT = Path.home() / "Cell_Data_Fig_packages"
BLOCK = 1024 * 1024
TIMEOUT = 90
ERRORS = {
    400: "请求被拒绝。领取须使用空请求体，续传请使用 --download。",
    401: "请检查小描通用 API Key 是否有效。",
    402: "通用额度不足，未扣费。",
    403: "未通过本机领取资格或签名检查。免费下载不会改为付费领取。",
    416: "续传范围无效，请核对本地临时文件和官网包版本。",
    503: "服务暂不可用，请稍后在本机用原 Key 查询领取资格。",
}

class DeliveryError(Exception):
    """A message suitable for display. Never include credentials or raw server data."""

ClientError = DeliveryError

def device_home():
    if os.name == "nt":
        return Path(os.environ["ProgramData"]) / "Xiaomiao" / "Cell_Data_Fig"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Xiaomiao" / "Cell_Data_Fig"
    return Path.home() / ".local" / "share" / "xiaomiao" / "Cell_Data_Fig"


def windows_protect(data, protect):
    """Windows DPAPI local-machine protection, no prompts and no external key files."""
    import ctypes as ct
    from ctypes import wintypes as wt

    class Blob(ct.Structure):
        _fields_ = [("length", wt.DWORD), ("data", ct.c_void_p)]

    crypt = ct.WinDLL("crypt32", use_last_error=True)
    func = crypt.CryptProtectData if protect else crypt.CryptUnprotectData
    func.argtypes = [
        ct.POINTER(Blob),
        ct.c_void_p,
        ct.c_void_p,
        ct.c_void_p,
        ct.c_void_p,
        wt.DWORD,
        ct.POINTER(Blob),
    ]
    func.restype = wt.BOOL
    raw = ct.create_string_buffer(data)
    source = Blob(len(data), ct.addressof(raw))
    result = Blob()
    if not func(ct.byref(source), None, None, None, None, 5 if protect else 1, ct.byref(result)):
        raise ClientError("设备凭证无法在本机打开，请恢复原设备凭证。未发起领取。")
    try:
        return ct.string_at(result.data, result.length)
    finally:
        free = ct.WinDLL("kernel32").LocalFree
        free.argtypes = [ct.c_void_p]
        free.restype = ct.c_void_p
        free(result.data)


def machine_context():
    # No serial number, UUID, MAC address, machine name or user name is sent.
    if os.name == "nt":
        return b"windows-dpapi-v1"
    if sys.platform == "darwin":
        result = subprocess.check_output(
            ["/usr/sbin/ioreg", "-rd1", "-c", "IOPlatformExpertDevice"], timeout=8
        )
        match = re.search(rb'"IOPlatformUUID"\s*=\s*"([0-9a-fA-F-]+)"', result)
        ident = match.group(1) if match else b""
    else:
        ident = Path("/etc/machine-id").read_bytes().strip()
    if not re.fullmatch(rb"[0-9a-fA-F-]{32,36}", ident):
        raise ClientError("无法识别本机，未发起领取。")
    return ident.lower()


def private_key(api_key, home=None):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    context = machine_context()
    home = home or device_home()
    home.mkdir(parents=True, mode=0o700, exist_ok=True)
    path = home / "device-v1.bin"
    if not path.exists():
        seed = secrets.token_bytes(32)
        data = windows_protect(seed, True) if os.name == "nt" else seed
        # Atomically publish the fully written seed. A simultaneous first launch uses the winner.
        with tempfile.NamedTemporaryFile(dir=home, delete=False) as f:
            tmp = Path(f.name)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        try:
            try:
                os.link(tmp, path)
            except FileExistsError:
                pass
        finally:
            tmp.unlink(missing_ok=True)
    if path.is_symlink() or path.stat().st_size > 4096:
        raise ClientError("设备凭证异常，未发起领取。")
    data = path.read_bytes()
    seed = windows_protect(data, False) if os.name == "nt" else data
    if len(seed) != 32:
        raise ClientError("本机凭证已损坏，请恢复原凭证。")
    key = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=hashlib.sha256(context).digest(),
        info=b"xiaomiao-data-figure-v1\0" + hashlib.sha256(api_key.encode()).digest(),
    ).derive(seed)
    return Ed25519PrivateKey.from_private_bytes(key)


def sign_headers(private, nonce, method, path, headers):
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

    if not re.fullmatch(r"[0-9a-f]{64}", nonce):
        raise ClientError("服务器签名挑战异常，已停止。")
    plain = "\n".join(
        [
            "xiaomiao-data-figure-v1",
            nonce,
            method,
            path,
            headers.get("Range", ""),
            headers.get("If-Range", ""),
        ]
    )
    return {
        "X-Xiaomiao-Device-Key": private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex(),
        "X-Xiaomiao-Challenge": nonce,
        "X-Xiaomiao-Device-Signature": private.sign(plain.encode("ascii")).hex(),
    }


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def _open(request, timeout):
    return build_opener(_NoRedirect()).open(request, timeout=timeout)

def _key(value):
    if not isinstance(value,str) or not re.fullmatch(r"img_live_[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+",value):
        raise DeliveryError("请在本机设置 XIAOMIAO_API_KEY 或用 --prompt-key 输入有效的小描通用 API Key。")
    return value

@contextmanager
def _request(path, key=None, *, method="GET", extra=None):
    # Only this fixed origin and these exact operations may receive credentials.
    if (method,path) not in {("GET",""), ("GET","/challenge"), ("GET","/balance"),
                            ("POST","/claim"), ("GET","/download"), ("HEAD","/download")}:
        raise DeliveryError("接口路径或请求方法无效。")
    binary = path in ("/claim","/download")
    headers = {"Accept": "application/zip" if binary else "application/json",
               "Accept-Encoding":"identity","Cache-Control":"no-cache","User-Agent":"Cell_Data_Fig/1.1"}
    if extra:
        if path != "/download" or not set(extra).issubset({"Range","If-Range"}):
            raise DeliveryError("传输参数无效。")
        headers.update(extra)
    if path:
        headers["Authorization"] = "Bearer " + _key(key)
        if path != "/challenge":
            private = private_key(key)
            ticket = _get_json("/challenge",key)
            nonce = ticket.get("challenge")
            if (ticket.get("device_proof")!="ed25519-v1" or not isinstance(nonce,str)
                    or ticket.get("expires_in",180)!=180):
                raise DeliveryError("官网设备协议不匹配，请稍后更新客户端。未使用旧版接口。")
            headers.update(sign_headers(private,nonce,method,API_PATH+path,headers))
    req = Request(BASE+path, headers=headers, method=method, data=b"" if method=="POST" else None)
    try:
        with _open(req, timeout=TIMEOUT) as response:
            allowed = (200,206) if extra and "Range" in extra else (200,)
            if response.status not in allowed:
                raise DeliveryError(ERRORS.get(response.status, f"官网响应异常，HTTP {response.status}。"))
            yield response
    except HTTPError as exc:
        exc.close()
        msg = ERRORS.get(exc.code, "已拒绝重定向或异常响应。")
        raise DeliveryError(f"HTTP {exc.code}。{msg}") from None
    except (HTTPException,OSError,ValueError) as exc:
        raise DeliveryError(f"传输或本地写入中断（{type(exc).__name__}）。") from None

def _get_json(path="",key=None):
    with _request(path,key) as response:
        buf=response.read(BLOCK+1)
    try:
        result=json.loads(buf) if len(buf)<=BLOCK else None
    except (ValueError,RecursionError):
        result=None
    if not isinstance(result,dict) or result.get("ok",True) is not True:
        raise DeliveryError("官网未返回预期的 JSON 信息。")
    return result

def _count(rec, field):
    n = rec.get(field)
    if type(n) is not int or n < 0:
        raise DeliveryError("官网返回的数值字段缺失或无效。")
    return n

def _metadata(src):
    version = src.get("version")
    digest = src.get("sha256")
    if (src.get("product") != "cell-data-fig" or src.get("service") != "data_figure_templates"
            or not isinstance(version, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}", version)
            or not isinstance(digest, str) or not re.fullmatch("[a-fA-F0-9]{64}", digest)
            or not _count(src, "bytes")):
        raise DeliveryError("包的产品名、版本、大小或 SHA-256 不符合预期。")
    # Derive the filename locally. The server cannot select a directory.
    return {"version": version, "filename": f"cell-data-fig-{version}.zip",
            "sha256": digest.lower(), **{field:_count(src, field) for field in
            ("bytes", "category_count", "template_count", "first_claim_credits")}}

def info():
    src=_get_json()
    ready=(src.get("billing_scope")=="api_key_device" and src.get("device_proof")=="ed25519-v1")
    return dict(_metadata(src),device_protocol_advertised=ready,
                billing_scope="api_key_device" if ready else None,
                device_proof="ed25519-v1" if ready else None)

def balance(key):
    src=_get_json("/balance",key)
    if (src.get("billing_scope")!="api_key_device" or src.get("first_claim_credits")!=COST
        or src.get("device_proof","ed25519-v1")!="ed25519-v1"
        or type(src.get("claimed")) is not bool or type(src.get("can_claim")) is not bool):
        raise DeliveryError("官网没有确认按 Key 和设备计费的新版协议，已停止。")
    meta=_metadata(src)
    if src.get("filename") != meta["filename"]:
        raise DeliveryError("模板包文件名与版本不一致。")
    return dict(meta,claimed=src["claimed"],can_claim=src["can_claim"],
                binding_pending=src.get("binding_pending") is True,
                required_credits=_count(src,"required_credits"),
                available_credits=_count(src,"available_credits"),
                billing_scope="api_key_device")

def status():
    return {"state":"configured","provider":"小描","claim_endpoint":BASE+"/claim",
            "credential_env":KEY_ENV,"network_used":False,"auto_install":False,"auto_register":True,
            "device_proof":"ed25519-v1","billing_scope":"api_key_device",
            "first_claim_credits":COST,"default_directory":str(DEFAULT_OUT)}

def head(key):
    state=balance(key)
    if not state["claimed"]:
        raise DeliveryError("此 Key 在本机尚未领取。")
    with _request("/download",key,method="HEAD") as r:
        if (r.headers.get("X-Content-SHA256")!=state["sha256"]
                or _read_header(r,"Content-Length")!=state["bytes"]
                or _read_header(r,"X-Xiaomiao-Charged")!=0):
            raise DeliveryError("下载信息与本机资格查询结果不一致。")
    return dict(state,charged=0)

def _verify(file, meta):
    if file.stat().st_size != meta["bytes"]:
        raise DeliveryError("文件尚未接收完整，请在同一台电脑用原 Key 执行 --download 续传。")
    h = hashlib.sha256()
    with file.open("rb") as stream:
        for chunk in iter(lambda:stream.read(BLOCK), b""):
            h.update(chunk)
    if h.hexdigest() != meta["sha256"] or not zipfile.is_zipfile(file):
        raise DeliveryError("文件 SHA-256 或 ZIP 格式不符，未通过校验。请隔离该文件后用原 Key 免费重下。")

    try:
        with zipfile.ZipFile(file) as archive:
            manifest = archive.getinfo("cell_datafigure_Python/manifest.json")
            if manifest.file_size>BLOCK:
                raise DeliveryError("ZIP 清单大小异常。")
            data=json.loads(archive.read(manifest))
            if not isinstance(data,dict) or any(data.get(k)!=meta[k] for k in
                    ("version","template_count","category_count")) or data.get("product")!="cell-data-fig":
                raise DeliveryError("ZIP 清单与官网登记不符。")
            if archive.testzip() is not None:
                raise DeliveryError("ZIP 内部校验失败。")
    except (KeyError,zipfile.BadZipFile,ValueError,RuntimeError,NotImplementedError):
        raise DeliveryError("ZIP 结构或清单无效，未安装。") from None

def _read_header(response, name):
    value = response.headers.get(name)
    if value is None:
        return None
    if not re.fullmatch("[0-9]{1,18}", str(value)):
        raise DeliveryError("文件响应头格式异常。")
    return int(value)

def _stream(response, part, offset, meta):
    total = meta["bytes"]
    sha = response.headers.get("X-Content-SHA256")
    if not sha or sha.lower() != meta["sha256"]:
        raise DeliveryError("响应与公开包的校验值不同，请检查版本。")
    if response.status == 206:
        if response.headers.get("ETag") != '"'+meta["sha256"]+'"':
            raise DeliveryError("续传文件版本不一致。")
        if response.headers.get("Content-Range") != f"bytes {offset}-{total-1}/{total}":
            raise DeliveryError("续传范围与本地文件不符。")
    else:
        offset = 0
    length = _read_header(response, "Content-Length")
    if length is not None and length != total - offset:
        raise DeliveryError("响应长度与官网公布的包大小不一致。")
    media = response.headers.get("Content-Type","").split(";")[0].strip().lower()
    if media != "application/zip":
        raise DeliveryError("接口未返回 ZIP 文件。")
    with part.open("ab" if offset else "wb") as f:
        if f.tell() != offset:
            raise DeliveryError("本地部分文件已变化，请检查后续传。")
        while True:
            chunk = response.read(BLOCK)
            if not chunk:
                break
            if f.tell()+len(chunk)>total:
                raise DeliveryError("文件超出官网公布的大小，传输已停止。")
            f.write(chunk)

def _directory(out):
    folder = Path(out).expanduser().resolve()
    root = Path(__file__).resolve().parent
    if root.name == "scripts":root = root.parent
    if (folder.is_relative_to(root) or any(
            (p/"SKILL.md").exists() or (p/"Cell_Data_Fig.json").exists()
            or ((p/"索引.csv").exists() and (p/"图件").is_dir())
            for p in (folder,*folder.parents))):
        raise DeliveryError("请指定独立于 Skill 与模板库的接收目录。")
    folder.mkdir(parents=True, exist_ok=True)
    return folder

def _catalog(result,meta):
    # Publication always follows successful validation of the complete ZIP.
    try:
        import library_store
        entry=library_store.register(Path(result["file"]),library_store.verified_metadata(meta))
    except (ImportError,ValueError,OSError,zipfile.BadZipFile) as exc:
        result.update(registered=False,registration_error="已保存并核验 ZIP，但入库没有完成。请检查独立目录并从本地包重新登记，不要重复付费。"+str(exc))
        return result
    result.update(registered=entry["executable"],library=entry)
    if not entry["executable"]:
        result["registration_error"]="新版包已验证并保存，当前客户端尚未支持此版代码。请更新 Skill。"
    return result

def transfer(out, key, *, claim=False, confirm=None):
    """An unconfirmed call cannot POST. Free download never falls back to claim."""
    key = _key(key)
    folder = _directory(out)
    state = balance(key)
    meta = {k:state[k] for k in ("version","filename","bytes","category_count","template_count",
                                 "first_claim_credits","sha256")}
    if not state["claimed"]:
        if not claim:
            raise DeliveryError("当前 Key 在本机尚未领取，未扣费。")
        if not state["can_claim"]:
            raise DeliveryError("此 Key 在本机首次领取资格或可用额度不足，未发起领取。")
        expected=0 if state["binding_pending"] else COST
        if confirm!=COST or state["required_credits"]!=expected:
            raise DeliveryError("未确认本机首次领取 15 个额度或官网价格已变，未发起领取。")
        if state["available_credits"]<expected:
            raise DeliveryError("可用通用额度不足 15，未发起领取。")
    target = folder / meta["filename"]
    part = folder / (target.name+"."+meta["sha256"][:16]+".part")
    for path in (target,part):
        if path.is_symlink() or (path.exists() and (not path.is_file() or path.stat().st_nlink!=1)):
            raise DeliveryError("接收路径不是独立普通文件。")
    result = {"file":str(target), **meta, "installed":False, "charged":0, "verified":True}
    if target.exists():
        if not state["claimed"]:
            raise DeliveryError("已有同名包但本机未领取，请指定独立目录。未扣费。")
        _verify(target,meta)
        return _catalog(dict(result,mode="cached"),meta)
    offset = part.stat().st_size if part.exists() else 0
    if offset and not state["claimed"]:
        raise DeliveryError("已有部分下载，请在原电脑用原 Key 免费续传，未发起领取。")
    if offset >= meta["bytes"]:
        _verify(part,meta)
        part.rename(target)
        return _catalog(dict(result,mode="recovered"),meta)
    route = "/download" if state["claimed"] else "/claim"
    method = "GET" if state["claimed"] else "POST"
    extra = {"Range":f"bytes={offset}-","If-Range":'"'+meta["sha256"]+'"'} if offset else {}
    if shutil.disk_usage(folder).free < meta["bytes"] - offset:
        raise DeliveryError("接收目录磁盘空间不足。")
    # Preflight local write access before any potentially billable request.
    with part.open("ab"):
        pass
    result.update(mode=route[1:], charged=None)
    try:
        with _request(route,key,method=method,extra=extra) as response:
            result["charged"] = _read_header(response, "X-Xiaomiao-Charged")
            result["available_credits"] = _read_header(response, "X-Xiaomiao-Available-Credits")
            if (result["charged"] not in ((0,) if route=="/download" else (0,COST))
                    or result["available_credits"] is None):
                raise DeliveryError("官网未返回预期的计费信息。")
            _stream(response,part,offset,meta)
        _verify(part,meta)
        if target.exists():
            raise DeliveryError("目标文件已存在，请检查并保留原文件。")
        part.rename(target)
    except (DeliveryError,OSError) as exc:
        reason = str(exc) if isinstance(exc,DeliveryError) else "本地文件操作未完成。"
        if route == "/claim" and not reason.startswith(("HTTP 402。","HTTP 401。","HTTP 400。")):
            value = result["charged"]
            note = "扣费状态待核实" if value is None else f"响应头显示本次扣除 {value} 额度"
            reason += f" {note}。请先在同一台电脑用原 Key 查询 --balance，已领取时仅用 --download。"
        raise DeliveryError(reason) from None
    return _catalog(result,meta)

def main(argv=None):
    parser = argparse.ArgumentParser(description="小描通用 API · 数据图模板包",allow_abbrev=False)
    group = parser.add_mutually_exclusive_group()
    for action,help_text in (("status","本地配置，不联网"),("info","免费查询官网模板包元数据"),
            ("balance","免费查询当前 Key 在这台电脑的资格和余额"),("head","免费核对已领取包的大小和摘要"),("download","已领取用户免费下载或续传"),
            ("claim","同一 Key 在每台电脑首次领取各扣 15，原机已领取则免费下载")):
        group.add_argument("--"+action, dest="mode", action="store_const", const=action, help=help_text)
    parser.add_argument("--confirm-credits",type=int,help="仅用于明确确认首次领取的 15 个通用额度")
    parser.add_argument("--out",type=Path,default=DEFAULT_OUT,help="独立的模板包目录")
    inp=parser.add_mutually_exclusive_group()
    inp.add_argument("--stdin-key",action="store_true",help="仅供本机密钥管理器通过受保护的管道传入")
    inp.add_argument("--prompt-key",action="store_true",help="在本机交互式终端隐藏输入通用 Key")
    args=parser.parse_args(argv)
    if args.confirm_credits is not None and args.mode!="claim":
        raise DeliveryError("--confirm-credits 只能与 --claim 一起使用。")
    if args.mode in (None,"status"):
        value=status()
    elif args.mode=="info":
        value=info()
    else:
        if args.stdin_key:
            if sys.stdin.isatty():
                raise DeliveryError("交互式终端请使用 --prompt-key 隐藏输入。")
            raw=sys.stdin.readline().strip()
        elif args.prompt_key:
            if not sys.stdin.isatty():
                raise DeliveryError("请在本机交互式终端中使用 --prompt-key。")
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter("error",getpass.GetPassWarning)
                try:
                    raw=getpass.getpass("小描通用 API Key（隐藏输入）").strip()
                except getpass.GetPassWarning:
                    raise DeliveryError("当前终端无法隐藏输入，已停止。") from None
        else:
            raw=os.environ.get(KEY_ENV)
        key=_key(raw)
        value=balance(key) if args.mode=="balance" else head(key) if args.mode=="head" else transfer(
            args.out,key,claim=args.mode=="claim",confirm=args.confirm_credits)
    print(json.dumps(value,ensure_ascii=False,indent=2))

if __name__ == "__main__":
    try:
        main()
    except DeliveryError as exc:
        raise SystemExit(str(exc)) from None
    except ImportError:
        raise SystemExit("请先安装 requirements.txt 中的 cryptography>=41。") from None
    except (KeyboardInterrupt,EOFError,OSError,KeyError,subprocess.SubprocessError):
        raise SystemExit("操作中断。若已发起领取，请在同一台电脑用原 Key 查询资格并免费续传。") from None
