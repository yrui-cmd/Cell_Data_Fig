"""Local, read-only template archive. This module never imports or extracts ZIP members."""
from collections import Counter
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import zipfile


# Only a client update may expand this allowlist. No registry value conveys code trust.
_TRUSTED = {
    "a1bcf4e1af15b747a91fb6f7a2bdcde5ecad52c931de7652b0a60dd0f06a7a8c":
        ("2026.12.27", 344037168, 5735, 40),
}
_TOP = "cell_datafigure_Python/"
_MARK = "# ---- Standalone Python export and interactive board ----"
_FIXED = {"manifest.json", "索引.csv", "图型目录.csv", "图库.py", "template_preview.py",
          "requirements.txt", "使用说明.txt"}
_FIELDS = (("代码", "绘图.py"), ("数据表", "数据.csv"), ("预览", "重绘.jpg"))
_CHUNK = 1024 * 1024
_ERRORS = (zipfile.BadZipFile, UnicodeError, csv.Error, OSError, json.JSONDecodeError,
           KeyError, TypeError, OverflowError, NotImplementedError, RuntimeError)


class LibraryError(ValueError):
    pass


def _require(ok, reason):
    if not ok:
        raise LibraryError(reason)


def library_home():
    override = os.environ.get("CDF_LIBRARY_HOME")
    if override:
        return Path(override).expanduser().absolute()
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / "Cell_Data_Fig" / "library"


class _VerifiedMeta(dict):
    """In-process receipt. It cannot grant execution rights, even if forged."""


def verified_metadata(meta):
    """For delivery.py only, immediately after verifying the file against official GET metadata."""
    return _VerifiedMeta(meta)


def _regular(path):
    s = path.lstat()
    _require(stat.S_ISREG(s.st_mode) and not path.is_symlink(), "模板库中存在异常链接或非普通文件。")
    return s


def _hash(stream, dest=None):
    h = hashlib.sha256()
    for block in iter(lambda: stream.read(_CHUNK), b""):
        h.update(block)
        if dest is not None:
            dest.write(block)
    return h.hexdigest()


def _digest(meta):
    _require(isinstance(meta, dict), "缺少官网模板包元数据。")
    digest = meta.get("sha256")
    _require(isinstance(digest, str) and re.fullmatch("[0-9a-f]{64}", digest),
             "模板包 SHA-256 无效。")
    return digest


def _safe_path(name):
    parts = name.split("/")
    return (name.startswith(_TOP) and len(parts) in (2, 4)
            and not re.search(r'[<>:"\\|?*\x00-\x1f]', name)
            and all(p and p not in (".", "..") and not p.endswith((" ", "."))
                    and not re.fullmatch(r"(?:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?", p, re.I)
                    for p in parts))


def _read_csv(data):
    return io.StringIO(data.decode("utf-8-sig"), newline="")


def _snapshot(f):
    s = os.fstat(f.fileno())
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns


