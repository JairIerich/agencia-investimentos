"""API REST /v1 — FastAPI. Erros padronizados; auth JWT; RLS por usuário."""
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import text

from . import seguranca
from .config import config
from .db import sessao_usuario
from .seguranca import DepUsuario

api_v1 = APIRouter(prefix="/v1")


# ---- erros padronizados ----------------------------------------------------
class ErroPadrao(BaseModel):
    erro: str
    detalhe: str | None = None


# ---- health ---------------------------------------------------------------
@api_v1.get("/health")
def health():
    with sessao_usuario() as s:
        s.execute(text("SELECT 1"))
    return {"status": "ok", "agora": datetime.now(timezone.utc).isoformat()}


# ---- auth -----------------------------------------------------------------
class CadastroIn(BaseModel):
    email: EmailStr
    senha: str = Field(min_length=8, max_length=128)
    nome: str = Field(min_length=1, max_length=120)


class LoginIn(BaseModel):
    email: EmailStr
    senha: str


class RefreshIn(BaseModel):
    refresh_token: str


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    usuario_id: str


@api_v1.post("/auth/cadastro", status_code=201)
def cadastro(dados: CadastroIn):
    uid = str(uuid.uuid4())
    with sessao_usuario() as s:
        existe = s.execute(text("SELECT 1 FROM usuarios WHERE email = :e"),
                           {"e": dados.email}).first()
        if existe:
            raise HTTPException(409, "e-mail já cadastrado")
        s.execute(text("""INSERT INTO usuarios (id, email, senha_hash, nome, status)
                          VALUES (:id, :e, :h, :n, 'ativo')"""),
                  {"id": uid, "e": dados.email,
                   "h": seguranca.hash_senha(dados.senha), "n": dados.nome})
        s.execute(text("""INSERT INTO assinaturas (usuario_id, plano_id, status)
                          SELECT :u, id, 'ativa' FROM planos WHERE nome='freemium'"""),
                  {"u": uid})
        s.commit()
    return _tokens(uid, "usuario")


@api_v1.post("/auth/login", response_model=TokenOut)
def login(dados: LoginIn):
    with sessao_usuario() as s:
        row = s.execute(text("SELECT id, senha_hash, papel, status FROM usuarios WHERE email = :e"),
                        {"e": dados.email}).first()
    if not row or row.status != "ativo" or not seguranca.verificar_senha(dados.senha, row.senha_hash):
        raise HTTPException(401, "credenciais inválidas")  # mensagem única: sem enumeração
    return _tokens(str(row.id), row.papel)


@api_v1.post("/auth/refresh", response_model=TokenOut)
def refresh(dados: RefreshIn):
    with sessao_usuario() as s:
        row = s.execute(text("""SELECT r.usuario_id, u.papel FROM refresh_tokens r
                                JOIN usuarios u ON u.id = r.usuario_id
                                WHERE r.token_hash = :h AND r.revogado_em IS NULL
                                  AND r.expira_em > now()"""),
                        {"h": seguranca.token_sha256(dados.refresh_token)}).first()
    if not row:
        raise HTTPException(401, "refresh inválido")
    seguranca.revogar_refresh(dados.refresh_token)  # rotação: um uso por token
    return _tokens(str(row.usuario_id), row.papel)


def _tokens(uid: str, papel: str) -> TokenOut:
    return TokenOut(access_token=seguranca.criar_access_token(uid, papel),
                    refresh_token=seguranca.emitir_refresh(uid), usuario_id=uid)


# ---- carteiras --------------------------------------------------------------
class CarteiraIn(BaseModel):
    nome: str = Field(min_length=1, max_length=80)
    moeda_base: str = Field(default="BRL", pattern="^[A-Z]{3}$")


@api_v1.get("/carteiras")
def listar_carteiras(usuario=DepUsuario):
    with sessao_usuario(usuario["id"]) as s:  # RLS garante isolamento
        rows = s.execute(text("""SELECT id, nome, moeda_base, criado_em FROM carteiras
                                 WHERE excluido_em IS NULL ORDER BY criado_em""")).mappings().all()
    return [{"id": str(r["id"]), "nome": r["nome"], "moeda_base": r["moeda_base"]} for r in rows]


