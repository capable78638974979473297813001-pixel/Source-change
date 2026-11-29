import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import support
from seal_state import sync
from state_push import LAST_FILES, pending_changes, plan_batches, save

SCRIPTS = support.ROOT / "scripts"
KEY = bytes.fromhex("11" * 32)


def run(*args, cwd=None, env=None, check=True):
    return subprocess.run(args, cwd=cwd, env=env, check=check, capture_output=True, text=True)


def git(repo, *args):
    return run("git", "-C", str(repo), "-c", "commit.gpgsign=false", *args).stdout


class PlanTests(unittest.TestCase):
    def test_objects_are_batched_and_the_index_goes_last_with_deletions(self):
        changes = [(f"snapshots/objects/{n:02d}/x{n}.gz", False) for n in range(10)]
        changes += [("snapshots/index.json", False), ("latest.md", False), ("snapshots/objects/zz/old.gz", True)]
        batches = plan_batches(changes, {}, max_files=4)
        self.assertEqual([len(batch) for batch in batches], [4, 4, 2, 3])
        self.assertEqual(set(batches[-1]), {"snapshots/index.json", "latest.md", "snapshots/objects/zz/old.gz"})
        self.assertTrue(all(path not in LAST_FILES for batch in batches[:-1] for path in batch))

    def test_batches_respect_the_byte_budget(self):
        changes = [(f"snapshots/objects/a/{n}.gz", False) for n in range(5)]
        sizes = {path: 10 for path, _ in changes}
        batches = plan_batches(changes, sizes, max_bytes=25)
        self.assertEqual([len(batch) for batch in batches], [2, 2, 1])

    def test_nothing_to_do_makes_no_batches(self):
        self.assertEqual(plan_batches([], {}), [])


class GitFixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.remote = self.root / "origin.git"
        run("git", "init", "-q", "--bare", "-b", "watch-public-starter", str(self.remote))
        self.work = self.root / "work"
        run("git", "init", "-q", "-b", "watch-public-starter", str(self.work))
        git(self.work, "config", "user.email", "bot@example.com")
        git(self.work, "config", "user.name", "bot")
        git(self.work, "remote", "add", "origin", str(self.remote))

    def populate(self, objects=12, index="v1"):
        for number in range(objects):
            path = self.work / "snapshots" / "objects" / f"{number:02d}" / f"{number}.gz"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(os.urandom(64))
        (self.work / "snapshots" / "index.json").write_text(index)
        (self.work / "latest.md").write_text("report")
        (self.work / "latest.json").write_text("{}")

    def remote_commits(self):
        return git(self.remote, "log", "--format=%s", "watch-public-starter").splitlines()


