"""
Templates de Cronograma para Casamentos.

Cada template é uma lista de eventos pré-definidos com offset em dias
antes da data do casamento. Usado na criação de um Wedding para
popular automaticamente o calendário.

Referência: UC08, Sprint 4
"""

from typing import Any

from apps.core.exceptions import BusinessRuleViolation


# ── Template: Religioso 12 meses ────────────────────────────────────────

RELIGIOUS_12M_TEMPLATE: list[dict[str, Any]] = [
    {
        "title": "Definir local da cerimônia",
        "event_type": "reuniao",
        "offset_days": 365,
    },
    {
        "title": "Contratar celebrante",
        "event_type": "reuniao",
        "offset_days": 330,
    },
    {
        "title": "Prova do vestido de noiva",
        "event_type": "visita",
        "offset_days": 300,
    },
    {
        "title": "Reunião com cerimonial",
        "event_type": "reuniao",
        "offset_days": 270,
    },
    {
        "title": "Contratar músicos/banda",
        "event_type": "reuniao",
        "offset_days": 240,
    },
    {
        "title": "Degustação do buffet",
        "event_type": "degustacao",
        "offset_days": 180,
    },
    {
        "title": "Escolher convite",
        "event_type": "outro",
        "offset_days": 150,
    },
    {
        "title": "Prova de cabelo e maquiagem",
        "event_type": "visita",
        "offset_days": 90,
    },
    {
        "title": "Ensaio geral da cerimônia",
        "event_type": "visita",
        "offset_days": 30,
    },
    {
        "title": "Reunião final com fornecedores",
        "event_type": "reuniao",
        "offset_days": 7,
    },
]

# ── Template: Praia 6 meses ─────────────────────────────────────────────

BEACH_6M_TEMPLATE: list[dict[str, Any]] = [
    {
        "title": "Definir local na praia",
        "event_type": "visita",
        "offset_days": 180,
    },
    {
        "title": "Contratar celebrante",
        "event_type": "reuniao",
        "offset_days": 160,
    },
    {
        "title": "Prova do vestido de noiva",
        "event_type": "visita",
        "offset_days": 150,
    },
    {
        "title": "Degustação do buffet",
        "event_type": "degustacao",
        "offset_days": 120,
    },
    {
        "title": "Escolher decoração praiana",
        "event_type": "outro",
        "offset_days": 90,
    },
    {
        "title": "Reunião com cerimonial",
        "event_type": "reuniao",
        "offset_days": 60,
    },
    {
        "title": "Ensaio geral",
        "event_type": "visita",
        "offset_days": 14,
    },
    {
        "title": "Reunião final com fornecedores",
        "event_type": "reuniao",
        "offset_days": 7,
    },
]

# ── Template: Civil + Buffet 3 meses ────────────────────────────────────

CIVIL_BUFFET_3M_TEMPLATE: list[dict[str, Any]] = [
    {
        "title": "Contratar celebrante",
        "event_type": "reuniao",
        "offset_days": 90,
    },
    {
        "title": "Definir local do buffet",
        "event_type": "visita",
        "offset_days": 75,
    },
    {
        "title": "Degustação do buffet",
        "event_type": "degustacao",
        "offset_days": 60,
    },
    {
        "title": "Escolher decoração",
        "event_type": "outro",
        "offset_days": 45,
    },
    {
        "title": "Reunião com cerimonial",
        "event_type": "reuniao",
        "offset_days": 30,
    },
    {
        "title": "Ensaio geral",
        "event_type": "visita",
        "offset_days": 7,
    },
    {
        "title": "Reunião final",
        "event_type": "reuniao",
        "offset_days": 3,
    },
]

# ── Registry ────────────────────────────────────────────────────────────

TEMPLATES: dict[str, list[dict[str, Any]]] = {
    "religious_12m": RELIGIOUS_12M_TEMPLATE,
    "beach_6m": BEACH_6M_TEMPLATE,
    "civil_buffet_3m": CIVIL_BUFFET_3M_TEMPLATE,
}

TEMPLATE_CHOICES: list[str] = list(TEMPLATES.keys())


def get_template_events(template_name: str) -> list[dict[str, Any]]:
    """
    Retorna a lista de eventos pré-definidos do template solicitado.

    Raises:
        BusinessRuleViolation: Se o template solicitado não for encontrado.
    """
    template = TEMPLATES.get(template_name)
    if template is None:
        raise BusinessRuleViolation(
            detail=(
                f"Template '{template_name}' não encontrado. "
                f"Opções disponíveis: {', '.join(TEMPLATE_CHOICES)}"
            ),
            code="template_not_found",
        )
    return [dict(e) for e in template]


