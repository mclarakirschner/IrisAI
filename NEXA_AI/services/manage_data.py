"""Camada de dados do salão: catálogo, disponibilidade e agendamentos.

As funções públicas sem prefixo "_" que retornam ``dict`` são as ferramentas
expostas à assistente (Gemini). Mantenha os docstrings claros: o modelo os usa
para decidir quando e como chamar cada ferramenta.

Os dados ficam em ``data/agendamentos.json`` (criado automaticamente).
"""
from __future__ import annotations

import json
import os
import re
import tempfile
import threading
import unicodedata
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

try:
    from zoneinfo import ZoneInfo

    FUSO = ZoneInfo("America/Sao_Paulo")
except Exception:  # sistemas sem base de fusos (ex.: Windows sem tzdata)
    FUSO = timezone(timedelta(hours=-3))

# --------------------------------------------------------------------------- #
# Identidade e regras do negócio  (edite aqui para personalizar)
# --------------------------------------------------------------------------- #
SALAO_NOME = "Ateliê Íris"
ASSISTENTE_NOME = "Íris"

ABERTURA = time(9, 0)
FECHAMENTO = time(19, 0)
PASSO_MIN = 30                      # intervalo entre horários oferecidos
DIAS_ABERTOS = (1, 2, 3, 4, 5)      # terça (1) a sábado (5); segunda = 0
HORARIO_TEXTO = "Terça a sábado, das 9h às 19h"

SERVICOS = {
    "corte-feminino": {"nome": "Corte feminino", "duracao_min": 60, "preco": 120.0},
    "corte-masculino": {"nome": "Corte masculino", "duracao_min": 30, "preco": 70.0},
    "escova": {"nome": "Escova modelada", "duracao_min": 60, "preco": 80.0},
    "hidratacao": {"nome": "Hidratação profunda", "duracao_min": 60, "preco": 130.0},
    "coloracao": {"nome": "Coloração", "duracao_min": 120, "preco": 260.0},
    "mechas": {"nome": "Mechas e luzes", "duracao_min": 180, "preco": 480.0},
    "manicure": {"nome": "Manicure", "duracao_min": 60, "preco": 50.0},
    "pedicure": {"nome": "Pedicure", "duracao_min": 60, "preco": 60.0},
    "sobrancelha": {"nome": "Design de sobrancelha", "duracao_min": 30, "preco": 55.0},
    "maquiagem": {"nome": "Maquiagem social", "duracao_min": 60, "preco": 180.0},
}

PROFISSIONAIS = {
    "Helena": {
        "funcao": "Cabelo e coloração",
        "servicos": ["corte-feminino", "corte-masculino", "escova", "hidratacao", "coloracao", "mechas"],
    },
    "Rafael": {
        "funcao": "Cortes e escova",
        "servicos": ["corte-masculino", "corte-feminino", "escova"],
    },
    "Camila": {
        "funcao": "Unhas e sobrancelhas",
        "servicos": ["manicure", "pedicure", "sobrancelha"],
    },
    "Beatriz": {
        "funcao": "Maquiagem e finalização",
        "servicos": ["maquiagem", "sobrancelha", "escova"],
    },
}

# --------------------------------------------------------------------------- #
# Armazenamento
# --------------------------------------------------------------------------- #
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
ARQUIVO = DATA_DIR / "agendamentos.json"
_TRAVA = threading.RLock()


def agora() -> datetime:
    """Data e hora atuais no fuso de Brasília."""
    return datetime.now(FUSO)


def _agora_local() -> datetime:
    return agora().replace(tzinfo=None)


def _ler() -> list[dict]:
    with _TRAVA:
        if not ARQUIVO.exists():
            return []
        try:
            return json.loads(ARQUIVO.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            ARQUIVO.replace(ARQUIVO.with_suffix(".corrompido.json"))
            return []


def _gravar(registros: list[dict]) -> None:
    with _TRAVA:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            "w", dir=DATA_DIR, suffix=".tmp", delete=False, encoding="utf-8"
        ) as tmp:
            json.dump(registros, tmp, ensure_ascii=False, indent=2)
        os.replace(tmp.name, ARQUIVO)


# --------------------------------------------------------------------------- #
# Utilitários
# --------------------------------------------------------------------------- #
def _norm(texto: str) -> str:
    base = unicodedata.normalize("NFD", str(texto).strip().lower())
    return "".join(c for c in base if unicodedata.category(c) != "Mn")


def _parse_data(valor: str) -> date:
    try:
        return datetime.strptime(str(valor).strip(), "%d/%m/%Y").date()
    except ValueError:
        raise ValueError("Data inválida. Use o formato DD/MM/AAAA.") from None


