"""Read the embedded starters and, if present, the verified local official package."""
import csv, hashlib, json, io, zipfile

class Catalog:
    def __init__(self,file):
        self.z = zipfile.ZipFile(file)
        self.info = json.loads(self.z.read("index.json"))
        self.embedded = tuple(self.info)
        self.external = None
        self.issue = None
        self.refresh()
    def refresh(self):
        if self.external is not None or len(self.embedded)!=8 or self.issue:
            return False
        try:
            from library_store import active
            self.external = active()
            if self.external is not None:
                for key,item in self.external.info.items():
                    self.info.setdefault(key,item)
                return True
        except (ImportError,OSError,ValueError,zipfile.BadZipFile) as exc:
            self.issue=str(exc)
        return False
    def verified_external(self,key):
        return key not in self.embedded and self.external is not None and key in self.external.info
    def source(self,key):
        if self.verified_external(key):
            return self.external.source(key)
        entry = self.info[key]
        raw = self.z.read(key+".py")
        if hashlib.sha256(raw).hexdigest()!=entry["sha256"]:
            raise ValueError("内置模板校验失败。")
        return raw.decode("utf8")
    def table(self,key):
        if self.verified_external(key):
            return self.external.table(key)
        self.info[key]
        data = list(csv.reader(io.StringIO(self.z.read(key+".csv").decode("utf-8-sig"))))
        return data[0],data[1:]
    def __enter__(self):return self
    def __exit__(self,*args):
        self.z.close()
        if self.external is not None:self.external.close()
