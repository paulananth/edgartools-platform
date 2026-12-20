"""AutoOntology's MCP server on this machine: the read-only tools an agent asks questions through.

Run with: uv run --no-project python mcp-server.py <init|up|check|stop>

It is a client of AutoOntology's web application and holds no credential: each person signs in through their own agent, and a call
runs as that person. The program is installed once, from the reference release's commit, in its own environment.
"""

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2] / "model-gateway/scripts"))
from local_service import Service, private_folder  # noqa: E402

HOME = Path.home() / ".local/share/edgartools/auto-ontology-mcp"
PROGRAM = HOME / "program"
RELEASE = "f6a21107b6da9522f470114262e692e54c0c796a"  # v1.4.0
SOURCE = f"auto-ontology-mcp @ git+https://github.com/NVIDIA/auto-ontology.git@{RELEASE}#subdirectory=mcp"
PORT = 3003
# A token is bound to this spelling of the address: an agent given 127.0.0.1 is refused.
PUBLIC = f"http://localhost:{PORT}"
ADVERTISED = "/.well-known/oauth-protected-resource/mcp"  # /mcp itself answers 401 to the unsigned, so it is no health check
SERVICE = Service("AutoOntology MCP server", PORT, ADVERTISED, HOME / "server.log", HOME / "server.pid")


def init(_):
    private_folder(HOME)
    for command in (["uv", "venv", "--clear", "--python", "3.12", str(PROGRAM)],
                    ["uv", "pip", "install", "--python", str(PROGRAM / "bin/python"), SOURCE]):
        if subprocess.run(command).returncode:
            sys.exit("the MCP server was not installed")
    print(f"MCP server ready in {PROGRAM}")


def up(args):
    program = PROGRAM / "bin/auto-ontology-mcp"
    if not program.exists():
        sys.exit("run `init` first")
    SERVICE.up([str(program)], {"AUTO_ONTOLOGY_API_URL": args.url, "AUTO_ONTOLOGY_MCP_HOST": "127.0.0.1",
                                "AUTO_ONTOLOGY_MCP_PORT": str(PORT), "AUTO_ONTOLOGY_MCP_PUBLIC_URL": PUBLIC})


def answer(url, body=None):
    """(status, JSON body or None) of a request with no sign-in; (0, None) when nothing answers."""
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, body, headers), timeout=10) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, None
    except ValueError:
        return 200, None  # a page, not JSON
    except OSError:
        return 0, None


def faults(public, url):
    """What would stop an agent from signing in and asking, in order."""
    found = []
    status, advertised = answer(public + ADVERTISED)
    if status != 200:
        return ["the MCP server does not answer; run `up`"]
    if (advertised or {}).get("resource") != f"{public}/mcp":
        found.append("the MCP server advertises another address than the one agents use")
    if answer(f"{public}/mcp", b'{"jsonrpc":"2.0","id":1,"method":"tools/list"}')[0] != 401:
        found.append("the MCP server does not ask for a sign-in")
    if not (answer(f"{url}/.well-known/oauth-authorization-server")[1] or {}).get("authorization_endpoint"):
        found.append("AutoOntology offers no sign-in at its address")
    return found


def check(args):
    if not SERVICE.running():
        sys.exit("FAIL: no MCP server that `up` started is running")
    if found := faults(PUBLIC, args.url):
        sys.exit("\n".join(f"FAIL: {each}" for each in found))
    print(f"PASS: an agent can sign in at {PUBLIC}/mcp")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", default=os.environ.get("AUTO_ONTOLOGY_URL"), help="AutoOntology's web address (AUTO_ONTOLOGY_URL)")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, run in (("init", init), ("up", up), ("check", check), ("stop", lambda _: SERVICE.stop())):
        commands.add_parser(name).set_defaults(run=run)
    args = parser.parse_args(argv)
    if args.run in (up, check) and not args.url:  # `init` and `stop` reach no address
        parser.error("AutoOntology's address is not given: set AUTO_ONTOLOGY_URL or pass --url")
    args.run(args)


if __name__ == "__main__":
    main()
