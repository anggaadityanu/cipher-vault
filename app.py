import hashlib
import io
import mimetypes
import os
import time
import zipfile
from datetime import datetime

from flask import Flask, jsonify, render_template, request, send_file
from werkzeug.utils import secure_filename

import history
from cipher import EXT, MAX_BYTES, CipherError, decrypt_bytes, encrypt_bytes, generate_keypair

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_BYTES + 512 * 1024


def fail(message, status=400):
    return jsonify(error=message), status


def read_field(field, label):
    upload = request.files.get(field)
    if upload is None or not upload.filename:
        raise CipherError(f"{label} belum dipilih.")
    return upload.read()


def upload_name(field):
    upload = request.files.get(field)
    if upload is None or not upload.filename:
        return "-"
    return secure_filename(upload.filename) or "-"


def selected_uploads(field):
    return [f for f in request.files.getlist(field) if f and f.filename]


def history_label(uploads):
    if not uploads:
        return "-"
    first = secure_filename(uploads[0].filename) or "-"
    if len(uploads) == 1:
        return first
    return f"{first} (+{len(uploads) - 1} file lain)"


def unique_name(base, used):
    name, counter = base, 1
    while name in used:
        stem, dot, ext = base.rpartition(".")
        name = f"{stem}_{counter}.{ext}" if dot else f"{base}_{counter}"
        counter += 1
    used.add(name)
    return name


def build_payload(uploads):
    """Mengembalikan (data, nama, total_ukuran_asli, jumlah_file).

    Satu file dikirim apa adanya. Beberapa file dibungkus ke dalam ZIP.
    """
    used = set()
    items = []
    total = 0
    for upload in uploads:
        data = upload.read()
        total += len(data)
        base = secure_filename(upload.filename) or "file"
        items.append((unique_name(base, used), data))

    if total == 0:
        raise CipherError("File kosong.")
    if total > MAX_BYTES:
        raise CipherError("Total ukuran file melebihi batas 10 MB.")

    if len(items) == 1:
        name, data = items[0]
        return data, name, total, 1

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in items:
            archive.writestr(name, data)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return buffer.getvalue(), f"arsip-{stamp}.zip", total, len(items)


def file_response(data, name, mimetype, started, extra_headers=None):
    response = send_file(
        io.BytesIO(data),
        as_attachment=True,
        download_name=name,
        mimetype=mimetype,
    )
    response.headers["X-Output-Bytes"] = str(len(data))
    response.headers["X-Elapsed-Ms"] = str(round((time.perf_counter() - started) * 1000))
    for key, value in (extra_headers or {}).items():
        response.headers[key] = value
    return response


@app.get("/")
def home():
    return render_template("index.html", host_label="Berjalan secara lokal")


@app.get("/api/history")
def api_history():
    return jsonify(history.load())


@app.delete("/api/history")
def api_history_clear():
    history.clear()
    return jsonify(ok=True)


@app.post("/api/keys")
def api_keys():
    started = time.perf_counter()
    try:
        bits = int(request.form.get("bits", 3072))
        private_pem, public_pem = generate_keypair(bits, request.form.get("password") or None)
    except ValueError:
        return fail("Ukuran kunci tidak valid.")
    except CipherError as error:
        return fail(str(error))

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("private.pem", private_pem)
        archive.writestr("public.pem", public_pem)
    data = buffer.getvalue()

    history.add("kunci", f"RSA-{bits}", 0, len(data), "berhasil")
    return file_response(data, f"cipher-keys-{bits}.zip", "application/zip", started)


@app.post("/api/encrypt")
def api_encrypt():
    started = time.perf_counter()
    uploads = selected_uploads("source")
    label = history_label(uploads)
    try:
        if not uploads:
            raise CipherError("File belum dipilih.")
        payload, name, total, count = build_payload(uploads)
        public_pem = read_field("public_key", "Kunci publik")
        encrypted = encrypt_bytes(payload, public_pem, name)
    except CipherError as error:
        history.add("enkripsi", label, 0, 0, "gagal", str(error))
        return fail(str(error))
    except Exception:
        app.logger.exception("Enkripsi gagal")
        history.add("enkripsi", label, 0, 0, "gagal", "Kesalahan server")
        return fail("File tidak dapat diproses.", 500)

    digest = hashlib.sha256(payload).hexdigest()
    note = f"{count} file dibungkus ZIP" if count > 1 else None
    history.add("enkripsi", name, total, len(encrypted), "berhasil", note, sha256=digest)
    return file_response(
        encrypted,
        name + EXT,
        "application/octet-stream",
        started,
        {
            "X-Input-Bytes": str(total),
            "X-SHA256": digest,
            "X-File-Count": str(count),
        },
    )


@app.post("/api/decrypt")
def api_decrypt():
    started = time.perf_counter()
    name = upload_name("cipher_file")
    blob = b""
    try:
        blob = read_field("cipher_file", "File terenkripsi")
        private_pem = read_field("private_key", "Kunci privat")
        data, original_name = decrypt_bytes(blob, private_pem, request.form.get("password") or None)
    except CipherError as error:
        history.add("dekripsi", name, len(blob), 0, "gagal", str(error))
        return fail(str(error))
    except Exception:
        app.logger.exception("Dekripsi gagal")
        history.add("dekripsi", name, len(blob), 0, "gagal", "Kesalahan server")
        return fail("File tidak dapat diproses.", 500)

    digest = hashlib.sha256(data).hexdigest()
    history.add("dekripsi", original_name, len(blob), len(data), "berhasil", sha256=digest)
    mimetype = mimetypes.guess_type(original_name)[0] or "application/octet-stream"
    return file_response(
        data,
        original_name,
        mimetype,
        started,
        {"X-SHA256": digest, "X-Input-Bytes": str(len(blob))},
    )


@app.errorhandler(413)
def too_large(_):
    return fail("Ukuran file melebihi batas 10 MB.", 413)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5050))
    print(f"CipherVault berjalan di http://127.0.0.1:{port}")
    app.run(host="127.0.0.1", port=port, debug=False)