def _parse_hora(valor: str) -> time:
    try:
        return datetime.strptime(str(valor).strip(), "%H:%M").time()
    except ValueError:
        raise ValueError("Horário inválido. Use o formato HH:MM, em 24 horas.") from None


def _telefone(valor: str) -> str | None:
    digitos = re.sub(r"\D", "", str(valor))
    if digitos.startswith("55") and len(digitos) in (12, 13):
        digitos = digitos[2:]
    return digitos if len(digitos) in (10, 11) else None


def _buscar_servico(termo: str):
    t = _norm(termo)
    if not t:
        return None, "Informe o serviço desejado."
    for sid, s in SERVICOS.items():
        if t == sid or t == _norm(s["nome"]):
            return sid, None
    candidatos = [
        sid for sid, s in SERVICOS.items()
        if t in _norm(s["nome"]) or _norm(s["nome"]) in t or t in sid
    ]
    if len(candidatos) == 1:
        return candidatos[0], None
    if not candidatos:
        nomes = ", ".join(s["nome"] for s in SERVICOS.values())
        return None, f"Serviço não encontrado. Serviços disponíveis: {nomes}."
    nomes = ", ".join(SERVICOS[c]["nome"] for c in candidatos)
    return None, f"Mais de um serviço corresponde ao pedido: {nomes}. Qual deles?"


def _buscar_profissional(nome: str) -> str | None:
    n = _norm(nome)
    for p in PROFISSIONAIS:
        if _norm(p) == n or _norm(p).startswith(n):
            return p
    return None


def _profissionais_do_servico(sid: str) -> list[str]:
    return [p for p, d in PROFISSIONAIS.items() if sid in d["servicos"]]


def _inicio(r: dict) -> datetime:
    return datetime.strptime(f"{r['data']} {r['hora']}", "%d/%m/%Y %H:%M")


def _fim(r: dict) -> datetime:
    return _inicio(r) + timedelta(minutes=int(r["duracao_min"]))


def _livre(prof: str, ini: datetime, fim: datetime, registros: list[dict], ignorar: str | None = None) -> bool:
    for r in registros:
        if r["status"] != "agendado" or r["profissional"] != prof or r["id"] == ignorar:
            continue
        if ini < _fim(r) and _inicio(r) < fim:
            return False
    return True


def _motivo_invalido(d: date, t: time, duracao: int) -> str | None:
    """Retorna o motivo pelo qual o horário não pode ser usado, ou None se estiver ok."""
    if d.weekday() not in DIAS_ABERTOS:
        return f"O salão não abre nesse dia. Funcionamento: {HORARIO_TEXTO}."
    ini = datetime.combine(d, t)
    fim = ini + timedelta(minutes=duracao)
    if t < ABERTURA or fim > datetime.combine(d, FECHAMENTO):
        return (
            f"Esse horário fica fora do funcionamento ({HORARIO_TEXTO}). "
            f"O atendimento dura {duracao} minutos e precisa terminar até as {FECHAMENTO:%H:%M}."
        )
    if t.minute % PASSO_MIN != 0:
        return f"Os horários são oferecidos de {PASSO_MIN} em {PASSO_MIN} minutos (ex.: 14:00 ou 14:30)."
    if ini <= _agora_local():
        return "Esse horário já passou."
    return None


def _publico(r: dict) -> dict:
    """Versão do registro para a assistente: telefone mascarado."""
    return {
        "codigo": r["id"],
        "cliente": r["cliente"],
        "telefone_final": r["telefone"][-4:],
        "servico": r["servico"],
        "profissional": r["profissional"],
        "data": r["data"],
        "horario": r["hora"],
        "duracao_min": r["duracao_min"],
        "valor": f"R$ {r['preco']:.2f}".replace(".", ","),
        "status": status_exibicao(r),
    }


def _localizar(registros: list[dict], codigo: str, telefone: str):
    """Localiza um agendamento confirmando a identidade pelo telefone."""
    cod = str(codigo).strip().upper()
    tel = _telefone(telefone)
    if not cod:
        return None, "Informe o código do agendamento."
    if not tel:
        return None, "Informe o telefone com DDD usado no agendamento."
    for r in registros:
        if r["id"] == cod:
            if r["telefone"] != tel:
                return None, "O telefone informado não corresponde a esse agendamento."
            return r, None
    return None, f"Nenhum agendamento encontrado com o código {cod}."


# --------------------------------------------------------------------------- #
# Consultas para a interface
# --------------------------------------------------------------------------- #
def status_exibicao(r: dict) -> str:
    """'agendado', 'concluido' (já passou) ou 'cancelado'."""
    if r["status"] == "cancelado":
        return "cancelado"
    return "concluido" if _fim(r) < _agora_local() else "agendado"


def listar_agendamentos() -> list[dict]:
    """Todos os agendamentos, ordenados por data e horário (uso da interface)."""
    return sorted(_ler(), key=_inicio)


