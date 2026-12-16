"""Read-only checks for the JuiceLab build policy. No Docker or privileged operations."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("jlsw2", ROOT/"scripts/juicelab_swarm2.py")
sw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sw)


class StorageTests(unittest.TestCase):
    """Check only command routing, isolated client state and refusal before writes."""

    def test_project_hook(self) -> None:
        """Prove non-build controls remain usable before checking the reported command."""
        for code, commands in [
            (0, ["docker image ls", "docker inspect juicelab:latest", "docker compose ps",
                 "docker compose up --no-build", "./juice.sh image-sw2 --check"]),
            (2, ["docker build --progress=plain -f docker/Dockerfile.juicelab -t juicelab:pedagogy-20261216 .",
                 "docker buildx build .", "docker image build .", "docker compose up --build",
                 "docker compose build", "docker compose -f docker/docker-compose.yml up -d",
                 "docker-compose run foo", "docker buildx bake", "/usr/bin/docker --context default build .",
                 "DOCKER_BUILDKIT=1 docker build -f f ."])]:
            for command in commands:
                with self.subTest(command=command):
                    result = subprocess.run(
                        ["bash", ".claude/hooks/process_guard.sh"], cwd=ROOT, capture_output=True,
                        text=True, input=json.dumps({"tool_input": {"command": command}}),
                        env={**os.environ, "CLAUDE_PROJECT_DIR": str(ROOT),
                             "HOME": str(ROOT.parents[1]), "PYTHONDONTWRITEBYTECODE": "1"})
                    self.assertEqual(result.returncode, code, result.stderr)
                    if code:
                        self.assertIn("image-sw2", result.stderr)

    def test_client(self) -> None:
        """Use a private socket and ignore inherited daemon, builder and config selectors."""
        run = sw.VOLUME/"tmp"/"fixture"
        with patch.dict(os.environ, {"DOCKER_CONTEXT": "default", "DOCKER_HOST": "unix:///var/run/docker.sock",
                                     "BUILDX_BUILDER": "default", "TMPDIR": "/tmp"}):
            env = sw.isolated_environment(run)
        self.assertNotIn("DOCKER_CONTEXT", env)
        self.assertNotIn("BUILDX_BUILDER", env)
        self.assertEqual(env["DOCKER_HOST"], "unix://" + str(run/"run/docker.sock"))
        for key in ["DOCKER_CONFIG", "HOME", "TMP", "TEMP", "TMPDIR", "XDG_RUNTIME_DIR",
                    "XDG_CACHE_HOME", "DOCKER_TMPDIR", "XDG_DATA_HOME", "XDG_CONFIG_HOME"]:
            self.assertTrue(Path(env[key]).is_relative_to(run), key)

    def test_no_fallback(self) -> None:
        """Simulate a valid admission first, then refuse bad media and low capacity before creation."""
        good = f"{sw.UUID} ext4 rw,nosuid,nodev"
        fake = type("Free", (), {"f_bavail": sw.FLOOR+100, "f_frsize": 1})
        with patch.object(sw.subprocess, "check_output", return_value=good) as mount, \
                patch.object(sw.os, "statvfs", return_value=fake), \
                patch.object(sw.os, "mkdir", side_effect=AssertionError("unexpected creation")), \
                patch.object(sw.subprocess, "Popen", side_effect=AssertionError("unexpected child")):
            # Uses the real, already mounted operator directories and installed tools read-only.
            sw.admit(100)
            for record, total in [(good, 101), (good.replace("rw", "ro"), 100),
                                  (good.replace(sw.UUID, "foreign"), 100), ("", 100)]:
                mount.return_value = record
                with self.assertRaises(RuntimeError):
                    with sw.directories(total):
                        self.fail("unexpected admission")


if __name__ == "__main__":
    unittest.main()
