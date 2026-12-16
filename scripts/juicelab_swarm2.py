"""JuiceLab image build on the operator's external storage, without runtime import."""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
from typing import Callable, Iterator
import re
import secrets
import pwd
import stat
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
VOLUME = Path("/run/media") / pwd.getpwuid(os.getuid()).pw_name / "SWARM2"
UUID = "569185ea-9043-4407-a987-83c4bb83ac22"
FLOOR = 10 * 1024**3
DOCKER = "/usr/bin/docker"
DAEMON = "/usr/bin/dockerd-rootless.sh"


def require(ok: object, message: str) -> None:
    """Stop before the next operation if a storage or process invariant fails."""
    if not ok:
        raise RuntimeError(message)


def guard(command: str) -> None:
    """Refuse visible direct build commands in Claude Bash. This is not a shell sandbox."""
    simple = re.sub(r"""['"\\]""", "", command.replace("\\\n", "")).replace("\n", " ")
    engine = re.search(r"(?<![\w-])(?:docker(?:\.exe)?|docker-compose|docker-buildx|buildctl|nerdctl)\b", simple)
    if not engine:
        return
    simple = simple[engine.start():]
    if (re.search(r"(?<![\w.-])(?:build|bake)(?![\w.-])|--build\b", simple)
            or (re.search(r"\bcompose\b", simple)
                and re.search(r"\b(?:up|run|create|watch)\b", simple)
                and "--no-build" not in simple)):
        raise RuntimeError("JuiceLab: construction Docker directe refusée. Utiliser "
                           "./juice.sh image-sw2 --check puis le parcours de docker/SWARM2.md. "
                           "Aucun repli sur le moteur système.")


def admit(estimate: int = 0) -> None:
    """Recheck the mount, operator UUID and output reserve without writing."""
    line = subprocess.check_output(
        ["/usr/bin/findmnt", "-rn", "-M", str(VOLUME), "-o", "UUID,FSTYPE,OPTIONS"],
        text=True).split()
    require(len(line) == 3 and line[:2] == [UUID, "ext4"] and "rw" in line[2].split(","),
            "SWARM2 absent, non conforme ou en lecture seule")
    require(VOLUME.resolve(strict=True) == VOLUME and VOLUME.stat().st_dev != os.stat("/").st_dev,
            "SWARM2 redirigé ou volume interne")
    for p in (Path("/"), VOLUME):
        info = os.statvfs(p)
        free = info.f_bavail * info.f_frsize
        require(free >= FLOOR + (estimate if p == VOLUME else 0),
                f"{p} : {free} octets libres, réserve de 10 Gio après sorties exigée")
    for p in (VOLUME, VOLUME/"tmp", VOLUME/"swarm-evidence"):
        st = p.stat()
        require(p.resolve(strict=True) == p and stat.S_ISDIR(st.st_mode)
                and st.st_dev == VOLUME.stat().st_dev and st.st_uid == os.getuid()
                and os.access(p, os.W_OK | os.X_OK)
                and (p == VOLUME or stat.S_IMODE(st.st_mode) == 0o700),
                f"répertoire non admis : {p}")
    for path in (DOCKER, DAEMON, "/usr/bin/rootlesskit", "/usr/bin/dockerd",
                 "/usr/bin/slirp4netns", "/usr/bin/newuidmap", "/usr/bin/newgidmap"):
        require(os.access(path, os.X_OK), f"exécutable absent : {path}")
    require(os.getuid() != 0, "utilisateur non privilégié requis")