# --------------------------------------------------------------------------- #
# Ferramentas da assistente
# --------------------------------------------------------------------------- #
def listar_servicos() -> dict:
    """Lista os serviços do salão com duração, preço e profissionais, e o horário de funcionamento.

    Use quando a cliente quiser conhecer serviços, valores, durações ou a equipe.
    """
    return {
        "sucesso": True,
        "funcionamento": HORARIO_TEXTO,
        "servicos": [
            {
                "nome": s["nome"],
                "duracao_min": s["duracao_min"],
                "valor": f"R$ {s['preco']:.2f}".replace(".", ","),
                "profissionais": _profissionais_do_servico(sid),
            }
            for sid, s in SERVICOS.items()
        ],
    }


def verificar_disponibilidade(servico: str, data: str, profissional: str = "") -> dict:
    """Mostra os horários livres para um serviço em uma data.

    Args:
        servico: Nome do serviço (ex.: "Corte feminino", "Manicure").
        data: Data no formato DD/MM/AAAA.
        profissional: Opcional. Nome da profissional ou do profissional, para filtrar.
    """
    sid, erro = _buscar_servico(servico)
    if erro:
        return {"sucesso": False, "erro": erro}
    try:
        d = _parse_data(data)
    except ValueError as exc:
        return {"sucesso": False, "erro": str(exc)}
    if d.weekday() not in DIAS_ABERTOS:
        return {"sucesso": False, "erro": f"O salão não abre nesse dia. Funcionamento: {HORARIO_TEXTO}."}
    if d < agora().date():
        return {"sucesso": False, "erro": "Essa data já passou."}

    s = SERVICOS[sid]
    profissionais = _profissionais_do_servico(sid)
    if profissional.strip():
        escolhido = _buscar_profissional(profissional)
        if not escolhido or escolhido not in profissionais:
            return {
                "sucesso": False,
                "erro": f"Esse serviço é realizado por: {', '.join(profissionais)}.",
            }
        profissionais = [escolhido]

    registros = _ler()
    duracao = timedelta(minutes=s["duracao_min"])
    horarios: dict[str, list[str]] = {}
    for prof in profissionais:
        livres = []
        cursor = datetime.combine(d, ABERTURA)
        limite = datetime.combine(d, FECHAMENTO)
        while cursor + duracao <= limite:
            if cursor > _agora_local() and _livre(prof, cursor, cursor + duracao, registros):
                livres.append(cursor.strftime("%H:%M"))
            cursor += timedelta(minutes=PASSO_MIN)
        horarios[prof] = livres

    if not any(horarios.values()):
        return {
            "sucesso": True,
            "disponivel": False,
            "mensagem": "Não há horários livres nessa data. Sugira outra data.",
        }
    return {
        "sucesso": True,
        "disponivel": True,
        "servico": s["nome"],
        "data": d.strftime("%d/%m/%Y"),
        "duracao_min": s["duracao_min"],
        "valor": f"R$ {s['preco']:.2f}".replace(".", ","),
        "horarios_por_profissional": horarios,
    }


def agendar_atendimento(
    cliente: str,
    telefone: str,
    servico: str,
    data: str,
    hora: str,
    profissional: str = "",
) -> dict:
    """Cria um agendamento. Chame somente depois de a cliente confirmar o resumo.

    Args:
        cliente: Nome da cliente.
        telefone: Telefone com DDD (10 ou 11 dígitos).
        servico: Nome do serviço.
        data: Data no formato DD/MM/AAAA.
        hora: Horário de início no formato HH:MM (24 horas).
        profissional: Opcional. Se vazio, o sistema escolhe quem estiver livre.
    """
    nome = " ".join(str(cliente).split())
    if len(nome) < 2:
        return {"sucesso": False, "erro": "Informe o nome da cliente."}
    tel = _telefone(telefone)
    if not tel:
        return {"sucesso": False, "erro": "Telefone inválido. Informe com DDD (10 ou 11 dígitos)."}
    sid, erro = _buscar_servico(servico)
    if erro:
        return {"sucesso": False, "erro": erro}
    try:
        d, t = _parse_data(data), _parse_hora(hora)
    except ValueError as exc:
        return {"sucesso": False, "erro": str(exc)}

    s = SERVICOS[sid]
    motivo = _motivo_invalido(d, t, s["duracao_min"])
    if motivo:
        return {"sucesso": False, "erro": motivo}

    profissionais = _profissionais_do_servico(sid)
    if profissional.strip():
        escolhido = _buscar_profissional(profissional)
        if not escolhido or escolhido not in profissionais:
            return {"sucesso": False, "erro": f"Esse serviço é realizado por: {', '.join(profissionais)}."}
        profissionais = [escolhido]

    ini = datetime.combine(d, t)
    fim = ini + timedelta(minutes=s["duracao_min"])
    with _TRAVA:
        registros = _ler()
        alocada = next((p for p in profissionais if _livre(p, ini, fim, registros)), None)
        if not alocada:
            return {
                "sucesso": False,
                "erro": "Esse horário não está mais disponível. Use verificar_disponibilidade para oferecer alternativas.",
            }
        numeros = [int(r["id"][2:]) for r in registros if re.fullmatch(r"AG\d+", r["id"])]
        novo = {
            "id": f"AG{(max(numeros) + 1 if numeros else 1):04d}",
            "cliente": nome,
            "telefone": tel,
            "servico_id": sid,
            "servico": s["nome"],
            "profissional": alocada,
            "data": d.strftime("%d/%m/%Y"),
            "hora": t.strftime("%H:%M"),
            "duracao_min": s["duracao_min"],
            "preco": s["preco"],
            "status": "agendado",
            "criado_em": agora().isoformat(timespec="seconds"),
        }
        registros.append(novo)
        _gravar(registros)
    return {"sucesso": True, "agendamento": _publico(novo)}


