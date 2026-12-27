"""Validate per-network confirmations with temporary drafts and a fake Buffer."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from flask import Flask
from backend.publicacao import agenda, publicar


class PublicationTests(TestCase):
    def test_partial_acceptance_blocks_duplicate_retries(self):
        with TemporaryDirectory() as folder, patch.dict(os.environ, {"BUFFER_API_KEY": "test-only"}):
            base = Path(folder).resolve()
            queue = base / "fila"
            queue.mkdir()
            (queue / "source.mp4").write_bytes(b"placeholder")
            channels = []
            mapping = {}
            requests = {}
            for network in ("youtube", "tiktok"):
                channel = "id-" + network
                mapping["chill-" + network] = channel
                channels.append(dict(id=channel, service=network, name=network, org="fake"))
                draft = dict(arquivo="source.mp4", rede=network, titulo=network,
                             nicho="chill", texto="Teste", ia=False, infantil=False,
                             quando="2099-01-10T18:00")
                (queue / f"{network}.json").write_text(json.dumps(draft), encoding="utf8")
                requests[network] = dict(draft, enviar=True, canal=channel)
            (base / "canais.json").write_text(json.dumps(dict(channels=channels, map=mapping)), encoding="utf8")
            app = Flask(__name__)
            agenda.install(app, base, None, None)
            client = app.test_client()
            accepted = {"data": {"createPost": {"post": {"id": "ok"}}}}
            with patch.object(publicar, "upload", return_value="asset") as upload, patch.object(
                publicar, "request", side_effect=[accepted, TimeoutError()]
            ) as request:
                self.assertEqual(client.post("/post/youtube", json=requests["youtube"]).status_code, 200)
                self.assertEqual(client.post("/post/tiktok", json=requests["tiktok"]).status_code, 409)
                for network, status in (("youtube", "Agendado"), ("tiktok", "Conferir")):
                    retry = client.post("/post/" + network, json=requests[network])
                    self.assertEqual(retry.status_code, 409)
                    saved = json.loads((queue / f"{network}.json").read_text(encoding="utf8"))
                    self.assertEqual(saved["status"], status)
                self.assertEqual(request.call_count, 2)
                self.assertEqual(upload.call_count, 2)
