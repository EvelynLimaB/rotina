DOMAIN = "rotina"
PLATFORMS = ["number", "datetime", "text", "select", "sensor"]
NOTIFY_DESLIGADO = "-"

NUMBERS = {
    "agua_hoje": {"name": "agua hoje", "min": 0, "max": 8000, "step": 1, "unit": "ml", "initial": 0},
    "agua_copo": {"name": "volume do copo", "min": 50, "max": 1000, "step": 10, "unit": "ml", "initial": 210},
    "meta_agua": {"name": "meta de agua", "min": 500, "max": 5000, "step": 100, "unit": "ml", "initial": 2000},
    "intervalo_agua": {"name": "intervalo da agua", "min": 30, "max": 180, "step": 15, "unit": "min", "initial": 90},
    "dente_hoje": {"name": "escovadas hoje", "min": 0, "max": 10, "step": 1, "unit": None, "initial": 0},
    "corrente_dente": {"name": "corrente de escovacao", "min": 0, "max": 9999, "step": 1, "unit": "dias", "initial": 0},
    "recorde_dente": {"name": "recorde de escovacao", "min": 0, "max": 9999, "step": 1, "unit": "dias", "initial": 0},
    "folgas_usadas": {"name": "folgas usadas", "min": 0, "max": 7, "step": 1, "unit": None, "initial": 0},
    "ultima_recuperacao": {"name": "ultima recuperacao", "min": 0, "max": 999, "step": 1, "unit": "dias", "initial": 0},
    "duracao_banho": {"name": "duracao do banho", "min": 1, "max": 180, "step": 1, "unit": "min", "initial": 25},
    "intervalo_cabelo": {"name": "intervalo do cabelo", "min": 1, "max": 14, "step": 1, "unit": "dias", "initial": 2},
    "estudo_minutos_semana": {"name": "minutos de estudo na semana", "min": 0, "max": 99999, "step": 1, "unit": "min", "initial": 0},
    "desenho_minutos_hoje": {"name": "minutos de desenho hoje", "min": 0, "max": 1440, "step": 0.1, "unit": "min", "initial": 0},
}

TEXTS = {
    "ultimo_evento_banho": "ultimo evento de banho",
    "estudo_area_ativa": "area de estudo ativa",
    "desenho_uids": "uids de desenho ja aplicados",
    "desenho_sessao": "sessao de desenho aberta",
}

DATETIMES = {
    "ultima_agua": "ultima agua",
    "ultimo_aviso_agua": "ultimo aviso de agua",
    "agua_dia": "dia do registro de agua",
    "ultima_escovada": "ultima escovada",
    "semana_ref": "semana de referencia",
    "ultima_corrente_dia": "ultimo dia da corrente",
    "ultimo_banho": "ultimo banho",
    "ultimo_cabelo": "ultimo cabelo",
    "banho_inicio": "inicio do banho",
    "estudo_inicio": "inicio da sessao de estudo",
    "estudo_semana_ref": "semana de referencia do estudo",
    "desenho_inicio": "inicio do desenho",
    "desenho_ultima": "ultimo desenho",
    "desenho_dia": "dia do registro de desenho",
}

# inicio_dia e hora_banho continuam como input_datetime no YAML:
# o gatilho `time` do HA nao aceita entidade datetime.

AREA_NUMBERS = {
    "semana": {"name": "sessoes na semana", "min": 0, "max": 999, "unit": None, "initial": 0},
    "anterior": {"name": "sessoes na semana anterior", "min": 0, "max": 999, "unit": None, "initial": 0},
    "total": {"name": "sessoes acumuladas", "min": 0, "max": 99999, "unit": None, "initial": 0},
    "minutos": {"name": "minutos acumulados", "min": 0, "max": 999999, "unit": "min", "initial": 0},
}

# valores iniciais de data/hora usados quando a entidade nunca foi preenchida
DEFAULTS_TIME = {"inicio_dia": "04:00:00", "hora_banho": "21:00:00"}
