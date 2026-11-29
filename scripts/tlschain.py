"""Repair servers that send an incomplete certificate chain, without weakening verification.

Some agency sites (for example `ilga.gov`) send only their own certificate and leave out the
intermediate CA. Browsers cope by following the certificate's "CA Issuers" (AIA) URL; plain
TLS clients do not. This module does the same: it reads the server's certificate, downloads the
missing intermediates from the URLs the certificate names, and returns a trust bundle made of
the normal public roots plus those intermediates. Certificate verification stays on: the
rebuilt chain must still lead to a trusted public root and match the host name, so a forged
intermediate cannot be used to impersonate a site.
"""

import asyncio
import hashlib
import ssl
import tempfile
import warnings
from pathlib import Path
from urllib.parse import urlsplit

import certifi
from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.serialization import pkcs7
from cryptography.x509.oid import AuthorityInformationAccessOID, ExtensionOID

MAX_CERT_BYTES = 256 * 1024
MAX_DEPTH = 4
CONNECT_TIMEOUT = 10


def is_chain_error(text):
    """Whether an error message means the server's chain could not be completed locally."""
    text = str(text).lower()
    return any(marker in text for marker in (
        "unable to get local issuer certificate", "unable to verify the first certificate",
        "certificate_verify_failed", "(60)", "(20)",
    ))


def issuer_urls(certificate):
    """The http(s) "CA Issuers" locations a certificate names."""
    try:
        access = certificate.extensions.get_extension_for_oid(ExtensionOID.AUTHORITY_INFORMATION_ACCESS).value
    except x509.ExtensionNotFound:
        return []
    return [
        item.access_location.value for item in access
        if item.access_method == AuthorityInformationAccessOID.CA_ISSUERS
        and urlsplit(item.access_location.value).scheme in {"http", "https"}
    ]


def parse_certificates(data):
    """Certificates in a DER, PEM or PKCS#7 response."""
    if b"-----BEGIN" in data:
        try:
            return x509.load_pem_x509_certificates(data)
        except ValueError:
            pass
        try:
            return pkcs7.load_pem_pkcs7_certificates(data)
        except ValueError:
            return []
    try:
        return [x509.load_der_x509_certificate(data)]
    except ValueError:
        pass
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # BER-encoded PKCS#7 bundles are common and fine
            return pkcs7.load_der_pkcs7_certificates(data)
    except ValueError:
        return []


def self_signed(certificate):
    return certificate.issuer == certificate.subject


class ChainRepair:
    """Builds, caches and reuses per-host trust bundles that include fetched intermediates.

    `download(url)` returns the response body of a public HTTP(S) URL (the caller supplies the
    SSRF guard); `leaf(host, port)` returns the server certificate in DER form.
    """

    def __init__(self, download, leaf=None, roots=None, directory=None):
        self.download = download
        self.leaf = leaf or self.read_leaf
        self.roots = roots or Path(certifi.where())
        self.directory = Path(directory or tempfile.mkdtemp(prefix="watch-ca-"))
        self.bundles = {}
        self.locks = {}

    @staticmethod
    async def read_leaf(host, port):
        # Verification is off only to read the certificate the server presents; the certificate
        # is never trusted from this connection, and no request is sent.
        context = ssl.create_default_context()
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        _, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port, ssl=context, server_hostname=host), CONNECT_TIMEOUT
        )
        try:
            return writer.get_extra_info("ssl_object").getpeercert(binary_form=True)
        finally:
            writer.close()

    async def bundle(self, host, port=443):
        """Path of a PEM trust bundle that completes `host`'s chain, or None if it cannot be."""
        key = (host, port)
        lock = self.locks.setdefault(key, asyncio.Lock())
        async with lock:
            if key not in self.bundles:
                self.bundles[key] = await self.build(host, port)
            return self.bundles[key]

    async def build(self, host, port):
        try:
            leaf = x509.load_der_x509_certificate(await self.leaf(host, port))
        except (OSError, ValueError, TimeoutError, asyncio.TimeoutError, AttributeError):
            return None
        found = []
        current = leaf
        for _ in range(MAX_DEPTH):
            if self_signed(current):
                break
            issuer = await self.fetch_issuer(current)
            if issuer is None or self_signed(issuer):
                # A downloaded root is never trusted: roots come only from the public bundle.
                break
            found.append(issuer)
            current = issuer
        if not found:
            return None
        pem = b"".join(item.public_bytes(serialization.Encoding.PEM) for item in found)
        name = hashlib.sha256(host.encode() + pem).hexdigest()[:20] + ".pem"
        path = self.directory / name
        path.write_bytes(self.roots.read_bytes() + b"\n" + pem)
        return str(path)

    async def fetch_issuer(self, certificate):
        for url in issuer_urls(certificate):
            try:
                data = await self.download(url)
            except Exception:  # any failure just means trying the next location
                continue
            if not data or len(data) > MAX_CERT_BYTES:
                continue
            for candidate in parse_certificates(data):
                if candidate.subject == certificate.issuer:
                    return candidate
        return None

    def context(self, path):
        return ssl.create_default_context(cafile=path)