@contextlib.contextmanager
def directories(estimate: int) -> Iterator[tuple[Path, Path, Callable[[], None]]]:
    """Pin new private directories through sync. Keep failures for owner inspection."""
    admit(estimate)
    with contextlib.ExitStack() as stack:
        fds = {}

        def pin(path, create=False):
            """Open a directory via its pinned parent without following a final link."""
            parent = fds.get(path.parent)
            if create:
                os.mkdir(path.name, mode=0o700, dir_fd=parent)
            fd = os.open(path.name if parent is not None else path,
                         os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            stack.callback(os.close, fd)
            fds[path] = fd
            require(os.fstat(fd).st_dev == os.fstat(fds[VOLUME]).st_dev,
                    "changement de support")
            return path

        def verify():
            """Refuse path substitution and reserve loss before each phase."""
            admit()
            for p, fd in fds.items():
                require(os.path.samestat(p.lstat(), os.fstat(fd)), f"dossier remplacé : {p}")

        pin(VOLUME)
        tmp = pin(VOLUME/"tmp")
        proof = pin(VOLUME/"swarm-evidence")
        verify()
        token = "jl-" + secrets.token_hex(8)
        run = pin(tmp/token, True)
        out = pin(proof/token, True)
        for part in ("home", "run", "docker", "data", "exec", "tmp", "cache", "config"):
            pin(run/part, True)
        verify()
        print(f"Répertoire de travail {run}, sortie {out}", flush=True)
        try:
            yield run, out, verify
        finally:
            for fd in fds.values():
                os.fsync(fd)
            verify()
            subprocess.run(["/usr/bin/sync", "-f", "."], cwd=run, check=True)
            verify()


def isolated_environment(run: Path) -> dict[str, str]:
    """Construct an allowlist without inherited Docker contexts, proxies or credentials."""
    env = {"PATH": "/usr/bin:/bin", "DOCKER_BUILDKIT": "1",
           "DOCKER_HOST": "unix://" + str(run/"run"/"docker.sock"),
           "DOCKERD_ROOTLESS_ROOTLESSKIT_NET": "slirp4netns"}
    for key, part in {"HOME": "home", "DOCKER_CONFIG": "docker", "XDG_RUNTIME_DIR": "run",
                      "XDG_CACHE_HOME": "cache", "XDG_CONFIG_HOME": "config",
                      "XDG_DATA_HOME": "data", "TMPDIR": "tmp", "TEMP": "tmp",
                      "TMP": "tmp", "DOCKER_TMPDIR": "tmp"}.items():
        env[key] = str(run/part)
    return env


def build(run: Path, out: Path, verify: Callable[[], None], tag: str, startup: int) -> None:
    """Use one temporary rootless daemon. Verify its identity and export to a private tar."""
    env = isolated_environment(run)
    host = env["DOCKER_HOST"]
    cmd = [DAEMON, "--host", host, "--data-root", str(run/"data"),
           "--exec-root", str(run/"exec"), "--pidfile", str(run/"run"/"daemon.pid")]
    image = out/"image.tar"
    with (out/"build.log").open("xb") as log:
        proc = subprocess.Popen(cmd, cwd=run, env=env, stdin=subprocess.DEVNULL,
                                stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            def docker(*args, capture=False, timeout=None):
                """Address only the dedicated Unix socket and require a successful CLI exit."""
                verify()
                require(proc.poll() is None, f"constructeur arrêté, voir {log.name}")
                return subprocess.run([DOCKER, "--host", host, *args], cwd=ROOT, env=env,
                                      stdin=subprocess.DEVNULL, stderr=log, check=True,
                                      stdout=subprocess.PIPE if capture else log, timeout=timeout).stdout

            deadline = time.monotonic() + startup
            while True:
                left = deadline - time.monotonic()
                require(left > 0, f"constructeur indisponible, voir {log.name}")
                try:
                    info = json.loads(docker("info", "--format", "{{json .}}",
                                             capture=True, timeout=left))
                    break
                except subprocess.CalledProcessError:
                    time.sleep(min(left, 0.25))
            require(info["DockerRootDir"] == str(run/"data") and
                    any("name=rootless" in x for x in info["SecurityOptions"]),
                    "identité ou stockage du constructeur incorrect")
            log.write((json.dumps({"root": info["DockerRootDir"], "host": host,
                                   "rootless": True}) + "\n").encode())
            log.flush()
            docker("build", "--progress=plain", "-f", "docker/Dockerfile.juicelab", "-t", tag, ".")
            digest = docker("image", "inspect", "--format", "{{.Id}}", tag, capture=True).strip()
            require(re.fullmatch(rb"sha256:[0-9a-f]{64}", digest), "identifiant image absent")
            docker("image", "save", "-o", str(image), tag)
            verify()
            require(image.is_file() and image.stat().st_size > 0, "export vide")
            print("Image isolée", digest.decode(), flush=True)
        finally:
            if proc.poll() is None:
                try:
                    proc.terminate()
                except ProcessLookupError:
                    pass  # The private daemon already exited. Reap only this child below.
            proc.wait()
            log.flush()
            os.fsync(log.fileno())
    verify()
    with image.open("rb") as f:
        os.fsync(f.fileno())
        checksum = hashlib.file_digest(f, "sha256").hexdigest()
    with (out/"image.sha256").open("x") as f:
        f.write(checksum + "  image.tar\n")
        f.flush()
        os.fsync(f.fileno())
    print(checksum, image)


def main() -> None:
    """Check only by default. Building requires explicit identity and capacity arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--guard", action="store_true")
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--build", metavar="TAG")
    parser.add_argument("--output-bytes", type=int, default=0)
    parser.add_argument("--startup-seconds", type=int)
    args = parser.parse_args()
    if args.guard:
        command = json.load(sys.stdin)["tool_input"]["command"]
        require(isinstance(command, str), "commande invalide")
        guard(command)
        return
    require(args.output_bytes >= 0, "estimation négative")
    if not args.build:
        admit(args.output_bytes)
        print("Précontrôle seul. Aucun démon lancé.")
        return
    require(re.fullmatch(r"juicelab:[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}", args.build),
            "tag local juicelab requis")
    require(args.output_bytes > 0 and args.startup_seconds and args.startup_seconds > 0,
            "estimation des sorties et délai de démarrage explicites requis")
    os.umask(0o077)
    with directories(args.output_bytes) as (run, out, verify):
        build(run, out, verify, args.build, args.startup_seconds)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as err:
        print(f"JuiceLab : {err}", file=sys.stderr)
        sys.exit(2)