# ── Checklists Operacionais por Template ────────────────────────────────

DEFAULT_CHECKLIST_TEMPLATES: list[dict[str, Any]] = [
    {
        "title": "Definir local da cerimônia e recepção",
        "description": "Visitar espaços, checar alvarás, infraestrutura e capacidade de convidados.",
        "priority": "HIGH",
        "offset_days": 300,
    },
    {
        "title": "Contratar serviço de buffet e bebidas",
        "description": "Definir cardápio, realizar degustação e fechar contrato de alimentação.",
        "priority": "HIGH",
        "offset_days": 240,
    },
    {
        "title": "Contratar equipe de fotografia e vídeo",
        "description": "Selecionar fotógrafos e cinegrafistas com o estilo visual desejado pelo casal.",
        "priority": "HIGH",
        "offset_days": 210,
    },
    {
        "title": "Escolher decoração, flores e iluminação",
        "description": "Desenvolver projeto cenográfico e aprovar plantas de layout.",
        "priority": "MEDIUM",
        "offset_days": 180,
    },
    {
        "title": "Degustação de doces, bolo e sobremesas",
        "description": "Aprovar doces finos, sabores de bolo e mesa de café.",
        "priority": "MEDIUM",
        "offset_days": 120,
    },
    {
        "title": "Escolher e enviar convites aos convidados",
        "description": "Enviar Save the Date prévio e convites com link de confirmação RSVP.",
        "priority": "MEDIUM",
        "offset_days": 90,
    },
    {
        "title": "Provas finais de cabelo, maquiagem e trajes",
        "description": "Realizar teste de maquiagem, penteado e ajustes finais no vestido e terno.",
        "priority": "MEDIUM",
        "offset_days": 30,
    },
    {
        "title": "Elaborar roteiro minucioso do grande dia",
        "description": "Mapear minuto a minuto os horários de montagem, cerimônia e recepção.",
        "priority": "URGENT",
        "offset_days": 15,
    },
    {
        "title": "Reunião de alinhamento final com todos os fornecedores",
        "description": "Confirmar horários de montagem, entregas de materiais e contatos de emergência.",
        "priority": "URGENT",
        "offset_days": 7,
    },
]

RELIGIOUS_12M_CHECKLIST: list[dict[str, Any]] = [
    {
        "title": "Reservar igreja e confirmar datas disponíveis",
        "description": "Verificar normas da paróquia, taxa de reserva e regras de decoração e música.",
        "priority": "HIGH",
        "offset_days": 365,
    },
    {
        "title": "Contratar celebrante e confirmar documentação religiosa",
        "description": "Alinhar certidões exigidas, curso de noivos e roteiro litúrgico.",
        "priority": "HIGH",
        "offset_days": 330,
    },
    {
        "title": "Escolher e contratar espaço da recepção",
        "description": "Confirmar capacidade, horários permitidos e infraestrutura elétrica.",
        "priority": "HIGH",
        "offset_days": 300,
    },
    {
        "title": "Contratar buffet, foto/vídeo e música da cerimônia",
        "description": "Fechar contratos principais para garantir disponibilidade de agenda.",
        "priority": "HIGH",
        "offset_days": 240,
    },
    {
        "title": "Iniciar provas do vestido e escolha dos trajes",
        "description": "Agendar primeira prova e definir trajes de padrinhos e daminhas.",
        "priority": "MEDIUM",
        "offset_days": 210,
    },
    {
        "title": "Aprovar decoração da cerimônia e da recepção",
        "description": "Validar flores permitidas na igreja e projeto cenográfico do salão.",
        "priority": "MEDIUM",
        "offset_days": 180,
    },
    {
        "title": "Realizar degustação de buffet, bolo e doces",
        "description": "Consolidar cardápio final, restrições alimentares e bebidas.",
        "priority": "MEDIUM",
        "offset_days": 150,
    },
    {
        "title": "Enviar convites oficiais e acompanhar RSVP",
        "description": "Incluir endereço da igreja, recepção e prazo limite de confirmação.",
        "priority": "MEDIUM",
        "offset_days": 90,
    },
    {
        "title": "Realizar ensaio geral do cortejo",
        "description": "Organizar ordem de entrada, músicas e posicionamento no altar.",
        "priority": "URGENT",
        "offset_days": 30,
    },
    {
        "title": "Reunião final de alinhamento com fornecedores",
        "description": "Revisar roteiro minuto a minuto, montagem e contatos de emergência.",
        "priority": "URGENT",
        "offset_days": 7,
    },
]

