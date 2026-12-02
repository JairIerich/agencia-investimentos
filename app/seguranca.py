"""Primitivas de autenticação: Argon2id + JWT curto + refresh rotativo."""
import hashlib
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, HTTPException, Request
from sqlalchemy import text

from .config import config
from .db import sessao_usuario

_hasher = PasswordHasher()  # Argon2id, parâmetros default do OWASP


def hash_senha(senha: str) -> str:
    return _hasher.hash(senha)


def verificar_senha(senha: str, hash_armazenado: str) -> bool:
    try:
        _hasher.verify(hash_armazenado, senha)
        return True
    except VerifyMismatchError:
        return False


def _sha256(valor: str) -> str:
    return hashlib.sha256(valor.encode()).hexdigest()


def token_sha256(token: str) -> str:
    return _sha256(token)  # guarda só o hash do refresh token


def criar_access_token(usuario_id: str, papel: str) -> str:
    agora = datetime.now(timezone.utc)
    payload = {"sub": usuario_id, "papel": papel, "iat": agora,
               "exp": agora + timedelta(hours=config().jwt_horas)}
    return jwt.encode(payload, config().jwt_secret, algorithm="HS256")


def decodificar_access_token(token: str) -> dict:
    try:
        return jwt.decode(token, config().jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError as e:
        raise HTTPException(401, "token inválido ou expirado") from e


def emitir_refresh(usuario_id: str) -> str:
    token = f"{uuid4()}.{uuid4()}"  # entropia suficiente; hash vai ao banco
    expira = datetime.now(timezone.utc) + timedelta(days=config().refresh_dias)
    with sessao_usuario() as s:
        s.execute(text("""INSERT INTO refresh_tokens
            (usuario_id, token_hash, expira_em) VALUES (:u, :h, :e)"""),
            {"u": usuario_id, "h": token_sha256(token), "e": expira})
        s.commit()
    return token


def revogar_refresh(token: str) -> None:
    with sessao_usuario() as s:
        s.execute(text("UPDATE refresh_tokens SET revogado_em = now() WHERE token_hash = :h"),
                  {"h": token_sha256(token)})
        s.commit()


def usuario_atual(request: Request) -> dict:
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(401, "ausente Bearer token")
    payload = decodificar_access_token(auth[7:])
    return {"id": payload["sub"], "papel": payload.get("papel", "usuario")}


DepUsuario = Depends(usuario_atual)