class Book:
    """The same descriptor is used for the whole-file digest and all subsequent reads."""

    def __init__(self, path, meta):
        digest = _digest(meta)
        _require(digest in _TRUSTED or isinstance(meta, _VerifiedMeta),
                 "此版本尚未受信任，请更新 Cell_Data_Fig 后再使用。")
        self._digest = digest
        self._fp = None
        self._zip = None
        self.path = Path(path)
        self.info = {}
        self._paths = {}
        try:
            _regular(self.path)
            self._fp = self.path.open("rb")
            self._stamp = _snapshot(self._fp)
            _require(_hash(self._fp) == digest, "模板包摘要不匹配，请重新下载。")
            self._fp.seek(0)
            self._zip = zipfile.ZipFile(self._fp, "r")
            self._index(meta)
            self._stable()
        except LibraryError:
            self.close()
            raise
        except _ERRORS as e:
            self.close()
            raise LibraryError("无法打开完整模板包，请检查文件是否完整。") from e

    def _stable(self):
        _require(self._fp is not None and _snapshot(self._fp) == self._stamp,
                 "模板包已关闭或文件已改变，请重新打开。")

    def _index(self, meta):
        members = self._zip.infolist()
        names = set()
        folded = set()
        total = 0
        for item in members:
            name = item.filename
            _require(item.orig_filename == name and _safe_path(name)
                     and name.casefold() not in folded and not (item.flag_bits & 1)
                     and stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG)
                     and item.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                     and 0 < item.file_size <= 32 * _CHUNK, "模板包路径、格式或成员大小异常。")
            names.add(name)
            folded.add(name.casefold())
            total += item.file_size
        _require(total <= 4096 * _CHUNK, "模板包解压体积过大。")
        _require(self._zip.getinfo(_TOP + "manifest.json").file_size < _CHUNK, "模板清单大小异常。")
        manifest = json.loads(self._zip.read(_TOP + "manifest.json"))
        _require(isinstance(manifest, dict) and manifest.get("product") == "cell-data-fig",
                 "模板包产品标识无效。")
        version = manifest.get("version")
        count = manifest.get("template_count")
        groups = manifest.get("category_count")
        cats = manifest.get("categories")
        _require(isinstance(version, str) and re.fullmatch(r"[0-9.]{1,64}", version)
                 and type(count) is int and count > 0 and type(groups) is int and groups > 0
                 and isinstance(cats, dict) and len(cats) == groups
                 and all(type(v) is int and v > 0 for v in cats.values())
                 and len(names) == count * 3 + len(_FIXED), "模板包清单及目录总数不符。")
        size = self._stamp[2]
        if self._digest in _TRUSTED:
            _require((version, size, count, groups) == _TRUSTED[self._digest],
                     "模板包与内置发布信息不符。")
        self.meta = dict(product="cell-data-fig", version=version, sha256=self._digest,
                         bytes=size, template_count=count, category_count=groups,
                         filename=f"cell-data-fig-{version}.zip", categories=cats)
        for k in ("product", "version", "bytes", "template_count", "category_count", "filename"):
            if k in meta:
                _require(meta[k] == self.meta[k], "模板包与官网登记信息不符。")
            elif self._digest not in _TRUSTED and k != "product":
                raise LibraryError("新版本缺少官网校验信息。")
        expected = {_TOP + x for x in _FIXED}
        by_group = Counter()
        identifiers = set()
        reader = csv.DictReader(_read_csv(self._zip.read(_TOP + "索引.csv")))
        for number, row in enumerate(reader, 1):
            key, group, title = row["编号"], row["大类"], row["图型"]
            _require(key and re.fullmatch(r"[A-Za-z0-9_-]{1,80}", key) and group and title
                     and key.casefold() not in identifiers, "模板编号重复或索引无效。")
            identifiers.add(key.casefold())
            folder = row["代码"].rsplit("/", 1)[0]
            _require(folder.startswith("图件/" + key + "_") and folder.count("/") == 1,
                     "模板与图件目录不匹配。")
            for field, filename in _FIELDS:
                name = folder + "/" + filename
                _require(row[field] == name and _TOP + name in names,
                         "缺少模板、表格或预览，或三者路径不匹配。")
                expected.add(_TOP + name)
            self._paths[key] = _TOP + folder + "/"
            self.info[key] = dict(title=title, group=group, number=number,
                                  source=row["来源"], doi=row["DOI"], notes=row.get("数据说明", ""))
            by_group[group] += 1
        _require(len(self.info) == count and by_group == cats and names == expected,
                 "模板索引、清单分类或包内目录不一致。")
        grouped = list(csv.DictReader(_read_csv(self._zip.read(_TOP + "图型目录.csv"))))
        _require(len(grouped) == groups and {r["大类"]: r["模板数"] for r in grouped}
                 == {k: str(v) for k, v in cats.items()}, "图型目录与包内索引不一致。")

    def _read(self, key, name):
        self._stable()
        if key not in self._paths:
            raise KeyError(key)
        try:
            data = self._zip.read(self._paths[key] + name)
        except _ERRORS as e:
            raise LibraryError("模板文件读取失败，请检查整包。") from e
        self._stable()
        return data

    def source(self, key):
        _require(self._digest in _TRUSTED, "请更新 Cell_Data_Fig 以支持此版本绘图代码。")
        content = self._read(key, "绘图.py").decode("utf-8-sig")
        prefix, marker, _ = content.partition(_MARK)
        _require(marker and prefix.strip(), "缺少模板代码分隔标记。")
        return prefix

    def table(self, key):
        records = [row for row in csv.reader(_read_csv(self._read(key, "数据.csv"))) if row]
        _require(len(records) > 1 and all(len(r) == len(records[0]) for r in records),
                 "模板样表不完整。")
        return records[0], records[1:]

    def preview(self, key):
        data = self._read(key, "重绘.jpg")
        _require(data.startswith(b"\xff\xd8"), "模板预览不是 JPEG。")
        return data

    def close(self):
        if self._zip is not None:
            self._zip.close()
            self._zip = None
        if self._fp is not None:
            self._fp.close()
            self._fp = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