class PushTests(GitFixture):
    def test_pending_changes_cover_new_modified_and_deleted_files(self):
        self.populate(2)
        git(self.work, "add", "-A")
        git(self.work, "commit", "-q", "-m", "base")
        (self.work / "latest.md").write_text("changed")
        (self.work / "snapshots/objects/00/0.gz").unlink()
        (self.work / "new file.txt").write_text("x")
        changes = dict(pending_changes(self.work))
        self.assertEqual(changes, {"latest.md": False, "snapshots/objects/00/0.gz": True, "new file.txt": False})

    def test_a_large_history_is_pushed_in_batches_with_the_index_last(self):
        self.populate(12)
        batches = save(self.work, "watch-public-starter", "Source captures", max_files=5)
        self.assertEqual(batches, 4)
        commits = self.remote_commits()
        self.assertEqual(len(commits), 4)
        self.assertEqual(commits[0], "Source captures (4/4)")
        last_files = git(self.remote, "show", "--name-only", "--format=", "watch-public-starter").split()
        self.assertEqual(set(last_files), {"snapshots/index.json", "latest.md", "latest.json"})

    def test_a_flaky_remote_is_retried_until_it_accepts_the_push(self):
        hook = self.remote / "hooks" / "pre-receive"
        counter = self.root / "attempts"
        hook.write_text(f"#!/bin/sh\nn=$(cat {counter} 2>/dev/null || echo 0)\nn=$((n+1))\necho $n > {counter}\n"
                        f"if [ $n -le 2 ]; then echo 'HTTP 500' >&2; exit 1; fi\nexit 0\n")
        hook.chmod(hook.stat().st_mode | stat.S_IEXEC)
        self.populate(3)
        sleeps = []
        save(self.work, "watch-public-starter", "Source captures", sleep=sleeps.append, retries=5)
        self.assertEqual(len(sleeps), 2)
        self.assertEqual(self.remote_commits(), ["Source captures (2/2)", "Source captures (1/2)"])

    def test_persistent_failure_raises_after_the_last_attempt(self):
        hook = self.remote / "hooks" / "pre-receive"
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(hook.stat().st_mode | stat.S_IEXEC)
        self.populate(1)
        sleeps = []
        with self.assertRaises(subprocess.CalledProcessError):
            save(self.work, "watch-public-starter", "Source captures", sleep=sleeps.append, retries=3)
        self.assertEqual(len(sleeps), 2)

    def test_an_unchanged_history_pushes_nothing(self):
        self.populate(2)
        save(self.work, "watch-public-starter", "first")
        self.assertEqual(save(self.work, "watch-public-starter", "second"), 0)
        self.assertEqual(self.remote_commits(), ["first (2/2)", "first (1/2)"])

    def test_later_runs_push_only_what_changed_and_remove_stale_objects(self):
        self.populate(4)
        save(self.work, "watch-public-starter", "first")
        (self.work / "snapshots/objects/00/0.gz").unlink()
        (self.work / "snapshots/objects/09").mkdir(parents=True)
        (self.work / "snapshots/objects/09/9.gz").write_bytes(b"new")
        (self.work / "snapshots/index.json").write_text("v2")
        save(self.work, "watch-public-starter", "second", max_files=10)
        tree = git(self.remote, "ls-tree", "-r", "--name-only", "watch-public-starter").split()
        self.assertIn("snapshots/objects/09/9.gz", tree)
        self.assertNotIn("snapshots/objects/00/0.gz", tree)
        self.assertEqual(git(self.remote, "show", "watch-public-starter:snapshots/index.json"), "v2")