BEACH_6M_CHECKLIST: list[dict[str, Any]] = [
    {
        "title": "Confirmar local na praia e autorizações legais",
        "description": "Checar alvará municipal, tábua de marés e acessibilidade para convidados.",
        "priority": "HIGH",
        "offset_days": 180,
    },
    {
        "title": "Definir plano B contra chuva e vento",
        "description": "Prever tendas estruturadas ou salão coberto adjacente com prazo de acionamento.",
        "priority": "URGENT",
        "offset_days": 160,
    },
    {
        "title": "Contratar celebrante, buffet e equipe de foto/vídeo",
        "description": "Priorizar fornecedores com experiência em eventos ao ar livre e litoral.",
        "priority": "HIGH",
        "offset_days": 150,
    },
    {
        "title": "Escolher trajes leves e calçados adequados",
        "description": "Definir tecidos arejados e orientar convidados sobre dress code praiano.",
        "priority": "MEDIUM",
        "offset_days": 120,
    },
    {
        "title": "Planejar hospedagem e logística de transporte",
        "description": "Negociar bloqueio de quartos próximos e traslados para convidados de fora.",
        "priority": "MEDIUM",
        "offset_days": 100,
    },
    {
        "title": "Aprovar decoração resistente à brisa marítima",
        "description": "Selecionar arranjos, iluminação cênica e mobiliário adequado à areia.",
        "priority": "MEDIUM",
        "offset_days": 90,
    },
    {
        "title": "Realizar ensaio no horário previsto do pôr do sol",
        "description": "Validar luz natural, posicionamento do som e fluxo de convidados.",
        "priority": "URGENT",
        "offset_days": 14,
    },
    {
        "title": "Reunião final de montagem e checagem meteorológica",
        "description": "Confirmar entrega de tendas, gerador, kit conforto e roteiro do dia.",
        "priority": "URGENT",
        "offset_days": 7,
    },
]

CIVIL_BUFFET_3M_CHECKLIST: list[dict[str, Any]] = [
    {
        "title": "Separar documentação e dar entrada no cartório",
        "description": "Confirmar certidões atualizadas, testemunhas e regime de bens.",
        "priority": "URGENT",
        "offset_days": 90,
    },
    {
        "title": "Reservar espaço e fechar contrato do buffet",
        "description": "Validar capacidade, pacote de bebidas e horários do evento.",
        "priority": "HIGH",
        "offset_days": 75,
    },
    {
        "title": "Definir trajes e fotografia do civil e recepção",
        "description": "Agendar ajustes rápidos e confirmar cobertura do cartório ao brinde.",
        "priority": "HIGH",
        "offset_days": 60,
    },
    {
        "title": "Realizar degustação e definir bolo e doces",
        "description": "Fechar cardápio enxuto e opções para restrições alimentares.",
        "priority": "MEDIUM",
        "offset_days": 45,
    },
    {
        "title": "Enviar convites digitais e confirmar lista final",
        "description": "Coletar RSVP rápido para fechar o número exato com o buffet.",
        "priority": "MEDIUM",
        "offset_days": 30,
    },
    {
        "title": "Confirmar horários finais no cartório e decoração",
        "description": "Revisar documentos das testemunhas e arranjos da recepção.",
        "priority": "URGENT",
        "offset_days": 7,
    },
    {
        "title": "Alinhamento final com buffet e cronograma do dia",
        "description": "Confirmar chegada da equipe, mesas, som ambiente e pagamentos pendentes.",
        "priority": "URGENT",
        "offset_days": 3,
    },
]

CHECKLIST_TEMPLATES: dict[str, list[dict[str, Any]]] = {
    "religious_12m": RELIGIOUS_12M_CHECKLIST,
    "beach_6m": BEACH_6M_CHECKLIST,
    "civil_buffet_3m": CIVIL_BUFFET_3M_CHECKLIST,
}


def get_template_checklist_items(template_name: str | None) -> list[dict[str, Any]]:
    """Retorna os itens iniciais de checklist correspondentes ao template.

    Quando ``template_name`` é ``None`` ou vazio, retorna o conjunto padrão.
    Quando informado um nome inexistente, lança ``BusinessRuleViolation``
    com código ``template_not_found`` (BR-W-TMPL-01).
    """
    if not template_name:
        return [dict(item) for item in DEFAULT_CHECKLIST_TEMPLATES]

    template = CHECKLIST_TEMPLATES.get(template_name)
    if template is None:
        raise BusinessRuleViolation(
            detail=(
                f"Template '{template_name}' não encontrado. "
                f"Opções disponíveis: {', '.join(TEMPLATE_CHOICES)}"
            ),
            code="template_not_found",
        )
    return [dict(item) for item in template]
