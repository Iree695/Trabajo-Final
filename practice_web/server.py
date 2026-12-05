"""Servidor local de PracticeMate con API MIDI y archivos web."""

import argparse
import base64
import json
import sqlite3
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from piano_twin.midi import MIDI_ERRORS, MidiInput

from .web_engine import run_request


ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
DATA = ROOT / ".local-data"
MAX_BODY = 12 * 1024 * 1024
MAX_MIDI = 2 * 1024 * 1024


class LocalServer(ThreadingHTTPServer):
    def __init__(self, port: int, data_dir: Path = DATA, *, container: bool = False):
        self.data_dir = data_dir
        self.container = container
        address = "0.0.0.0" if container else "127.0.0.1"
        super().__init__((address, port), LocalHandler)


class LocalHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DIST), **kwargs)

    def _local_origin(self):
        hosts = {"localhost", "127.0.0.1"}
        valid = hosts | {f"{host}:{self.server.server_port}" for host in hosts}
        host = self.headers.get("Host", "").lower()
        origin = self.headers.get("Origin")
        return host in valid and (origin is None or origin == f"http://{host}")

    def _json(self, data, status=HTTPStatus.OK):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self._local_origin():
            return self._json({"error": "La aplicación solo acepta conexiones locales."},
                              HTTPStatus.FORBIDDEN)
        path = urlsplit(self.path).path
        if path == "/api/health":
            return self._json({"status": "ok", "engine": "python-local"})
        if path == "/api/midi-inputs":
            if self.server.container:
                return self._json({"inputs": None})
            try:
                names = MidiInput().names()
            except MIDI_ERRORS:
                return self._json({"error": "No se pudieron consultar las entradas MIDI del equipo."},
                                  HTTPStatus.SERVICE_UNAVAILABLE)
            return self._json({"inputs": names})
        if path.startswith("/api/"):
            return self._json({"error": "Ruta de API desconocida."}, HTTPStatus.NOT_FOUND)
        return super().do_GET()

    def do_POST(self):
        if not self._local_origin():
            return self._json({"error": "La API solo acepta peticiones desde la web local."},
                              HTTPStatus.FORBIDDEN)
        if urlsplit(self.path).path != "/api/midi":
            return self._json({"error": "Ruta de API desconocida."}, HTTPStatus.NOT_FOUND)
        if self.headers.get_content_type() != "application/json":
            return self._json({"error": "Envía la petición como JSON."},
                              HTTPStatus.UNSUPPORTED_MEDIA_TYPE)

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_BODY:
                return self._json({"error": "La petición está vacía o es demasiado grande."},
                                  HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict) or not isinstance(payload.get("settings"), dict):
                raise ValueError("La petición MIDI no tiene el formato esperado.")
            response = self._run_midi(payload)
        except (ValueError, KeyError, TypeError, EOFError, OverflowError) as error:
            return self._json({"error": str(error) or "No se pudo leer el MIDI."},
                              HTTPStatus.BAD_REQUEST)
        except (OSError, sqlite3.Error):
            return self._json({"error": "No se pudo leer o guardar la toma en el equipo."},
                              HTTPStatus.INTERNAL_SERVER_ERROR)
        return self._json(response)

    def _run_midi(self, payload):
        data_dir = self.server.data_dir
        data_dir.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=data_dir) as temporary:
            work = Path(temporary)
            for field, filename in (("reference", "reference.mid"), ("importedMidi", "import.mid")):
                if payload.get(field) is not None:
                    decoded = base64.b64decode(payload[field], validate=True)
                    if len(decoded) > MAX_MIDI:
                        raise ValueError("Elige un archivo MIDI de hasta 2 MB.")
                    (work / filename).write_bytes(decoded)
            settings = {**payload["settings"], "action": payload["action"]}
            response = json.loads(run_request(
                json.dumps(settings), workdir=work, history_dir=data_dir / "history"
            ))
            if response.get("hasMIDI"):
                response["midi"] = base64.b64encode((work / "export.mid").read_bytes()).decode("ascii")
            return response


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--container", action="store_true",
                        help="Escucha en el contenedor. Publica el puerto solo en localhost.")
    args = parser.parse_args()
    with LocalServer(args.port, container=args.container) as server:
        print(f"PracticeMate · http://localhost:{server.server_port}/", flush=True)
        print(f"API · http://localhost:{server.server_port}/api/health", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
