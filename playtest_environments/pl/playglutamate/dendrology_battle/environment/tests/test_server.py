import http.client
import json
import shutil
import struct
import subprocess
import threading

import pytest
from dendrology_battle import live
from dendrology_battle.cartridge import ROM
from dendrology_battle.emulator import HEIGHT, WIDTH
from dendrology_battle.live import LiveGame, pack
from dendrology_battle.server import WEB, GameServer

from interfaces.environment import Status

PICTURE = WIDTH * HEIGHT * 3


class Page:
    """What the browser page does, without a browser."""

    def __init__(self, port):
        self.port = port

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        connection.request(method, path, body, headers or {})
        response = connection.getresponse()
        data = response.read()
        connection.close()
        return response.status, data

    def post(self, path, body):
        return self.request("POST", path, json.dumps(body))

    def watch(self, player):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        connection.request("POST", "/api/watch", json.dumps({"player": player}))
        response = connection.getresponse()
        while header := response.read(12):
            text, picture, sound = struct.unpack("<III", header)
            yield json.loads(response.read(text)), response.read(picture), response.read(sound)


@pytest.fixture
def open_game(monkeypatch):
    """Starts a game at twenty times the speed, and stops its server afterwards."""
    monkeypatch.setattr(live, "FRAME_RATE", 1200)
    monkeypatch.setattr(live, "RESULT_SECONDS", 0.01)
    servers = []

    def start(*, versus=False):
        game = LiveGame(ROM, versus=versus)
        server = GameServer(game, port=0)
        servers.append(server)
        threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
        return game, Page(server.server_port)

    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


def test_a_battle_from_start_to_end(open_game):
    game, page = open_game()
    results = []
    runner = threading.Thread(target=lambda: results.append(game.run()))
    runner.start()
    sounds = 0
    for number, (seen, picture, sound) in enumerate(page.watch(0)):
        assert len(picture) == PICTURE
        sounds += any(sound)
        if number % 40 == 0 and seen["menu"]:
            assert page.post("/api/keys", {"held": ["a"]})[0] == 200
            assert page.post("/api/keys", {"held": []})[0] == 200
    runner.join(10)
    assert results == [Status.LOST]
    assert seen["status"] == "lost"
    assert sounds > 100


def test_the_ginkgos_page_does_not_show_the_pine_choosing(open_game):
    game, page = open_game(versus=True)
    threading.Thread(target=game.run, daemon=True).start()
    pine, ginkgo = page.watch(0), page.watch(1)
    next_pine = threading.Thread(target=lambda: next(pine))
    next_pine.start()  # Nothing comes until both watch.
    for seen, _, _ in ginkgo:
        if seen["your_choice_is_needed"]:
            break
    next_pine.join(10)
    for _ in range(60):
        still = next(ginkgo)[1]
    page.post("/api/keys", {"held": ["a"]})
    menus = 0
    for _ in range(3000):
        seen, _, _ = next(pine)
        menus += (seen["menu"] or {}).get("name") == "moves"
        if menus > 60:
            break
    assert menus > 60
    for _ in range(200):
        seen, picture, sound = next(ginkgo)
        assert picture == still
        assert not any(sound)
        assert "menu" not in seen
    assert page.post("/api/choose", {"choice": 1}) == (200, b'{"taken": true}')
    page.post("/api/keys", {"held": []})


@pytest.mark.parametrize("path", ["/", "/?player=1", "/game.js", "/packets.js", "/style.css"])
def test_the_server_sends_the_page(open_game, path):
    assert open_game()[1].request("GET", path)[0] == 200


@pytest.mark.parametrize(
    "path",
    ["/../play.py", "/%2e%2e/play.py", "/../rom/dendrology_battle.gba", "//etc/passwd", "/api/watch"],
)
def test_the_server_sends_nothing_else(open_game, path):
    assert open_game()[1].request("GET", path)[0] == 404


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/api/keys", None),
        ("/api/keys", "{"),
        ("/api/keys", "[]"),
        ("/api/keys", '{"held": "a"}'),
        ("/api/keys", '{"held": ["start"]}'),
        ("/api/keys", '{"held": [["a"]]}'),
        ("/api/choose", '{"choice": 6}'),
        ("/api/choose", '{"choice": 1}'),
        ("/api/watch", '{"player": 1}'),
        ("/api/watch", '{"player": true}'),
    ],
)
def test_the_server_refuses_bad_requests(open_game, path, body):
    status, answer = open_game()[1].request("POST", path, body)
    assert status == 400
    assert json.loads(answer)["error"]


@pytest.mark.parametrize(
    "headers", [{"Origin": "https://example.com"}, {"Origin": "null"}, {"Host": "example.com"}]
)
def test_the_server_refuses_other_sites(open_game, headers):
    page = open_game()[1]
    for path, body in (("/api/keys", '{"held": ["a"]}'), ("/api/watch", '{"player": 0}')):
        assert page.request("POST", path, body, headers)[0] == 403


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")
def test_the_page_reads_packets_cut_anywhere(tmp_path):
    packet = pack('{"turn": 1}', bytes([1, 2, 3]), struct.pack("<4h", -32768, 16384, 0, 0))
    script = f"""
import {{ PacketReader, stereo, toRgba }} from {json.dumps((WEB / "packets.js").as_uri())};
const data = Uint8Array.from({list(packet * 3)});
const reader = new PacketReader();
const packets = [];
for (let at = 0; at < data.length; at += 7) packets.push(...reader.push(data.slice(at, at + 7)));
const rgba = new Uint8ClampedArray(4);
toRgba(packets[2].picture, rgba);
const [left, right] = stereo(packets[2].sound);
console.log(JSON.stringify([packets.map((p) => p.text), [...rgba], [...left], [...right]]));
"""
    (tmp_path / "test.mjs").write_text(script)
    result = subprocess.run(["node", tmp_path / "test.mjs"], capture_output=True, text=True, check=True)
    assert json.loads(result.stdout) == [['{"turn": 1}'] * 3, [1, 2, 3, 255], [-1, 0], [0.5, 0]]
