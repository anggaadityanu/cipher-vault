"""Logika kriptografi CipherVault: enkripsi hibrida RSA-OAEP + AES-256-GCM.

Format file .cvlt (semua integer big-endian):
    MAGIC        5 byte   b"CVLT\\x02"
    panjang K    2 byte   panjang kunci AES yang sudah dienkripsi RSA
    K            N byte   kunci AES-256 sesi, dienkripsi RSA-OAEP (SHA-256)
    nonce        12 byte  nonce AES-GCM
    panjang nama 1 byte   maksimal 255
    nama         M byte   nama file asli (UTF-8), ikut diautentikasi
    ciphertext   sisa     isi file + tag GCM 16 byte
"""
import os
import struct

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from werkzeug.utils import secure_filename

MAX_BYTES = 10 * 1024 * 1024
MAGIC = b"CVLT\x02"
EXT = ".cvlt"
ALLOWED_BITS = (2048, 3072, 4096)
OAEP = padding.OAEP(
    mgf=padding.MGF1(algorithm=hashes.SHA256()),
    algorithm=hashes.SHA256(),
    label=None,
)


class CipherError(Exception):
    """Pesan yang aman ditampilkan langsung ke pengguna."""


def generate_keypair(bits=3072, password=None):
    if bits not in ALLOWED_BITS:
        raise CipherError("Ukuran kunci harus 2048, 3072, atau 4096 bit.")
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=bits)
    encryption = (
        serialization.BestAvailableEncryption(password.encode("utf-8"))
        if password
        else serialization.NoEncryption()
    )
    private_pem = private_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        encryption,
    )
    public_pem = private_key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return private_pem, public_pem


def _check_size(size, label):
    if size == 0:
        raise CipherError(f"{label} kosong.")
    if size > MAX_BYTES:
        raise CipherError(f"{label} melebihi batas 10 MB.")


def _load_public(pem):
    try:
        key = serialization.load_pem_public_key(pem)
    except (ValueError, TypeError):
        raise CipherError("Kunci publik bukan berformat PEM yang valid.")
    if not isinstance(key, rsa.RSAPublicKey):
        raise CipherError("Kunci publik harus berjenis RSA.")
    return key


def _load_private(pem, password):
    pw = password.encode("utf-8") if password else None
    try:
        key = serialization.load_pem_private_key(pem, password=pw)
    except TypeError:
        if pw:
            raise CipherError("Kunci ini tidak memakai password. Kosongkan kolom password.")
        raise CipherError("Kunci privat ini dilindungi password. Isi kolom password.")
    except ValueError:
        raise CipherError("Password salah atau file kunci privat tidak valid.")
    if not isinstance(key, rsa.RSAPrivateKey):
        raise CipherError("Kunci privat harus berjenis RSA.")
    return key


def encrypt_bytes(data, public_pem, original_name="file"):
    _check_size(len(data), "File")
    public_key = _load_public(public_pem)

    session_key = AESGCM.generate_key(bit_length=256)
    nonce = os.urandom(12)
    name_bytes = original_name.encode("utf-8")[:255].decode("utf-8", "ignore").encode("utf-8")

    wrapped_key = public_key.encrypt(session_key, OAEP)
    body = AESGCM(session_key).encrypt(nonce, data, MAGIC + name_bytes)

    return (
        MAGIC
        + struct.pack(">H", len(wrapped_key)) + wrapped_key
        + nonce
        + struct.pack(">B", len(name_bytes)) + name_bytes
        + body
    )


def decrypt_bytes(blob, private_pem, password=None):
    _check_size(len(blob), "File terenkripsi")
    private_key = _load_private(private_pem, password)

    if not blob.startswith(MAGIC):
        raise CipherError("Bukan file .cvlt dari CipherVault.")

    try:
        pos = len(MAGIC)
        (wrapped_len,) = struct.unpack_from(">H", blob, pos)
        pos += 2
        wrapped_key = blob[pos:pos + wrapped_len]
        pos += wrapped_len
        nonce = blob[pos:pos + 12]
        pos += 12
        (name_len,) = struct.unpack_from(">B", blob, pos)
        pos += 1
        name_bytes = blob[pos:pos + name_len]
        pos += name_len
        body = blob[pos:]
    except struct.error:
        raise CipherError("File terpotong atau rusak.")

    if len(wrapped_key) != wrapped_len or len(nonce) != 12 or len(name_bytes) != name_len:
        raise CipherError("File terpotong atau rusak.")

    try:
        session_key = private_key.decrypt(wrapped_key, OAEP)
        data = AESGCM(session_key).decrypt(nonce, body, MAGIC + name_bytes)
    except (ValueError, InvalidTag):
        raise CipherError("Kunci tidak cocok, atau isi file sudah diubah.")

    name = name_bytes.decode("utf-8", "ignore")
    return data, secure_filename(name) or "file_hasil"
