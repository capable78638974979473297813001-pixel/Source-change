"""Incomplete certificate chains are completed through AIA links with verification still on."""

import asyncio
import datetime
import ssl
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import AuthorityInformationAccessOID, NameOID

import support
from tlschain import ChainRepair, is_chain_error, issuer_urls, parse_certificates


def name(common):
    return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, common)])


def make_cert(subject, issuer_name, key, signer, ca, aia=None, host=None):
    now = datetime.datetime.now(datetime.timezone.utc)
    builder = (
        x509.CertificateBuilder().subject_name(subject).issuer_name(issuer_name).public_key(key.public_key())
        .serial_number(x509.random_serial_number()).not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=30))
        .add_extension(x509.BasicConstraints(ca=ca, path_length=None), critical=True)
    )
    if aia:
        builder = builder.add_extension(x509.AuthorityInformationAccess([
            x509.AccessDescription(AuthorityInformationAccessOID.CA_ISSUERS, x509.UniformResourceIdentifier(aia))
        ]), critical=False)
    if host:
        builder = builder.add_extension(x509.SubjectAlternativeName([x509.DNSName(host)]), critical=False)
    return builder.sign(signer, hashes.SHA256())


def pem(certificate):
    return certificate.public_bytes(serialization.Encoding.PEM)


class Authority(BaseHTTPRequestHandler):
    served = {}

    def log_message(self, *args):
        pass

    def do_GET(self):
        body = Authority.served.get(self.path)
        self.send_response(200 if body else 404)
        self.send_header("Content-Length", str(len(body or b"")))
        self.end_headers()
        self.wfile.write(body or b"")


class ChainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = Path(tempfile.mkdtemp())
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Authority)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.addClassCleanup(cls.server.shutdown)
        base = f"http://127.0.0.1:{cls.server.server_port}"
        root_key, mid_key, leaf_key = (ec.generate_private_key(ec.SECP256R1()) for _ in range(3))
        cls.root = make_cert(name("Test Root"), name("Test Root"), root_key, root_key, True)
        cls.intermediate = make_cert(
            name("Test Intermediate"), name("Test Root"), mid_key, root_key, True, aia=base + "/root.crt")
        cls.leaf = make_cert(
            name("agency.test"), name("Test Intermediate"), leaf_key, mid_key, False,
            aia=base + "/intermediate.crt", host="agency.test")
        cls.leaf_key = leaf_key
        cls.roots = cls.directory / "roots.pem"
        cls.roots.write_bytes(pem(cls.root))
        Authority.served = {
            "/intermediate.crt": cls.intermediate.public_bytes(serialization.Encoding.DER),
            "/root.crt": cls.root.public_bytes(serialization.Encoding.DER),
        }

    def repair(self):
        async def download(url):
            return Authority.served[url[url.index("/", 8):]]

        async def leaf(host, port):
            return self.leaf.public_bytes(serialization.Encoding.DER)

        return ChainRepair(download, leaf=leaf, roots=self.roots, directory=self.directory)

    def test_chain_errors_are_recognised(self):
        self.assertTrue(is_chain_error("curl: (60) SSL certificate OpenSSL verify result: unable to get local issuer certificate (20)"))
        self.assertTrue(is_chain_error("[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed"))
        self.assertFalse(is_chain_error("connection reset by peer"))

    def test_aia_locations_and_certificate_encodings(self):
        self.assertTrue(issuer_urls(self.leaf)[0].endswith("/intermediate.crt"))
        self.assertEqual(issuer_urls(self.root), [])
        self.assertEqual(len(parse_certificates(pem(self.leaf))), 1)
        self.assertEqual(len(parse_certificates(self.leaf.public_bytes(serialization.Encoding.DER))), 1)
        self.assertEqual(parse_certificates(b"not a certificate"), [])

    def test_bundle_adds_the_intermediate_but_never_a_downloaded_root(self):
        async def scenario():
            repair = self.repair()
            path = await repair.bundle("agency.test")
            self.assertEqual(await repair.bundle("agency.test"), path)
            return Path(path).read_bytes()

        content = support.run(scenario())
        self.assertIn(pem(self.intermediate), content)
        self.assertEqual(content.count(pem(self.root)), 1)  # only the copy from the trusted roots

    def test_a_server_sending_only_its_leaf_verifies_with_the_repaired_bundle_and_not_without(self):
        server_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        certfile = self.directory / "leaf.pem"
        certfile.write_bytes(pem(self.leaf) + self.leaf_key.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        server_context.load_cert_chain(certfile)

        async def scenario():
            async def hello(reader, writer):
                writer.write(b"ok")
                await writer.drain()
                writer.close()

            server = await asyncio.start_server(hello, "127.0.0.1", 0, ssl=server_context)
            port = server.sockets[0].getsockname()[1]
            path = await self.repair().bundle("agency.test")
            strict = ssl.create_default_context(cafile=str(self.roots))
            with self.assertRaises(ssl.SSLCertVerificationError):
                await asyncio.open_connection("127.0.0.1", port, ssl=strict, server_hostname="agency.test")
            repaired = ssl.create_default_context(cafile=path)
            reader, writer = await asyncio.open_connection(
                "127.0.0.1", port, ssl=repaired, server_hostname="agency.test")
            self.assertEqual(await reader.read(2), b"ok")
            writer.close()
            with self.assertRaises(ssl.SSLCertVerificationError):
                await asyncio.open_connection("127.0.0.1", port, ssl=repaired, server_hostname="other.test")
            server.close()

        support.run(scenario())

    def test_an_unreachable_or_mismatched_issuer_leaves_the_chain_broken(self):
        async def failing(url):
            raise OSError("down")

        async def leaf(host, port):
            return self.leaf.public_bytes(serialization.Encoding.DER)

        async def wrong(url):
            return self.root.public_bytes(serialization.Encoding.DER)

        for download in (failing, wrong):
            repair = ChainRepair(download, leaf=leaf, roots=self.roots, directory=self.directory)
            self.assertIsNone(support.run(repair.bundle("agency.test")))


if __name__ == "__main__":
    unittest.main()
