"""Transport regression boundaries for authenticated read-only integrations."""
import io
import contextlib
from pathlib import Path
import sys
import unittest
from unittest.mock import patch, MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from socint import core


class TransportExpansionTests(unittest.TestCase):
    def test_cli_rejected_urls_never_print_embedded_credentials(self):
        for url in ('https://example.org/?access_token=audit-url-secret',
                    'https://example.org/#access_token=audit-url-secret',
                    'https://user:audit-url-secret@example.org/'):
            for explicit in ([], ['--platform', 'wordpress']):
                out, err = io.StringIO(), io.StringIO()
                with patch.object(core, 'http_get') as get, contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = core.main(['--url', url, '--format', 'json'] + explicit)
                self.assertEqual(code, 1)
                self.assertNotIn('audit-url-secret', out.getvalue() + err.getvalue())
                get.assert_not_called()

    def test_cli_upstream_error_redacts_configured_credential(self):
        out, err = io.StringIO(), io.StringIO()
        with patch.dict(core.os.environ, {'SOCINT_PINTEREST_ACCESS_TOKEN': 'audit-token-secret'}), patch.object(core, 'http_get', side_effect=RuntimeError('upstream echoed audit-token-secret')), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(core.main(['--url', 'https://www.pinterest.com/me', '--platform', 'pinterest', '--format', 'json']), 1)
        self.assertNotIn('audit-token-secret', out.getvalue() + err.getvalue())

    def test_bad_secret_header_is_rejected_without_leak_or_network(self):
        for header in ('Authorization', 'X-Auth-Token', 'X-API-Key'):
            secret = 'private-test-secret\nmalformed'
            with patch.object(core.urllib.request, 'urlopen') as get:
                with self.assertRaises(ValueError) as caught:
                    core.http_get('https://example.org', headers={header: secret})
            self.assertNotIn('private-test-secret', str(caught.exception))
            get.assert_not_called()

    def test_api_key_redirect_cannot_change_origin(self):
        request = core.urllib.request.Request('https://example.org', headers={'X-API-Key': 'secret'})
        with self.assertRaises(core.UnsafeRedirectError):
            core._CredentialRedirectHandler().redirect_request(request, None, 302, 'Found', {}, 'https://other.example/')

    def test_json_post_query_uses_the_protected_opener(self):
        response = MagicMock()
        response.status = 200
        response.headers = {'Content-Type': 'application/json'}
        response.read.return_value = b'{"notes":[]}'
        opener = MagicMock()
        opener.open.return_value.__enter__.return_value = response
        with patch.object(core.urllib.request, 'build_opener', return_value=opener), patch.object(core.urllib.request, 'urlopen') as plain:
            result = core.http_get('https://example.org/api', method='POST', data=b'{"limit":3}', headers={'Content-Type': 'application/json'})
        req = opener.open.call_args.args[0]
        self.assertEqual(req.get_method(), 'POST')
        self.assertEqual(req.data, b'{"limit":3}')
        self.assertEqual(result[0], 200)
        plain.assert_not_called()

    def test_oversized_response_stops_without_retry(self):
        response = MagicMock()
        response.status = 200
        response.headers = {}
        body = io.BytesIO(b'123456')
        response.read.side_effect = body.read
        with patch.object(core.urllib.request, 'urlopen') as get, patch.object(core.time, 'sleep') as sleep:
            get.return_value.__enter__.return_value = response
            with self.assertRaisesRegex(ValueError, 'exceeds'):
                core.http_get('https://example.org', max_bytes=5)
        self.assertEqual(get.call_count, 1)
        sleep.assert_not_called()


if __name__ == '__main__':
    unittest.main()
