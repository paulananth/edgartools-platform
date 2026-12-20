"""The embedding model AutoOntology's search uses, served on this machine by llama.cpp as an OpenAI embeddings endpoint.

Run with: uv run --no-project python embedding.py <init|up|check|wire|unwire|stop>

The program and the model are downloaded once, each only as its recorded checksum, to MODEL_DIR (default
~/.local/share/edgartools/embedding-model). The service's key and log, and the app settings it replaced, stay in the
gateway's owner-only folder. No command prints a key, a stored text or a vector.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import secrets
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from local_service import Service, private_folder, read_env, set_env, write_private  # noqa: E402

HOME = Path(os.environ.get("GATEWAY_DIR", Path.home() / ".config/bezalel/model-gateway"))
FILES = Path(os.environ.get("MODEL_DIR", Path.home() / ".local/share/edgartools/embedding-model"))
KEY = HOME / "embedding.env"
PORT = 4001
SERVICE = Service("embedding model", PORT, "/health", HOME / "embedding.log", HOME / "embedding.pid")

# AutoOntology writes `passage: ` or `query: ` before each text only for a model whose name holds this one. The service
# answers to any name, so another name gives vectors that match nothing stored, with no error.
MODEL = "nemotron-3.5-embed-1b-nvfp4"
DIMENSIONS = 2048
LONGEST = 8192  # tokens in one text; a wide table's text, its columns' descriptions included, passes 4,096
CHECK_SECONDS = 300
BUILD = "llama-b13547"
PROGRAM = (
    "https://github.com/ggml-org/llama.cpp/releases/download/b13547/llama-b13547-bin-macos-arm64.tar.gz",
    FILES / f"{BUILD}.tar.gz", "22dac5e9e24c585d62f88e54766576877576492833910887f50c148f70853677")
WEIGHTS = (
    "https://huggingface.co/W4D/Nemotron-3.5-Embed-1B-GGUF/resolve/main/Nemotron-3.5-Embed-1B-Q8_0.gguf",
    FILES / "Nemotron-3.5-Embed-1B-Q8_0.gguf", "27c8e82c48828017c29f16fa87eb8958b19d3e35d8f25d73bf51b61efb2ec298")
FIELDS = ("EMBED_ENDPOINT", "EMBED_API_KEY", "EMBED_MODEL")


def digest(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def fetch(url: str, path: Path, sha256: str) -> None:
    """The file is at its path only with its recorded checksum."""
    if path.exists() and digest(path) == sha256:
        print(f"{path.name}: already here, checksum matches")
        return
    part = path.with_name(path.name + ".part")
    with urllib.request.urlopen(url, timeout=60) as response, part.open("wb") as file:
        while block := response.read(1 << 20):
            file.write(block)
    if digest(part) != sha256:
        part.unlink()
        sys.exit(f"{path.name}: the download does not match its recorded checksum; nothing was kept")
    part.replace(path)
    print(f"{path.name}: downloaded, checksum matches")


def init(_: argparse.Namespace) -> None:
    if (platform.system(), platform.machine()) != ("Darwin", "arm64"):
        sys.exit("the recorded program is the Apple silicon build; record this machine's llama.cpp build first")
    private_folder(HOME)
    FILES.mkdir(parents=True, exist_ok=True)
    for file in (PROGRAM, WEIGHTS):
        fetch(*file)
    with tarfile.open(PROGRAM[1]) as archive:
        archive.extractall(FILES, filter="data")
    if not read_env(KEY).get("LLAMA_API_KEY"):
        write_private(KEY, f"LLAMA_API_KEY=local-{secrets.token_urlsafe(32)}\n")
    print(f"embedding model ready in {FILES}")


def up(_: argparse.Namespace) -> None:
    key = read_env(KEY)
    if not key.get("LLAMA_API_KEY") or not WEIGHTS[1].exists():
        sys.exit("run `init` first")
    # Two texts at a time; a text has to fit one physical batch to be embedded.
    command = [str(FILES / BUILD / "llama-server"), "-m", str(WEIGHTS[1]), "--embeddings", "--host", "127.0.0.1",
               "--port", str(PORT), "-np", "2", "-c", str(2 * LONGEST), "-b", str(LONGEST), "-ub", str(LONGEST)]
    SERVICE.up(command, key)


def replaced(app_env: Path) -> Path:
    """Where this app's own replaced settings are kept, one file for each app."""
    return HOME / f"embedding-replaced-{hashlib.sha256(str(app_env.resolve()).encode()).hexdigest()[:12]}.env"


def settings(endpoint: str) -> dict[str, str]:
    return {"EMBED_ENDPOINT": endpoint, "EMBED_API_KEY": read_env(KEY)["LLAMA_API_KEY"], "EMBED_MODEL": MODEL}


def wire(args: argparse.Namespace) -> None:
    """Point the app's embedding role at this service; the settings it replaces are kept for `unwire`."""
    path = Path(args.app_env).expanduser()
    if not path.is_file():
        sys.exit(f"no such file: {path}")
    kept = replaced(path)
    if not kept.exists():
        held = read_env(path)
        write_private(kept, "".join(f"{field}={held.get(field, '')}\n" for field in FIELDS))
    set_env(path, settings(args.endpoint))
    print(f"wired EMBED in {path}; the settings it replaced are kept in {kept}")


