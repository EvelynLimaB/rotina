DOMAIN = "rotina"
PLATFORMS = ["number", "datetime", "text", "select"]

# key -> (nome, min, max, step, unidade)
NUMBERS = {
    "agua_hoje": ("agua hoje", 0, 8000, 1, "ml"),
    "agua_copo": ("volume do copo", 50, 1000, 10, "ml"),
    "meta_agua": ("meta de agua", 500, 5000, 100, "ml"),
    "intervalo_agua": ("intervalo da agua", 30, 180, 15, "min"),
    "dente_hoje": ("escovadas hoje", 0, 10, 1, None),
    "corrente_dente": ("corrente de escovacao", 0, 9999, 1, "dias"),
    "recorde_dente": ("recorde de escovacao", 0, 9999, 1, "dias"),
    "folgas_usadas": ("folgas usadas", 0, 7, 1, None),
    "ultima_recuperacao": ("ultima recuperacao", 0, 999, 1, "dias"),
    "duracao_banho": ("duracao do banho", 1, 180, 1, "min"),
    "intervalo_cabelo": ("intervalo do cabelo", 1, 14, 1, "dias"),
    "estudo_minutos_semana": ("minutos de estudo na semana", 0, 99999, 1, "min"),
}

# entidades de texto: key -> nome
TEXTS = {
    "ultimo_evento_banho": "ultimo evento de banho",
    "estudo_area_ativa": "area de estudo ativa",
}

# entidades de data/hora: key -> nome
DATETIMES = {
    "ultima_agua": "ultima agua",
    "ultimo_aviso_agua": "ultimo aviso de agua",
    "agua_dia": "dia do registro de agua",
    "inicio_dia": "inicio do dia logico",
    "ultima_escovada": "ultima escovada",
    "semana_ref": "semana de referencia",
    "ultima_corrente_dia": "ultimo dia da corrente",
    "ultimo_banho": "ultimo banho",
    "ultimo_cabelo": "ultimo cabelo",
    "hora_banho": "horario do banho",
    "banho_inicio": "inicio do banho",
    "estudo_inicio": "inicio da sessao de estudo",
    "estudo_semana_ref": "semana de referencia do estudo",
}

# por area de estudo: sufixo -> (nome, min, max, unidade)
AREA_NUMBERS = {
    "semana": ("sessoes na semana", 0, 999, None),
    "anterior": ("sessoes na semana anterior", 0, 999, None),
    "total": ("sessoes acumuladas", 0, 99999, None),
    "minutos": ("minutos acumulados", 0, 999999, "min"),
}
