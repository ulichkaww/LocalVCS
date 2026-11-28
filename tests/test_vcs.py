import tempfile
import unittest
from pathlib import Path
from vcs import Repository, VCSError


class RepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.repo = Repository.init(self.root)

    def tearDown(self):
        self.temp.cleanup()

    def test_initial_branch(self):
        self.assertEqual(self.repo.current_branch(), "main")
        self.assertEqual(self.repo.branches(), ["main"])

    def test_commit_and_history(self):
        (self.root / "note.txt").write_text("first", encoding="utf-8")
        commit_id = self.repo.commit("Первый снимок")
        self.assertEqual(self.repo.history()[0]["id"], commit_id)
        self.assertFalse(any(self.repo.status().values()))

    def test_modified_file_detected(self):
        file = self.root / "note.txt"
        file.write_text("first", encoding="utf-8")
        self.repo.commit("Добавлен файл")
        file.write_text("second", encoding="utf-8")
        self.assertEqual(self.repo.status()["modified"], ["note.txt"])

    def test_added_and_deleted_detected(self):
        file = self.root / "old.txt"
        file.write_text("x", encoding="utf-8")
        self.repo.commit("Начальный файл")
        file.unlink()
        (self.root / "new.txt").write_text("y", encoding="utf-8")
        self.assertEqual(self.repo.status()["added"], ["new.txt"])
        self.assertEqual(self.repo.status()["deleted"], ["old.txt"])

    def test_branch_checkout_restores_snapshot(self):
        file = self.root / "note.txt"
        file.write_text("main", encoding="utf-8")
        self.repo.commit("Базовый снимок")
        self.repo.create_branch("feature")
        self.repo.checkout("feature")
        file.write_text("feature", encoding="utf-8")
        self.repo.commit("Изменение в feature")
        self.repo.checkout("main")
        self.assertEqual(file.read_text(encoding="utf-8"), "main")

    def test_checkout_refuses_uncommitted_changes(self):
        (self.root / "a.txt").write_text("base", encoding="utf-8")
        self.repo.commit("base")
        self.repo.create_branch("other")
        (self.root / "a.txt").write_text("dirty", encoding="utf-8")
        with self.assertRaises(VCSError):
            self.repo.checkout("other")

    def test_empty_commit_message_rejected(self):
        (self.root / "a.txt").write_text("x", encoding="utf-8")
        with self.assertRaises(VCSError):
            self.repo.commit("  ")

    def test_empty_commit_rejected(self):
        with self.assertRaises(VCSError):
            self.repo.commit("nothing changed")

    def test_invalid_branch_name_rejected(self):
        with self.assertRaises(VCSError):
            self.repo.create_branch("../outside")


if __name__ == "__main__":
    unittest.main()
