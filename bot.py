from flask import Flask, request
import requests
import time
import logging

# logging.getLogger("werkzeug").setLevel(logging.ERROR)  # esconde as linhas "POST /webhook 200"

app = Flask(__name__)

EVOLUTION_URL = "http://localhost:8080"
API_KEY = "111122"  # substitua pela sua chave real da Evolution API
IGNORAR = {""}  # números que o bot nunca responde (DDI + DDD + número)

GATILHO = "menu"  # palavra que ativa/reabre o bot
COMANDO_SAIR = "sair"
TRACE = True  # mostra mensagens recebidas no terminal
DEBUG = True  # mostra no terminal o motivo de mensagens ignoradas
EXPIRA_INATIVIDADE = 600  # 10 minutos sem mensagens do usuário

# ======================= DADOS DO CAPS =======================
TELEFONE = "3077-0155"
HORARIO = "Segunda a sexta, das 7h às 17h (não funcionamos aos fins de semana)."
ABRANGENCIA = "Distritos 2, 3 e 4, apenas de Campina Grande."
VISITA_PERNOITE = "9h às 11h e 14h às 16h"

LAUDOS_DISPONIVEL = False  # EDITE: True = laudo disponível, False = não

TRS = {  # EDITE: nome do TR -> True (presente) / False (ausente)
    "Nome do TR 1": True,
    "Nome do TR 2": False,
    "Nome do TR 3": True,
}

DIAS_CONSULTAS = "Informe aqui os dias de consulta."  # EDITE
LEMBRETE_CONSULTA = "Informe aqui como funciona o lembrete."  # EDITE
RECEITAS = "Informe aqui como solicitar/retirar receitas."  # EDITE
AUXILIO_TRANSPORTE = "Informe aqui como solicitar o auxílio."  # EDITE
HORARIOS_MEDICOS = "Informe aqui os horários de médicos e receitas."  # EDITE
HORARIOS_MEDICACAO = "Informe aqui os horários da medicação, incluindo Haldol."  # EDITE
OFICINAS = "Informe aqui o cronograma de oficinas."  # EDITE
LINK_GRUPOS = "Informe aqui o link da comunidade/grupos do WhatsApp."  # EDITE
# ===========================================================================

VOLTAR = "\n\nDigite *0* para voltar ao menu principal."

MENU_PRINCIPAL = (
    "Olá! Seja bem-vindo(a) ao canal de informações do *CAPS III*.\n\n"
    "⚠️ *AVISO IMPORTANTE:* nosso horário de funcionamento é de segunda a sexta, "
    "das 7h às 17h. *Não realizamos agendamentos por aqui* (apenas presencialmente) "
    "e *não atendemos emergências*.\n\n"
    "Como posso ajudar? Digite o número:\n\n"
    "*1* - Acolhimento e unidade\n"
    "*2* - Consultas, laudos e receitas\n"
    "*3* - Equipe e técnico de referência\n"
    "*4* - Medicação e farmácia\n"
    "*5* - Atividades e comunidade\n"
    "*6* - Protocolos e urgência\n\n"
    "Digite *SAIR* para encerrar o atendimento."
)

SUBMENUS = {
    "1": "*Acolhimento e unidade*\n\n1 - Horário de funcionamento\n2 - Localização de abrangência\n3 - Telefone do CAPS" + VOLTAR,
    "2": "*Consultas, laudos e receitas*\n\n1 - Informações sobre laudos\n2 - Lembrete de consulta\n3 - Dias de consultas\n4 - Receitas\n5 - Auxílio transporte" + VOLTAR,
    "3": "*Equipe e técnico de referência*\n\n1 - Lista de TRs (quem está presente)\n2 - Horários de médicos e receitas\n3 - Horário de visitação (pernoite)" + VOLTAR,
    "4": "*Medicação e farmácia*\n\n1 - Horários de medicação" + VOLTAR,
    "5": "*Atividades e comunidade*\n\n1 - Cronograma de oficinas\n2 - Grupos do WhatsApp (comunidade)" + VOLTAR,
    "6": "*Protocolos e urgência*\n\n1 - Emergência psiquiátrica\n2 - Exame de sanidade" + VOLTAR,
}


def lista_trs():
    linhas = ["*Técnicos de referência hoje:*\n"]
    for nome, presente in TRS.items():
        linhas.append(
            ("✅ " if presente else "❌ ")
            + nome
            + (" (presente)" if presente else " (ausente)")
        )
    return "\n".join(linhas) + VOLTAR


