"""El código que empareja la extensión de Chrome con la Nova de la Mac.

Sin él, cualquier programa que tomara el puerto 8787 podría darle órdenes a la extensión. El código
nunca viaja por la conexión: cada lado firma un número al azar del otro, y solo quien conoce el
código puede firmarlo bien.
"""

import hashlib
import hmac
import os
import secrets
from pathlib import Path

TOKEN_FILE = "browser_bridge_token"
OWNER_ONLY = 0o600
# 24 bytes en base64 de URL: 32 caracteres, fáciles de copiar y pegar.
TOKEN_BYTES = 24
NONCE_BYTES = 16


def load_or_create_token(folder: Path) -> str:
    """Lee el código de emparejamiento, o lo crea la primera vez.

    Args:
        folder: Carpeta de datos de Nova. Ejemplo: `Path(".../Nova/data")`.

    Returns:
        El código. Ejemplo: `"Qm9va3MtYXJlLWZ1bi1hbmQtc2FmZS0x"`.
    """
    path = folder / TOKEN_FILE
    if path.exists():
        return path.read_text().strip()
    folder.mkdir(parents=True, exist_ok=True)
    token = secrets.token_urlsafe(TOKEN_BYTES)
    # Se crea legible solo para tu usuario, igual que las huellas de cara y voz.
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, OWNER_ONLY)
    with os.fdopen(descriptor, "w") as file:
        file.write(token)
    return token


def new_nonce() -> str:
    """Crea un número al azar para que el otro lado lo firme.

    Returns:
        El número en hexadecimal. Ejemplo: `"9f2c1a7be04d6e38c5a1f0b29d7e4c61"`.
    """
    return secrets.token_hex(NONCE_BYTES)


def sign(token: str, side: str, nonce: str) -> str:
    """Firma un número con el código; el lado va en la firma para que no se pueda reusar al revés.

    Args:
        token: Código de emparejamiento. Ejemplo: `"Qm9va3MtYXJlLWZ1bi1hbmQtc2FmZS0x"`.
        side: Quién firma. Ejemplo: `"server"` o `"extension"`.
        nonce: Número al azar del otro lado. Ejemplo: `"9f2c1a7be04d6e38c5a1f0b29d7e4c61"`.

    Returns:
        La firma HMAC-SHA256 en hexadecimal. Ejemplo: `"5d0e...a91c"` (64 caracteres).
    """
    return hmac.new(token.encode(), f"{side}:{nonce}".encode(), hashlib.sha256).hexdigest()


def proof_matches(token: str, side: str, nonce: str, proof: str) -> bool:
    """Comprueba una firma en tiempo constante.

    Args:
        token: Código de emparejamiento. Ejemplo: `"Qm9va3MtYXJlLWZ1bi1hbmQtc2FmZS0x"`.
        side: Quién debió firmar. Ejemplo: `"extension"`.
        nonce: Número que se le pidió firmar. Ejemplo: `"9f2c1a7be04d6e38c5a1f0b29d7e4c61"`.
        proof: Firma que mandó. Ejemplo: `"5d0e...a91c"`.

    Returns:
        Si la firma es correcta. Ejemplo: `False` si el código no coincide.
    """
    return hmac.compare_digest(sign(token, side, nonce), proof)
