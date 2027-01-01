"""The page works out Plan B from its own copy of the network, so that copy must match the server's."""
import json
import re

from app.planner import DATA

STATIC = DATA.parent / "static"


def test_page_and_server_use_the_same_network():
    text = (STATIC / "shared" / "network.js").read_text(encoding="utf-8")
    page = json.JSONDecoder().raw_decode(text, text.index("{", text.index("NETWORK")))[0]
    server = json.loads((DATA / "network.json").read_text(encoding="utf-8"))
    assert set(page) <= set(server) and {"stops", "lines"} <= set(page)
    for key in page:
        assert page[key] == server[key], key


def test_every_shared_file_is_there():
    files = [STATIC / "assist.js", *(STATIC / "shared").glob("*.js")]
    for f in files:
        for name in re.findall(r'from "\./([\w/]+\.js)"', f.read_text(encoding="utf-8")):
            assert (f.parent / name).exists(), f"{f.name} needs {name}"