def respostas():
    laudo = (
        "✅ Seu laudo está *disponível*. Retire presencialmente no CAPS."
        if LAUDOS_DISPONIVEL
        else "❌ No momento o laudo *não está disponível*. Procure o CAPS presencialmente para mais informações."
    )

    return {
        "1": {
            "1": "*Horário de funcionamento*\n" + HORARIO + VOLTAR,
            "2": "*Localização de abrangência*\n" + ABRANGENCIA + VOLTAR,
            "3": "*Telefone do CAPS*\n" + TELEFONE + VOLTAR,
        },
        "2": {
            "1": "*Informações sobre laudos*\n" + laudo + VOLTAR,
            "2": "*Lembrete de consulta*\n" + LEMBRETE_CONSULTA + VOLTAR,
            "3": "*Dias de consultas*\n" + DIAS_CONSULTAS + VOLTAR,
            "4": "*Receitas*\n" + RECEITAS + VOLTAR,
            "5": "*Auxílio transporte*\n" + AUXILIO_TRANSPORTE + VOLTAR,
        },
        "3": {
            "1": lista_trs(),
            "2": "*Horários de médicos e receitas*\n" + HORARIOS_MEDICOS + VOLTAR,
            "3": "*Horário de visitação (pernoite)*\n" + VISITA_PERNOITE + VOLTAR,
        },
        "4": {
            "1": "*Horários de medicação*\n" + HORARIOS_MEDICACAO + VOLTAR,
        },
        "5": {
            "1": "*Cronograma de oficinas*\n" + OFICINAS + VOLTAR,
            "2": "*Grupos do WhatsApp (comunidade)*\n" + LINK_GRUPOS + VOLTAR,
        },
        "6": {
            "1": (
                "*Emergência psiquiátrica*\n"
                "O CAPS não atende emergências por este canal.\n"
                "🚨 Em situação de risco, ligue *192 (SAMU)* ou vá à unidade de urgência/UPA mais próxima.\n"
                "Se você está passando por sofrimento intenso, o *CVV (188)* atende 24h, de graça."
                + VOLTAR
            ),
            "2": "*Exame de sanidade*\nO CAPS *não realiza* exame de sanidade." + VOLTAR,
        },
    }


# Guarda em qual menu cada pessoa está: (instancia, numero) -> (posição, última atividade).
estado = {}


def posicao_atual(chave):
    item = estado.get(chave)
    if item is None:
        return None

    posicao, ultima_atividade = item

    if time.time() - ultima_atividade >= EXPIRA_INATIVIDADE:
        estado.pop(chave, None)
        return None

    return posicao


def definir(chave, posicao):
    # Toda interação atualiza o horário da última atividade.
    estado[chave] = (posicao, time.time())


def responder(chave, texto):
    """Devolve a resposta ou None quando o bot deve ficar em silêncio."""
    t = texto.lower().strip()

    # SAIR encerra a sessão daquela pessoa, independentemente do menu atual.
    if t == COMANDO_SAIR:
        estado.pop(chave, None)
        return (
            "Atendimento automático encerrado. "
            "Quando precisar, digite *MENU* para começar novamente."
        )

    # MENU inicia ou reabre o atendimento.
    if t == GATILHO:
        definir(chave, "menu")
        return MENU_PRINCIPAL

    tinha_sessao = chave in estado
    atual = posicao_atual(chave)

    # Se a sessão expirou, avisa que é necessário iniciar novamente.
    if atual is None:
        if tinha_sessao:
            return (
                "Seu atendimento foi encerrado por 10 minutos de inatividade. "
                "Digite *MENU* para começar novamente."
            )
        # Se a pessoa ainda não iniciou o bot, não responder às outras mensagens.
        return None

    # Qualquer mensagem recebida durante uma sessão ativa renova os 10 minutos.
    definir(chave, atual)

    # 0 sempre volta ao menu principal.
    if t == "0":
        definir(chave, "menu")
        return MENU_PRINCIPAL

    # Menu principal: opções de 1 a 6 abrem os submenus.
    if atual == "menu":
        if t in SUBMENUS:
            definir(chave, t)
            return SUBMENUS[t]
        return None

    # Dentro de um submenu: só responde a opções válidas.
    resposta = respostas().get(atual, {}).get(t)
    return resposta


processadas = {}  # id da mensagem -> horário
envios = {}  # (instancia, numero) -> lista de horários dos envios


def limite_ok(chave):
    agora = time.time()
    lista = [t for t in envios.get(chave, []) if agora - t < 60]

    if len(lista) >= 50:
        envios[chave] = lista
        return False

    lista.append(agora)
    envios[chave] = lista
    return True


def log(*partes):
    if DEBUG:
        print(*partes)


