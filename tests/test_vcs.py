import tempfile, unittest
from pathlib import Path
from vcs import Repository, VCSError
class RepositoryTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name); self.repo=Repository.init(self.root)
 def tearDown(self): self.tmp.cleanup()
 def test_init(self): self.assertEqual(self.repo.branches(),["main"])
 def test_commit_history(self):
  (self.root/"a.txt").write_text("one"); cid=self.repo.commit("first")
  self.assertEqual(self.repo.history()[0]["id"],cid); self.assertFalse(any(self.repo.status().values()))
 def test_status(self):
  (self.root/"a").write_text("A"); (self.root/"b").write_text("B"); self.repo.commit("base")
  (self.root/"a").write_text("A2"); (self.root/"b").unlink(); (self.root/"c").write_text("C")
  s=self.repo.status(); self.assertEqual(s["modified"],["a"]); self.assertEqual(s["deleted"],["b"]); self.assertEqual(s["added"],["c"])
 def test_branch_checkout(self):
  (self.root/"f").write_text("main"); self.repo.commit("base"); self.repo.create_branch("feature")
  self.repo.checkout("feature"); (self.root/"f").write_text("feature"); self.repo.commit("change")
  self.repo.checkout("main"); self.assertEqual((self.root/"f").read_text(),"main")
 def test_dirty_checkout_blocked(self):
  (self.root/"f").write_text("1"); self.repo.commit("base"); self.repo.create_branch("dev")
  (self.root/"f").write_text("2")
  with self.assertRaises(VCSError): self.repo.checkout("dev")
 def test_restore(self):
  (self.root/"f").write_text("v1"); cid=self.repo.commit("v1")
  (self.root/"f").write_text("v2"); self.repo.commit("v2"); self.repo.restore(cid)
  self.assertEqual((self.root/"f").read_text(),"v1")
 def test_empty_commit_and_bad_branch(self):
  (self.root/"f").write_text("x")
  with self.assertRaises(VCSError): self.repo.commit(" ")
  with self.assertRaises(VCSError): self.repo.create_branch("../oops")
if __name__=="__main__": unittest.main()
