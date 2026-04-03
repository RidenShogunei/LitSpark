from pathlib import Path

from litspark.services.pdf_download import download_pdf_to_cache


def test_download_pdf_to_cache_writes_file(monkeypatch, tmp_path: Path):
    class FakeResponse:
        headers = {"content-type": "application/pdf"}
        content = b"%PDF-1.7 fake"

        def raise_for_status(self):
            return None

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def get(self, url):
            return FakeResponse()

    monkeypatch.setattr("litspark.services.pdf_download.httpx.Client", FakeClient)

    path = download_pdf_to_cache("https://example.test/paper.pdf", title_hint="Test Paper", cache_dir=str(tmp_path))

    assert path.exists()
    assert path.suffix == ".pdf"
    assert path.read_bytes().startswith(b"%PDF")
