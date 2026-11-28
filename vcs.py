"""Локальная учебная система контроля версий."""
import hashlib, json, re
from datetime import datetime, timezone
from pathlib import Path

META_DIR = ".localvcs"
class VCSError(Exception):
    """Ошибка операции с репозиторием."""

class Repository:
    def __init__(self, root):
        self.root=Path(root).resolve(); self.meta=self.root/META_DIR
        if not self.meta.is_dir(): raise VCSError("В выбранной папке нет репозитория LocalVCS.")
    @classmethod
    def init(cls, root):
        root=Path(root).resolve(); root.mkdir(parents=True,exist_ok=True); meta=root/META_DIR
        if meta.exists(): raise VCSError("Репозиторий уже существует.")
        (meta/"commits").mkdir(parents=True); (meta/"branches").mkdir()
        (meta/"HEAD").write_text("main",encoding="utf-8")
        (meta/"branches"/"main").write_text("",encoding="utf-8")
        (meta/"config.json").write_text(json.dumps({"format":1,"application":"LocalVCS"},indent=2),encoding="utf-8")
        return cls(root)
    def current_branch(self): return (self.meta/"HEAD").read_text(encoding="utf-8").strip()
    def _branch_file(self,name=None):
        name=name or self.current_branch()
        if not name or not re.fullmatch(r"[A-Za-z0-9._-]+",name) or name in {".",".."}:
            raise VCSError("Недопустимое имя ветки.")
        return self.meta/"branches"/name
    def branches(self): return sorted(p.name for p in (self.meta/"branches").iterdir() if p.is_file())
    def head_commit(self,branch=None):
        p=self._branch_file(branch)
        if not p.is_file(): raise VCSError("Ветка не найдена.")
        return p.read_text(encoding="utf-8").strip()
    def _working_files(self):
        return {p.relative_to(self.root).as_posix():p.read_bytes()
                for p in self.root.rglob("*") if p.is_file() and META_DIR not in p.relative_to(self.root).parts}
    def _load(self,cid):
        p=self.meta/"commits"/(cid+".json")
        if not p.is_file(): raise VCSError("Коммит не найден: "+cid)
        return json.loads(p.read_text(encoding="utf-8"))
    def status(self):
        current=self._working_files(); head=self.head_commit()
        old=self._load(head)["hashes"] if head else {}
        hashes={k:hashlib.sha256(v).hexdigest() for k,v in current.items()}
        return {"added":sorted(set(hashes)-set(old)),
                "modified":sorted(k for k in set(hashes)&set(old) if hashes[k]!=old[k]),
                "deleted":sorted(set(old)-set(hashes))}
    def commit(self,message,author="Пользователь"):
        message=message.strip()
        if not message: raise VCSError("Сообщение коммита не должно быть пустым.")
        if not any(self.status().values()): raise VCSError("Нет изменений для сохранения.")
        files=self._working_files()
        hashes={k:hashlib.sha256(v).hexdigest() for k,v in files.items()}
        encoded={k:v.hex() for k,v in files.items()}
        parent=self.head_commit() or None; stamp=datetime.now(timezone.utc).isoformat()
        seed=json.dumps({"timestamp":stamp,"message":message,"hashes":hashes},sort_keys=True)
        cid=hashlib.sha1(seed.encode()).hexdigest()[:10]
        rec={"id":cid,"message":message,"author":author,"timestamp":stamp,"parent":parent,
             "branch":self.current_branch(),"files":encoded,"hashes":hashes}
        (self.meta/"commits"/(cid+".json")).write_text(json.dumps(rec,ensure_ascii=False,indent=2),encoding="utf-8")
        self._branch_file().write_text(cid,encoding="utf-8")
        return cid
    def history(self,branch=None):
        cid=self.head_commit(branch); out=[]; seen=set()
        while cid:
            if cid in seen: raise VCSError("Цикл в истории коммитов.")
            seen.add(cid); rec=self._load(cid); out.append(rec); cid=rec.get("parent") or ""
        return out
    def create_branch(self,name):
        p=self._branch_file(name)
        if p.exists(): raise VCSError("Такая ветка уже существует.")
        p.write_text(self.head_commit(),encoding="utf-8")
    def _apply(self,cid):
        rec=self._load(cid); wanted=set(rec["files"])
        for p in self.root.rglob("*"):
            rel=p.relative_to(self.root).as_posix()
            if p.is_file() and META_DIR not in p.relative_to(self.root).parts and rel not in wanted: p.unlink()
        for rel,data in rec["files"].items():
            dest=(self.root/rel).resolve()
            if self.root not in dest.parents: raise VCSError("Недопустимый путь в снимке.")
            dest.parent.mkdir(parents=True,exist_ok=True); dest.write_bytes(bytes.fromhex(data))
    def checkout(self,name):
        p=self._branch_file(name)
        if not p.is_file(): raise VCSError("Ветка не найдена.")
        if any(self.status().values()): raise VCSError("Сначала сохраните незакоммиченные изменения.")
        cid=p.read_text(encoding="utf-8").strip()
        if cid: self._apply(cid)
        (self.meta/"HEAD").write_text(name,encoding="utf-8")
    def restore(self,cid):
        if any(self.status().values()): raise VCSError("Сначала сохраните незакоммиченные изменения.")
        self._apply(cid)