def texto_da_mensagem(m):
    """Pega o texto, inclusive em mensagem temporária/visualização única."""
    for _ in range(3):
        for envelope in (
            "ephemeralMessage",
            "viewOnceMessage",
            "documentWithCaptionMessage",
        ):
            if envelope in m:
                m = m[envelope].get("message", {})

    return (
        m.get("conversation")
        or m.get("extendedTextMessage", {}).get("text")
    )


@app.route("/webhook", methods=["POST"])
@app.route("/webhook/<path:extra>", methods=["POST"])
def webhook(extra=None):
    dados = request.json or {}
    instancia = dados.get("instance") or "Dri"

    if TRACE and isinstance(dados.get("data"), dict):
        k = dados["data"].get("key") or {}
        rj = k.get("remoteJid", "")

        if rj and not rj.endswith("@g.us") and rj != "status@broadcast":
            try:
                t0 = int(dados["data"].get("messageTimestamp"))
                if t0 > 10**12:
                    t0 //= 1000
                idade0 = int(time.time() - t0)
            except (TypeError, ValueError):
                idade0 = None

            # Só mostra mensagens recentes (o histórico sincronizado fica em silêncio).
            if idade0 is None or idade0 <= 600:
                print(
                    "CHEGOU:",
                    dados.get("event"),
                    "|",
                    rj,
                    "| fromMe:",
                    k.get("fromMe"),
                    "| há",
                    idade0,
                    "s | alt:",
                    k.get("remoteJidAlt"),
                )

    evento = str(dados.get("event", "")).lower().replace("_", ".")
    if evento != "messages.upsert":
        return "ok"

    msg = dados.get("data", {})
    key = msg.get("key", {})

    # Não responde às próprias mensagens enviadas pelo bot.
    if key.get("fromMe"):
        return "ok"

    remoto = key.get("remoteJid", "")

    # Contato no formato novo (@lid): usa o telefone real, se a Evolution mandou.
    if remoto.endswith("@lid"):
        alt = key.get("remoteJidAlt") or ""
        if alt.endswith("@s.whatsapp.net"):
            remoto = alt
        else:
            log("Aviso: contato @lid sem telefone real. key =", key)

    if remoto.endswith("@s.whatsapp.net"):
        numero = remoto.split("@")[0]
        destino = numero
    elif remoto.endswith("@lid"):
        numero = remoto.split("@")[0]
        destino = remoto
    else:
        return "ok"  # grupos, status e listas: silêncio total

    # Não processar duas vezes a mesma mensagem.
    msg_id = key.get("id")
    if msg_id in processadas:
        log("Ignorada (duplicada)")
        return "ok"

    if len(processadas) > 5000:
        processadas.clear()

    processadas[msg_id] = time.time()

    # Ignorar mensagens antigas recebidas como histórico sincronizado.
    # Isso não expira a sessão do usuário; apenas evita responder a mensagens antigas.
    try:
        ts = int(msg.get("messageTimestamp"))
        if ts > 10**12:  # veio em milissegundos
            ts //= 1000

        idade = time.time() - ts

        if idade > 60:
            if idade <= 600:
                log("Ignorada (antiga: %d segundos)" % idade)
            return "ok"

        if idade < -60:
            log(
                "Ignorada (data no futuro: o relógio do PC está errado?)",
                int(idade),
            )
            return "ok"

    except (TypeError, ValueError):
        log("Ignorada (sem horário)")
        return "ok"

    if numero in IGNORAR:
        print("Ignorada: o número", numero, "está na lista IGNORAR do bot.py")
        return "ok"

    texto = texto_da_mensagem(msg.get("message", {}))

    if not texto:
        log(
            "Ignorada (sem texto; tipos:",
            list(msg.get("message", {}).keys()),
            ")",
        )
        return "ok"

    chave = (instancia, numero)
    resposta = responder(chave, texto)

    if not resposta:
        if "menu" in texto.lower():
            log(
                "Sem resposta (parecia menu, mas não é igual):",
                repr(texto[:30]),
            )
        return "ok"

    print("NUMERO:", numero, "| TEXTO:", texto)

    if not limite_ok(chave):
        print("Ignorada (limite de respostas por minuto):", numero)
        return "ok"

    try:
        r = requests.post(
            f"{EVOLUTION_URL}/message/sendText/{instancia}",
            headers={"apikey": API_KEY},
            json={"number": destino, "text": resposta},
            timeout=15,
        )
        print("ENVIO:", r.status_code, r.text[:200])

    except requests.RequestException as erro:
        print("ERRO AO ENVIAR MENSAGEM:", erro)

    return "ok"


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