@api_v1.post("/carteiras", status_code=201)
def criar_carteira(dados: CarteiraIn, usuario=DepUsuario):
    with sessao_usuario(usuario["id"]) as s:
        row = s.execute(text("""INSERT INTO carteiras (usuario_id, nome, moeda_base)
                                VALUES (:u, :n, :m) RETURNING id"""),
                        {"u": usuario["id"], "n": dados.nome, "m": dados.moeda_base}).first()
        s.commit()
    return {"id": str(row[0])}


@api_v1.delete("/carteiras/{carteira_id}", status_code=204)
def excluir_carteira(carteira_id: str, usuario=DepUsuario):
    with sessao_usuario(usuario["id"]) as s:
        res = s.execute(text("""UPDATE carteiras SET excluido_em = now()
                                WHERE id = :c AND excluido_em IS NULL"""), {"c": carteira_id})
        s.commit()
    if res.rowcount == 0:
        raise HTTPException(404, "carteira não encontrada")


# ---- simuladores (motor financeiro) -----------------------------------------
from decimal import Decimal  # noqa: E402

from motor.calculos import juros_compostos, rentabilidade_real_pct  # noqa: E402


class SimulacaoIn(BaseModel):
    saldo_inicial: Decimal = Field(ge=0, max_digits=18, decimal_places=2)
    aporte_mensal: Decimal = Field(ge=0, max_digits=18, decimal_places=2)
    taxa_mensal_pct: Decimal = Field(gt=-100, max_digits=8, decimal_places=4)
    meses: int = Field(ge=1, le=600)
    inflacao_mensal_pct: Decimal | None = Field(default=None, ge=-99, max_digits=8, decimal_places=4)


@api_v1.post("/simulacoes/juros-compostos")
def simular(dados: SimulacaoIn, usuario=DepUsuario):
    saldos = juros_compostos(dados.saldo_inicial, dados.aporte_mensal,
                             dados.taxa_mensal_pct, dados.meses)
    saida = {"saldos_por_mes": [str(v) for v in saldos], "saldo_final": str(saldos[-1])}
    if dados.inflacao_mensal_pct is not None:
        real = rentabilidade_real_pct(dados.taxa_mensal_pct, dados.inflacao_mensal_pct)
        saida["taxa_real_mensal_pct"] = str(real)
        saida["aviso"] = "Cálculo educacional; rentabilidade passada ou projetada não garante retorno futuro."
    return saida


# ---- cotações ----------------------------------------------------------------
import redis as redis_lib  # noqa: E402

from .cotacoes import obter_cotacao  # noqa: E402


def _redis():
    try:
        return redis_lib.Redis.from_url(config().redis_url, socket_connect_timeout=2)
    except Exception:
        return None


@api_v1.get("/cotacoes/{ticker}")
def cotacao(ticker: str, usuario=DepUsuario):
    try:
        return obter_cotacao(ticker, _redis())
    except RuntimeError as e:
        raise HTTPException(503, str(e))


# ---- IA companheira ----------------------------------------------------------
class IaOverride(BaseModel):
    """Chave do próprio usuário — fica só em memória da requisição (nunca
    persistida, nunca logada)."""
    provedor: str = Field(pattern="^(gemini|openrouter|openai-compat)$")
    modelo: str = Field(min_length=1, max_length=120)
    chave: str = Field(min_length=10, max_length=400)
    base_url: str | None = Field(default=None, max_length=300)


class ChatIn(BaseModel):
    pergunta: str = Field(min_length=1, max_length=4000)
    carteira_id: str | None = None
    ia: IaOverride | None = None