def _publish(home, name, data):
    tmp = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=home, delete=False) as fp:
            tmp = Path(fp.name)
            json.dump(data, fp, ensure_ascii=False, separators=(",", ":"))
            fp.flush()
            os.fsync(fp.fileno())
        os.replace(tmp, home / name)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def register(path, meta):
    """Verify under a private temporary name, then publish immutable ZIP and pointer in order."""
    digest = _digest(meta)
    trusted = digest in _TRUSTED
    _require(trusted or isinstance(meta, _VerifiedMeta), "未知模板摘要，请通过官网更新 Skill。")
    path = Path(path)
    _regular(path)
    home = library_home()
    home.mkdir(parents=True, mode=0o700, exist_ok=True)
    _require(not home.is_symlink(), "请选择独立的模板库目录。")
    dest = home / (digest + ".zip")
    duplicate = dest.exists()
    tmp = None
    try:
        if duplicate:
            with path.open("rb") as f:
                _require(_hash(f) == digest, "待注册文件的摘要不匹配。")
            candidate = dest
        else:
            with path.open("rb") as f, tempfile.NamedTemporaryFile(dir=home, delete=False) as out:
                tmp = Path(out.name)
                _require(_hash(f, out) == digest, "模板包摘要不匹配。")
                out.flush()
                os.fsync(out.fileno())
            candidate = tmp
        with Book(candidate, meta) as book:
            summary = {k: v for k, v in book.meta.items() if k != "categories"}
        if tmp is not None:
            try:
                os.replace(tmp, dest)
            except PermissionError:
                # A simultaneous registration may have already published and opened the same ZIP.
                if not dest.is_file():
                    raise
                with Book(dest, meta):
                    duplicate = True
        _publish(home, "active.json" if trusted else "pending.json", {"sha256":digest})
        return dict(summary, registered=True, duplicate=duplicate, file=str(dest), executable=trusted)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def active():
    """Lookup by digest only. A corrupt or forged pointer cannot override the trusted list."""
    home = library_home()
    pointer = home / "active.json"
    if not pointer.exists():
        return None
    try:
        _require(not home.is_symlink() and _regular(pointer).st_size <= 4096, "本机注册信息异常。")
        record = json.loads(pointer.read_text("utf-8"))
        digest = _digest(record)
        _require(digest in _TRUSTED, "请升级 Cell_Data_Fig，当前不支持该模板版本。")
        return Book(home / (digest + ".zip"), {"sha256":digest})
    except _ERRORS as e:
        raise LibraryError("无法读取注册状态，请用已验证的官网包重新注册。") from e


def status():
    """Read the active catalog and verify its digest locally. No account access."""
    book = active()
    if book is None:
        return {"registered": False, "executable": False}
    with book:
        summary = {k: v for k, v in book.meta.items() if k != "categories"}
        return dict(summary, registered=True, file=str(book.path), executable=True)


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description="本地完整模板包注册与完整性校验。", allow_abbrev=False)
    operations = parser.add_mutually_exclusive_group()
    operations.add_argument("--register", type=Path, metavar="ZIP", help="只接收已知版本的官网模板包")
    operations.add_argument("--status", action="store_true", help="离线检查已注册模板包")
    args = parser.parse_args(argv)
    try:
        if args.register:
            _regular(args.register)
            with args.register.open("rb") as f:
                digest = _hash(f)
            result = register(args.register, {"sha256": digest})
        else:
            result = status()
    except (LibraryError, OSError) as error:
        parser.exit(1, str(error) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