def consultar_agendamentos(codigo: str = "", telefone: str = "") -> dict:
    """Consulta agendamentos pelo código ou pelo telefone da cliente.

    Args:
        codigo: Opcional. Código do agendamento (ex.: AG0012).
        telefone: Opcional. Telefone com DDD usado nos agendamentos.
    """
    cod = str(codigo).strip().upper()
    tel = _telefone(telefone) if telefone else None
    if not cod and not tel:
        return {"sucesso": False, "erro": "Informe o código do agendamento ou o telefone com DDD."}
    encontrados = [
        r for r in listar_agendamentos()
        if (cod and r["id"] == cod) or (tel and r["telefone"] == tel)
    ]
    if not encontrados:
        return {"sucesso": True, "total": 0, "mensagem": "Nenhum agendamento encontrado."}
    return {"sucesso": True, "total": len(encontrados), "agendamentos": [_publico(r) for r in encontrados[-10:]]}


def cancelar_agendamento(codigo: str, telefone: str) -> dict:
    """Cancela um agendamento futuro. Exige o código e o telefone para confirmar a identidade.

    Args:
        codigo: Código do agendamento (ex.: AG0012).
        telefone: Telefone com DDD usado no agendamento.
    """
    with _TRAVA:
        registros = _ler()
        r, erro = _localizar(registros, codigo, telefone)
        if erro:
            return {"sucesso": False, "erro": erro}
        if r["status"] == "cancelado":
            return {"sucesso": False, "erro": "Esse agendamento já está cancelado."}
        if _inicio(r) <= _agora_local():
            return {"sucesso": False, "erro": "Esse atendimento já ocorreu e não pode ser cancelado."}
        r["status"] = "cancelado"
        r["cancelado_em"] = agora().isoformat(timespec="seconds")
        _gravar(registros)
    return {"sucesso": True, "agendamento": _publico(r)}


def remarcar_agendamento(codigo: str, telefone: str, nova_data: str, nova_hora: str) -> dict:
    """Muda a data e o horário de um agendamento, mantendo serviço e profissional.

    Args:
        codigo: Código do agendamento (ex.: AG0012).
        telefone: Telefone com DDD usado no agendamento.
        nova_data: Nova data no formato DD/MM/AAAA.
        nova_hora: Novo horário no formato HH:MM (24 horas).
    """
    try:
        d, t = _parse_data(nova_data), _parse_hora(nova_hora)
    except ValueError as exc:
        return {"sucesso": False, "erro": str(exc)}
    with _TRAVA:
        registros = _ler()
        r, erro = _localizar(registros, codigo, telefone)
        if erro:
            return {"sucesso": False, "erro": erro}
        if r["status"] != "agendado" or _inicio(r) <= _agora_local():
            return {"sucesso": False, "erro": "Só é possível remarcar atendimentos futuros e ativos."}
        motivo = _motivo_invalido(d, t, int(r["duracao_min"]))
        if motivo:
            return {"sucesso": False, "erro": motivo}
        ini = datetime.combine(d, t)
        fim = ini + timedelta(minutes=int(r["duracao_min"]))
        if not _livre(r["profissional"], ini, fim, registros, ignorar=r["id"]):
            return {
                "sucesso": False,
                "erro": "Esse horário não está disponível com a mesma profissional. Use verificar_disponibilidade.",
            }
        r["data"], r["hora"] = d.strftime("%d/%m/%Y"), t.strftime("%H:%M")
        r["remarcado_em"] = agora().isoformat(timespec="seconds")
        _gravar(registros)
    return {"sucesso": True, "agendamento": _publico(r)}