@api_v1.post("/ia/chat")
def chat(dados: ChatIn, usuario=DepUsuario):
    from .servico_ia import responder_pergunta
    from .ia_guardrails import AVISO_OBRIGATORIO, anonimizar

    contexto = None
    if dados.carteira_id:
        with sessao_usuario(usuario["id"]) as s:  # RLS: só a própria carteira
            rows = s.execute(text("""SELECT a.ticker, p.quantidade, p.preco_medio
                                     FROM posicoes p JOIN ativos a ON a.id = p.ativo_id
                                     WHERE p.carteira_id = :c LIMIT 50"""),
                             {"c": dados.carteira_id}).mappings().all()
        contexto = "; ".join(f"{r['ticker']}: {r['quantidade']} a preço médio {r['preco_medio']}" for r in rows)
    override = dados.ia.model_dump() if dados.ia else None
    # guarda-baixa de saída que trava: registra o bloqueio p/ auditoria
    try:
        resultado = responder_pergunta(dados.pergunta, contexto, override)
    except HTTPException as e:
        with sessao_usuario(usuario["id"]) as s:
            s.execute(text("""INSERT INTO conversas_ia (usuario_id, titulo) VALUES (:u, :t)
                              RETURNING id"""), {"u": usuario["id"], "t": "bloqueada"}).first()
            s.commit()
        raise e
    except RuntimeError as e:
        raise HTTPException(503, str(e))

    # persiste conversa + mensagens (tokens = insumo do painel de custo de IA)
    with sessao_usuario(usuario["id"]) as s:
        cid = s.execute(text("INSERT INTO conversas_ia (usuario_id) VALUES (:u) RETURNING id"),
                        {"u": usuario["id"]}).first()[0]
        s.execute(text("""INSERT INTO mensagens_ia (conversa_id, papel, conteudo)
                          VALUES (:c, 'user', :m)"""), {"c": cid, "m": anonimizar(dados.pergunta)})
        s.execute(text("""INSERT INTO mensagens_ia (conversa_id, papel, conteudo, tokens_entrada,
                          tokens_saida, modelo, guardrail_bloqueado)
                          VALUES (:c, 'model', :m, :ti, :to, :mo, false)"""),
                  {"c": cid, "m": resultado["resposta"], "ti": resultado["tokens_entrada"],
                   "to": resultado["tokens_saida"], "mo": resultado["modelo"]})
        s.commit()
    return {**resultado, "aviso": AVISO_OBRIGATORIO}


# ---- app factory ---------------------------------------------------------------
def criar_app() -> FastAPI:
    app = FastAPI(title="Agência de Investimentos Inteligente",
                  version="0.1.0", docs_url="/docs")

    @app.exception_handler(HTTPException)
    async def erro_http(request, exc: HTTPException):
        return JSONResponse(status_code=exc.status_code,
                            content={"erro": exc.detail, "detalhe": None})

    app.add_middleware(
        CORSMiddleware,
        allow_origins=config().origens_cors.split(","),  # CORS restrito
        allow_credentials=True, allow_methods=["*"], allow_headers=["*"],
    )
    app.include_router(api_v1)
    from .rotas_extras import rotas
    app.include_router(rotas)

    # Cabeçalhos de segurança (OWASP) em toda resposta
    @app.middleware("http")
    async def cabecalhos_seguranca(request, call_next):
        resp = await call_next(request)
        for k, v in {
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "strict-origin-when-cross-origin",
        }.items():
            resp.headers.setdefault(k, v)
        # /docs e /redoc usam Swagger/ReDoc do CDN — precisa liberar script/connect-src
        # só nessas rotas; o resto da API continua com CSP restrita.
        if request.url.path in ("/docs", "/redoc"):
            resp.headers["Content-Security-Policy"] = (
                "default-src 'self'; img-src 'self' data:; "
                "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
                "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
                "connect-src 'self' https://cdn.jsdelivr.net"
            )
        else:
            resp.headers.setdefault(
                "Content-Security-Policy",
                "default-src 'self'; img-src 'self' data:; "
                "style-src 'self' 'unsafe-inline'",
            )
        return resp

    # Rate limit por IP (janela de 1 min; Redis; degrada sem Redis)
    import time as _time

    @app.middleware("http")
    async def limitador(request, call_next):
        if request.url.path.startswith("/v1/"):
            r = _redis()
            if r is not None:
                ip = request.client.host if request.client else "desconhecido"
                chave = f"rl:{ip}:{int(_time.time() // 60)}"
                try:
                    n = r.incr(chave)
                    r.expire(chave, 70)
                    if n > config().rate_limit_por_minuto:
                        return JSONResponse(status_code=429,
                                            content={"erro": "muitas requisições; tente em 1 minuto"})
                except Exception:
                    pass  # Redis fora: não bloqueia o produto (fase-base)
        return await call_next(request)

    return app


app = criar_app()