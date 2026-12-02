import hashlib
import unittest

from custom_components.vigieau.municipal_decrees import (
    MUNICIPAL_PDF_USER_AGENT,
    async_download_municipal_pdf_sha256,
    find_municipal_decree_rules,
    load_municipal_decree_database,
    municipal_sensor_status,
)


class FakeContent:
    def __init__(self, content):
        self.content = content

    async def iter_chunked(self, chunk_size):
        for index in range(0, len(self.content), chunk_size):
            yield self.content[index : index + chunk_size]


class FakeResponse:
    def __init__(self, content, status=200, headers=None):
        self.status = status
        self.content_length = len(content)
        self.content = FakeContent(content)
        self.headers = headers or {}

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None


class FakeSession:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.response


class TestMunicipalDecrees(unittest.IsolatedAsyncioTestCase):
    async def test_pdf_hashing_uses_an_identifying_user_agent(self):
        content = b"%PDF-1.4\nexample"
        response = FakeResponse(content)
        session = FakeSession(response)

        checksum = await async_download_municipal_pdf_sha256(
            session,
            "https://regleau.s3.gra.perf.cloud.ovh.net/example.pdf",
        )

        self.assertEqual(checksum, hashlib.sha256(content).hexdigest())
        self.assertEqual(
            session.calls[0][1]["headers"]["User-Agent"], MUNICIPAL_PDF_USER_AGENT
        )
        self.assertIn("github.com/kamaradclimber/vigieau", MUNICIPAL_PDF_USER_AGENT)

    async def test_pdf_download_rejects_untrusted_hosts(self):
        session = FakeSession(FakeResponse(b"%PDF-1.4"))

        with self.assertRaises(ValueError):
            await async_download_municipal_pdf_sha256(
                session, "https://example.com/municipal.pdf"
            )

        self.assertEqual(session.calls, [])

    async def test_pdf_download_rejects_non_pdf_content(self):
        session = FakeSession(FakeResponse(b"not a pdf"))

        with self.assertRaises(ValueError):
            await async_download_municipal_pdf_sha256(
                session,
                "https://regleau.s3.gra.perf.cloud.ovh.net/example.pdf",
            )

    async def test_pdf_download_rejects_oversized_content(self):
        response = FakeResponse(b"%PDF-1.4")
        response.content_length = 10 * 1024 * 1024 + 1
        session = FakeSession(response)

        with self.assertRaises(ValueError):
            await async_download_municipal_pdf_sha256(
                session,
                "https://regleau.s3.gra.perf.cloud.ovh.net/example.pdf",
            )

    def test_mizerieux_rules_are_aep_scoped_and_apply_confirmed_exceptions(self):
        database = load_municipal_decree_database()
        checksum = "d39b000731d5bfd93d3c5619b969d97b4f8bb12023c3e75ffd7602073a7a93b4"

        rules = find_municipal_decree_rules(database, checksum, "42143", "AEP")

        self.assertIsNotNone(rules)
        self.assertIsNone(rules["zone_rules"]["alert_level"])
        self.assertEqual(municipal_sensor_status(rules, "fields"), "allowed")
        self.assertEqual(municipal_sensor_status(rules, "animals"), "allowed")
        self.assertEqual(municipal_sensor_status(rules, "potagers"), "prohibited")
        self.assertEqual(municipal_sensor_status(rules, "fountains"), "prohibited")
        self.assertIsNone(
            find_municipal_decree_rules(database, checksum, "42143", "SUP")
        )
        self.assertIsNone(
            find_municipal_decree_rules(database, checksum, "42000", "AEP")
        )


if __name__ == "__main__":
    unittest.main()
