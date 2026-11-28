"""Локальное учебное хранилище версий файлов (LocalVCS)."""
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

META_DIR = ".localvcs"
BRANCH_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


class VCSError(Exception):
    """Ошибка операции с репозиторием."""


class Repository:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.meta = self.root / META_DIR
        if not self.meta.is_dir():
            raise VCSError("В выбранной папке нет репозитория LocalVCS.")

    @classmethod
    def init(cls, root):
        root = Path(root).resolve()
        root.mkdir(parents=True, exist_ok=True)
        meta = root / META_DIR
        if meta.exists():
            raise VCSError("Репозиторий уже существует.")
        (meta / "commits").mkdir(parents=True)
        (meta / "branches").mkdir()
        (meta / "HEAD").write_text("main", encoding="utf-8")
        (meta / "branches" / "main").write_text("", encoding="utf-8")
        (meta / "config.json").write_text(
            json.dumps({"format": 1, "application": "LocalVCS"}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return cls(root)

    def current_branch(self):
        return (self.meta / "HEAD").read_text(encoding="utf-8").strip()

    def _branch_file(self, name=None):
        name = name or self.current_branch()
        if not BRANCH_RE.fullmatch(name) or name in {".", ".."}:
            raise VCSError("Имя ветки: 1–64 символа A-Z, a-z, 0-9, точка, дефис или подчёркивание.")
        return self.meta / "branches" / name

    def branches(self):
        return sorted(p.name for p in (self.meta / "branches").iterdir() if p.is_file())

    def head_commit(self, branch=None):
        path = self._branch_file(branch)
        if not path.exists():
            raise VCSError("Ветка не найдена.")
        return path.read_text(encoding="utf-8").strip()

    def _files(self):
        result = {}
        for path in self.root.rglob("*"):
            if path.is_file() and META_DIR not in path.relative_to(self.root).parts:
                rel = path.relative_to(self.root).as_posix()
                result[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
        return result

    def _load(self, commit_id):
        path = self.meta / "commits" / (commit_id + ".json")
        if not path.is_file():
            raise VCSError("Коммит не найден: " + commit_id)
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise VCSError("Не удалось прочитать данные коммита.") from exc
        return record

    def status(self):
        current = self._files()
        head = self.head_commit()
        previous = self._load(head)["hashes"] if head else {}
        return {
            "added": sorted(set(current) - set(previous)),
            "modified": sorted(k for k in set(current) & set(previous) if current[k] != previous[k]),
            "deleted": sorted(set(previous) - set(current)),
        }

    def commit(self, message, author="Пользователь"):
        message = message.strip()
        if not message:
            raise VCSError("Сообщение коммита не должно быть пустым.")
        if not any(self.status().values()):
            raise VCSError("Нет изменений для сохранения.")
        contents = {
            p.relative_to(self.root).as_posix(): p.read_bytes().hex()
            for p in self.root.rglob("*")
            if p.is_file() and META_DIR not in p.relative_to(self.root).parts
        }
        parent = self.head_commit() or None
        timestamp = datetime.now(timezone.utc).isoformat()
        digest_source = timestamp + message + json.dumps(contents, sort_keys=True)
        commit_id = hashlib.sha1(digest_source.encode("utf-8")).hexdigest()[:10]
        hashes = {k: hashlib.sha256(bytes.fromhex(v)).hexdigest() for k, v in contents.items()}
        record = {
            "id": commit_id, "message": message, "author": author,
            "timestamp": timestamp, "parent": parent,
            "branch": self.current_branch(), "files": contents, "hashes": hashes,
        }
        target = self.meta / "commits" / (commit_id + ".json")
        target.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        self._branch_file().write_text(commit_id, encoding="utf-8")
        return commit_id

    def history(self, branch=None):
        commit_id = self.head_commit(branch)
        result, seen = [], set()
        while commit_id:
            if commit_id in seen:
                raise VCSError("Обнаружен цикл в истории коммитов.")
            seen.add(commit_id)
            record = self._load(commit_id)
            result.append(record)
            commit_id = record.get("parent") or ""
        return result

    def create_branch(self, name):
        target = self._branch_file(name)
        if target.exists():
            raise VCSError("Такая ветка уже существует.")
        target.write_text(self.head_commit(), encoding="utf-8")

    def _apply(self, commit_id):
        record = self._load(commit_id)
        wanted = set(record["files"])
        # Удаляем только файлы, отсутствующие в выбранном снимке.
        for path in self.root.rglob("*"):
            rel_parts = path.relative_to(self.root).parts
            if path.is_file() and META_DIR not in rel_parts:
                if path.relative_to(self.root).as_posix() not in wanted:
                    path.unlink()
        for relative, encoded in record["files"].items():
            destination = (self.root / relative).resolve()
            if self.root not in destination.parents:
                raise VCSError("В коммите обнаружен недопустимый путь.")
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(bytes.fromhex(encoded))

    def checkout(self, name):
        target = self._branch_file(name)
        if not target.is_file():
            raise VCSError("Ветка не найдена.")
        if any(self.status().values()):
            raise VCSError("Сначала сохраните незакоммиченные изменения.")
        commit_id = target.read_text(encoding="utf-8").strip()
        if commit_id:
            self._apply(commit_id)
        (self.meta / "HEAD").write_text(name, encoding="utf-8")

    def restore(self, commit_id):
        if any(self.status().values()):
            raise VCSError("Сначала сохраните незакоммиченные изменения.")
        self._apply(commit_id)