class SealTests(unittest.TestCase):
    def test_round_trip_unchanged_files_keep_their_ciphertext_and_removals_propagate(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            plain, sealed, opened = root / "plain", root / "sealed", root / "opened"
            (plain / "objects").mkdir(parents=True)
            (plain / "objects" / "a.gz").write_bytes(b"alpha")
            (plain / "index.json").write_bytes(b"{}")
            sync(plain, sealed, "seal", KEY)
            first = (sealed / "objects" / "a.gz").read_bytes()
            self.assertNotIn(b"alpha", first)
            sync(plain, sealed, "seal", KEY)
            self.assertEqual((sealed / "objects" / "a.gz").read_bytes(), first)
            (plain / "objects" / "a.gz").unlink()
            sync(plain, sealed, "seal", KEY)
            self.assertFalse((sealed / "objects" / "a.gz").exists())
            sync(opened, sealed, "open", KEY)
            self.assertEqual((opened / "index.json").read_bytes(), b"{}")

    def test_wrong_key_fails_with_a_clear_message_and_exit_code(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "plain").mkdir()
            (root / "plain" / "x").write_bytes(b"data")
            good = {**os.environ, "WATCH_STATE_KEY": KEY.hex()}
            bad = {**os.environ, "WATCH_STATE_KEY": ("22" * 32)}
            script = str(SCRIPTS / "seal_state.py")
            run(sys.executable, script, "seal", str(root / "plain"), str(root / "sealed"), env=good)
            result = run(sys.executable, script, "open", str(root / "out"), str(root / "sealed"), env=bad, check=False)
            self.assertEqual(result.returncode, 3)
            self.assertIn("WATCH_STATE_KEY differs", result.stderr)
            short = run(sys.executable, script, "seal", str(root / "plain"), str(root / "sealed"),
                        env={**os.environ, "WATCH_STATE_KEY": "abcd"}, check=False)
            self.assertNotEqual(short.returncode, 0)


class StateScriptTests(GitFixture):
    """Runs scripts/state.sh against a local bare repository standing in for GitHub."""

    def environment(self, branch, **extra):
        server = self.root / "server"
        target = server / "owner" / "repo.git"
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            run("git", "init", "-q", "--bare", "-b", "main", str(target))
        return {
            **os.environ, "GITHUB_SERVER_URL": f"file://{server}", "GITHUB_REPOSITORY": "owner/repo",
            "GITHUB_TOKEN": "token", "WATCH_STATE_BRANCH": branch, "GITHUB_RUN_ID": "42", "PYTHON": sys.executable,
            **extra,
        }, target

    def script(self, command, env, cwd):
        return run("bash", str(SCRIPTS / "state.sh"), command, cwd=cwd, env=env)

    def prepare_run(self, folder, content):
        (folder / ".watch-state" / "objects").mkdir(parents=True, exist_ok=True)
        (folder / ".watch-state" / "objects" / "a.gz").write_bytes(content)
        (folder / ".watch-state" / "index.json").write_text("{}")
        (folder / "watch-output").mkdir(exist_ok=True)
        (folder / "watch-output" / "report.md").write_text("# report")
        (folder / "watch-output" / "report.json").write_text("{}")

    def test_branches_outside_the_history_and_plaintext_in_public_repositories_are_refused(self):
        env, _ = self.environment("main")
        result = run("bash", str(SCRIPTS / "state.sh"), "restore", cwd=self.root, env=env, check=False)
        self.assertEqual(result.returncode, 2)
        env, _ = self.environment("watch-history", WATCH_PRIVATE="false")
        result = run("bash", str(SCRIPTS / "state.sh"), "restore", cwd=self.root, env=env, check=False)
        self.assertEqual(result.returncode, 2)
        self.assertIn("private watcher repository", result.stdout)

    def test_first_run_saves_and_the_next_run_restores_plain_history(self):
        env, remote = self.environment("watch-public-starter")
        first, second = self.root / "run1", self.root / "run2"
        first.mkdir()
        second.mkdir()
        self.script("restore", env, first)
        self.prepare_run(first, b"capture-one")
        self.script("save", env, first)
        self.assertIn("latest.md", git(remote, "ls-tree", "-r", "--name-only", "watch-public-starter"))
        self.script("restore", env, second)
        self.assertEqual((second / ".watch-state" / "objects" / "a.gz").read_bytes(), b"capture-one")

    def test_encrypted_history_is_unreadable_in_the_remote_and_round_trips(self):
        env, remote = self.environment("watch-encrypted-history", WATCH_STATE_KEY=KEY.hex())
        first, second = self.root / "run1", self.root / "run2"
        first.mkdir()
        second.mkdir()
        self.script("restore", env, first)
        self.prepare_run(first, b"secret-capture")
        self.script("save", env, first)
        stored = subprocess.run(["git", "-C", str(remote), "show", "watch-encrypted-history:snapshots/objects/a.gz"],
                                check=True, capture_output=True).stdout
        self.assertNotIn(b"secret-capture", stored)
        self.script("restore", env, second)
        self.assertEqual((second / ".watch-state" / "objects" / "a.gz").read_bytes(), b"secret-capture")

    def test_a_second_save_only_adds_the_changed_report(self):
        env, remote = self.environment("watch-public-starter")
        first = self.root / "run1"
        first.mkdir()
        self.script("restore", env, first)
        self.prepare_run(first, b"same")
        self.script("save", env, first)
        (first / "watch-output" / "report.md").write_text("# report two")
        self.script("save", env, first)
        commits = git(remote, "log", "--format=%s", "watch-public-starter").splitlines()
        self.assertEqual(len(commits), 3)
        self.assertEqual(git(remote, "show", "--name-only", "--format=", "watch-public-starter").split(), ["latest.md"])
        self.assertEqual(git(remote, "show", "watch-public-starter:latest.md"), "# report two")


if __name__ == "__main__":
    unittest.main()