def unwire(args: argparse.Namespace) -> None:
    """Put back the settings `wire` replaced in this app; an empty one is the app's own default."""
    path = Path(args.app_env).expanduser()
    kept = replaced(path)
    values = read_env(kept)
    if set(values) != set(FIELDS):
        sys.exit("no replaced settings are kept for this app; nothing was changed")
    set_env(path, values)
    kept.unlink()
    print("EMBED is back on the settings it had before `wire`")


# Runs in the app's container, through the app's own client and settings. Stored vectors are compared by cosine.
CONTAINER_CHECK = """
import json, math, signal, sys
signal.alarm(int(sys.argv[1]))
import psycopg
from auto_ontology.utils.embedding import embed_texts, get_embed_params
from auto_ontology.utils.retriever import get_semantic_vdb
def cosine(a, b):
    return sum(x * y for x, y in zip(a, b)) / math.sqrt(sum(x * x for x in a) * sum(y * y for y in b))
params = get_embed_params()
passage, query = (embed_texts(["invented company revenue"], params, kind)[0] for kind in ("passage", "query"))
with psycopg.connect(get_semantic_vdb().connection_string) as connection:
    rows = connection.execute("SELECT content, embedding::text FROM vdb.semantic_layer ORDER BY langchain_id LIMIT 32").fetchall()
again = embed_texts([text for text, _ in rows], params, "passage") if rows else []
alike = [cosine(vector, json.loads(stored)) for vector, (_, stored) in zip(again, rows)]
print("RESULT", json.dumps({"model": params.model_name, "dimensions": len(passage), "query_to_passage": cosine(passage, query),
                            "stored": len(alike), "least_alike": min(alike, default=None)}))
"""


def judge(result: dict) -> list[str]:
    """What is wrong with one container's result; nothing when its search works on the vectors it already holds."""
    wrong = []
    if result["model"] != MODEL:
        wrong.append("the container does not use this service's model name; recreate it after `wire`")
    if result["dimensions"] != DIMENSIONS:
        wrong.append(f"{result['dimensions']} numbers a vector, not {DIMENSIONS}")
    if result["query_to_passage"] > 0.9999:
        wrong.append("a question and a stored text are embedded alike: the app writes no prefix")
    if result["stored"] and result["least_alike"] < 0.99:
        wrong.append("stored vectors came from another model: embed every object again")
    return wrong


def check(args: argparse.Namespace) -> None:
    if not SERVICE.running():
        sys.exit(f"the embedding model is not serving port {PORT}; run `up`")
    passed = host_answers()
    print(f"this machine: {'ok' if passed else 'failed'}")
    for container in args.container or []:
        try:
            run = subprocess.run(["docker", "exec", container, "python", "-c", CONTAINER_CHECK, str(CHECK_SECONDS + 5)],
                                 capture_output=True, text=True, timeout=CHECK_SECONDS)
        except subprocess.TimeoutExpired:
            print(f"{container}: failed, no answer in {CHECK_SECONDS} s")
            passed = False
            continue
        found = [line[7:] for line in run.stdout.splitlines() if line.startswith("RESULT ")]
        if not found:
            # The error's type only: its text can quote a connection.
            last = (run.stderr.strip().splitlines() or ["no output"])[-1]
            print(f"{container}: failed, {last.split(':', 1)[0]}")
            passed = False
            continue
        result = json.loads(found[-1])
        wrong = judge(result)
        passed &= not wrong
        alike = f"least alike {result['least_alike']:.4f}" if result["stored"] else "nothing stored to compare"
        print(f"{container}: a sample of {result['stored']} stored vectors, {alike}; {'; '.join(wrong) or 'ok'}")
    print("PASS" if passed else "FAIL")
    sys.exit(0 if passed else 1)


def host_answers() -> bool:
    """Whether the service embeds a text near the longest it has to take."""
    text = "passage: " + "word " * (LONGEST - 100)
    request = urllib.request.Request(
        f"http://127.0.0.1:{PORT}/v1/embeddings", data=json.dumps({"model": MODEL, "input": [text]}).encode(),
        headers={"Authorization": f"Bearer {read_env(KEY)['LLAMA_API_KEY']}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=CHECK_SECONDS) as response:
            return len(json.load(response)["data"][0]["embedding"]) == DIMENSIONS
    except (OSError, KeyError, IndexError, TypeError, ValueError):
        return False


def stop(_: argparse.Namespace) -> None:
    SERVICE.stop()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="download the program and the model, and make the service's key")
    commands.add_parser("up", help="start the model in the background")
    test = commands.add_parser("check", help="embed a text; with --container, compare with the vectors the app holds")
    test.add_argument("--container", action="append", help="an app container to check through its own client; repeatable")
    for name, text in (("wire", "point an app's EMBED settings at the service"), ("unwire", "put the replaced settings back")):
        commands.add_parser(name, help=text).add_argument("--app-env", required=True, help="the app's env file")
    commands.choices["wire"].add_argument("--endpoint", default=f"http://host.docker.internal:{PORT}/v1",
                                          help="the service as the app reaches it")
    commands.add_parser("stop", help="stop the model")
    args = parser.parse_args()
    {"init": init, "up": up, "check": check, "wire": wire, "unwire": unwire, "stop": stop}[args.command](args)


if __name__ == "__main__":
    main()
