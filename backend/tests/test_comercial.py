from decimal import Decimal
import pytest
from rotas_comercial import _valor, gerar_proposta_pdf


def test_proposta_pdf():
    pdf = gerar_proposta_pdf({"nome": "Empresa Teste"}, {
        "cliente": "Empresa Teste", "servicos": "Site responsivo", "inicial": "0",
        "mensal": "90", "prazo": "7 dias", "pagamento": "Mensal", "validade": "7 dias",
    })
    assert pdf.startswith(b"%PDF")


@pytest.mark.parametrize("valor", ["NaN", "Infinity", "-1", "0.001", "abc"])
def test_rejeita_valores_invalidos(valor):
    with pytest.raises(ValueError):
        _valor({"mensal": valor}, "mensal")


def test_valor_decimal():
    assert _valor({"mensal": "90.50"}, "mensal") == Decimal("90.50")


def test_demonstracao_sem_ia(monkeypatch):
    from flask import Flask
    import rotas_comercial as comercial
    app = Flask(__name__)
    app.register_blueprint(comercial.bp)
    monkeypatch.setattr(comercial, "_lead", lambda _: {"nome": "Empresa Teste", "categoria": "Imobiliária"})
    def falhar(*args, **kwargs):
        raise comercial.ia.NenhumProvedorDisponivel(None)
    monkeypatch.setattr(comercial.ia, "executar_com_fallback", falhar)
    resposta = app.test_client().post("/api/leads/abc/demonstracao", json={"identidade": "Azul", "servicos": "Venda de imóveis"})
    assert resposta.status_code == 200
    assert "Empresa Teste" in resposta.json["briefing"]
    assert "Venda de imóveis" in resposta.json["prompt"]
    assert resposta.json["provedor"] is None

def test_proposta_completa_e_campos_longos():
    dados = {
        "cliente": "Empresa Exemplo", "projeto": "Site institucional",
        "objetivo": "Apresentar soluções da empresa.", "servicos": "Site responsivo",
        "beneficios": "Facilitar o contato.", "etapas": "Briefing e aprovação.",
        "inicial": "800", "mensal": "90", "prazo": "7 dias",
        "pagamento": "Conforme contratação", "validade": "7 dias",
        "recorrencia": "Manutenção conforme plano.", "responsabilidades": "Enviar materiais.",
        "limites": "Custos externos à parte.", "observacoes": "Detalhes do escopo.\n" * 120,
        "incluir_detalhes": True,
    }
    pdf = gerar_proposta_pdf({"nome": "Empresa Exemplo"}, dados)
    assert pdf.startswith(b"%PDF")
    with pytest.raises(ValueError):
        gerar_proposta_pdf({}, {**dados, "objetivo": "x" * 4001})


def test_modelo_compacto_solar():
    pdf = gerar_proposta_pdf({"nome": "ENERGIA SLZ", "categoria": "Energia solar"}, {
        "cliente": "ENERGIA SLZ - ENERGIA SOLAR", "projeto": "Desenvolvimento de site profissional",
        "servicos": "Design personalizado\nLayout responsivo\nApresentação institucional\nIntegração com WhatsApp\nTestes e publicação",
        "inicial": "199.99", "mensal": "90", "prazo": "7 dias após o recebimento dos materiais e aprovação do escopo",
        "pagamento": "Valor inicial conforme acordado. Mensalidade com vencimento definido na contratação.",
        "validade": "7 dias", "incluir_detalhes": False,
    })
    assert pdf.startswith(b"%PDF")
    assert b"/Count 1" in pdf


def test_instagram_normalizado():
    from rotas_comercial import normalizar_instagram
    assert normalizar_instagram("@empresa.exemplo") == "https://www.instagram.com/empresa.exemplo/"
    assert normalizar_instagram("https://instagram.com/empresa.exemplo/?igsh=123") == "https://www.instagram.com/empresa.exemplo/"
    assert normalizar_instagram("") is None
    with pytest.raises(ValueError):
        normalizar_instagram("https://example.com/perfil")


def test_proposta_com_link_instagram():
    pdf = gerar_proposta_pdf({"nome": "Empresa Teste"}, {
        "servicos": "Design personalizado\nLayout responsivo\nApresentação institucional\nIntegração com WhatsApp\nTestes e publicação",
        "inicial": "0", "mensal": "90", "prazo": "7 dias após receber os materiais e aprovar o escopo",
        "pagamento": "Valor inicial conforme acordado. Mensalidade com vencimento definido na contratação.",
        "validade": "7 dias", "instagram_flp": "@empresa.exemplo",
    })
    assert pdf.startswith(b"%PDF")
    assert b"/Count 1" in pdf
    assert b"https://www.instagram.com/empresa.exemplo/" in pdf


def test_briefing_sem_json_e_sugestao_solar():
    from rotas_comercial import _dados_empresa, _sugestoes_nicho, _montar_prompt_demo
    dados = _dados_empresa({"nome": "Energia SLZ", "nicho": "Energia solar", "cidade": "", "site_url": None})
    assert "Energia SLZ" in dados and "null" not in dados and "Cidade:" not in dados
    assert "somente se oferecidas" in _sugestoes_nicho({"nicho": "Energia solar"})
    assert "demonstração não oficial" in _montar_prompt_demo(dados)


def test_demonstracao_ia_texto_simples(monkeypatch):
    from flask import Flask
    import rotas_comercial as comercial
    app = Flask(__name__)
    app.register_blueprint(comercial.bp)
    monkeypatch.setattr(comercial, "_lead", lambda _: {"nome": "Energia SLZ", "nicho": "Energia solar"})
    def sucesso(system, user, **kwargs):
        assert kwargs["formato_json"] is False
        return kwargs["parser"]("Sugestão: destaque o orçamento."), "groq", []
    monkeypatch.setattr(comercial.ia, "executar_com_fallback", sucesso)
    dados = app.test_client().post("/api/leads/abc/demonstracao", json={}).get_json()
    assert dados["provedor"] == "groq"
    assert "Sugestão: destaque o orçamento." in dados["briefing"]
    assert "Sugestão: destaque o orçamento." in dados["prompt"]


def test_prompt_demo_prioriza_site_estatico():
    from rotas_comercial import _montar_prompt_demo
    prompt = _montar_prompt_demo("Empresa exemplo")
    assert "HTML5 semântico e CSS3 puro" in prompt
    assert "JavaScript nativo apenas quando indispensável" in prompt
    assert "Não use React" in prompt
    assert "index.html, style.css" in prompt


def test_prompt_demo_direcao_criativa_e_aprovacao():
    from rotas_comercial import _montar_prompt_demo
    prompt = _montar_prompt_demo("Empresa exemplo")
    assert "FASE 1" in prompt and "FASE 2" in prompt and "FASE 3" in prompt
    assert "3 a 5 perguntas" in prompt
    assert "no máximo 6 perguntas" in prompt
    assert "Aguarde aprovação" in prompt
    assert "prefers-reduced-motion" in prompt
    assert "IntersectionObserver" in prompt
    assert "Não use emojis" in prompt
    assert "HTML5 semântico e CSS3 puro" in prompt
    assert "Empresa exemplo" in prompt


def test_proposta_prazo_com_espacos_unicode():
    pdf = gerar_proposta_pdf({"nome": "Empresa Teste"}, {
        "servicos": "• Design personalizado\n• Integração com WhatsApp",
        "inicial": "60", "mensal": "90", "prazo": "7\u202fdias após aprovação",
        "pagamento": "Valor inicial conforme acordado.", "validade": "7 dias",
    })
    assert pdf.startswith(b"%PDF")


def test_proposta_recupera_sem_svg(monkeypatch):
    from flask import Flask
    import rotas_comercial as comercial

    app = Flask(__name__)
    app.register_blueprint(comercial.bp)
    monkeypatch.setattr(comercial, "_lead", lambda _: {"nome": "Empresa Teste"})
    original = comercial.gerar_proposta_pdf
    tentativas = []

    def gerar(lead, dados, *, usar_logo=True):
        tentativas.append(usar_logo)
        if usar_logo:
            raise RuntimeError("Falha simulada de renderização SVG")
        return original(lead, dados, usar_logo=False)

    monkeypatch.setattr(comercial, "gerar_proposta_pdf", gerar)
    resposta = app.test_client().post("/api/leads/abc/proposta.pdf", json={
        "servicos": "Site responsivo", "inicial": "60", "mensal": "90",
        "prazo": "7 dias após aprovação", "pagamento": "Mensal",
        "validade": "7 dias",
    })
    assert tentativas == [True, False]
    assert resposta.status_code == 200
    assert resposta.mimetype == "application/pdf"
    assert resposta.data.startswith(b"%PDF")


def test_proposta_contingencia_quando_modelo_original_falha(monkeypatch):
    from flask import Flask
    import rotas_comercial as comercial

    app = Flask(__name__)
    app.register_blueprint(comercial.bp)
    monkeypatch.setattr(comercial, "_lead", lambda _: {"nome": "Empresa de São Luís"})

    def falhar(*args, **kwargs):
        raise AttributeError("Simulação de API gráfica incompatível")

    monkeypatch.setattr(comercial, "PropostaPDF", falhar)
    resposta = app.test_client().post("/api/leads/abc/proposta.pdf", json={
        "servicos": "• Design personalizado\n• Integração com WhatsApp",
        "inicial": "40", "mensal": "90",
        "prazo": "7 dias após receber os materiais e aprovar o escopo",
        "pagamento": "Valor inicial conforme acordado.",
        "validade": "7 dias", "instagram_flp": "@empresa.exemplo",
    })
    assert resposta.status_code == 200
    assert resposta.mimetype == "application/pdf"
    assert resposta.headers["X-Proposta-Modo"] == "compativel"
    assert resposta.data.startswith(b"%PDF")
    assert b"https://www.instagram.com/empresa.exemplo/" in resposta.data


def test_contingencia_valida_campos_e_preserva_detalhes():
    dados = {
        "cliente": "Empresa de São Luís", "servicos": "Site responsivo",
        "inicial": "40", "mensal": "90", "prazo": "7\u202fdias",
        "pagamento": "Mensal", "validade": "7 dias",
        "incluir_detalhes": True, "observacoes": "Detalhes do projeto.\n" * 120,
    }
    pdf = gerar_proposta_pdf({}, dados, compat=True)
    assert pdf.startswith(b"%PDF")
    assert b"/Count 1" not in pdf
    with pytest.raises(ValueError):
        gerar_proposta_pdf({}, {**dados, "mensal": "-1"}, compat=True)


@pytest.mark.parametrize("compat", [False, True])
def test_modelo_visual_referencia_duas_paginas(compat):
    dados = {
        "cliente": "ENERGIA SLZ - ENERGIA SOLAR",
        "projeto": "Desenvolvimento de site profissional",
        "servicos": "\n".join([
            "Design personalizado com a identidade visual da empresa.",
            "Layout responsivo para celular, tablet e computador.",
            "Apresentação institucional, serviços e canais de contato.",
            "Integração com WhatsApp e otimização básica para mecanismos de busca.",
            "Testes de navegação e publicação após aprovação.",
        ]),
        "inicial": "300", "mensal": "99.99",
        "prazo": "7 dias após receber os materiais e aprovar o escopo",
        "pagamento": "Valor inicial conforme acordado. Mensalidade com vencimento definido na contratação.",
        "validade": "7 dias", "instagram_flp": "@flpsystems",
        "incluir_detalhes": True,
        "objetivo": "Fortalecer a presença digital da empresa.",
        "beneficios": "Mais credibilidade digital.",
        "etapas": "1. Briefing\n2. Desenvolvimento\n3. Revisão\n4. Publicação",
        "recorrencia": "Hospedagem e manutenção conforme plano.",
        "responsabilidades": "Enviar materiais e aprovar conteúdo.",
        "limites": "Custos externos à parte.",
    }
    pdf = gerar_proposta_pdf({}, dados, compat=compat)
    assert pdf.startswith(b"%PDF")
    assert b"/Count 2" in pdf
    assert b"https://www.instagram.com/flpsystems/" in pdf
    assert b"/Subtype /Image" not in pdf


def test_logo_vetorial_sem_rasterizacao():
    from proposta_logo import CAMINHOS
    assert len(CAMINHOS) == 35
    assert all(cor and caminho.endswith(" h") for cor, caminho in CAMINHOS)


@pytest.mark.parametrize("modo", ["original", "compat", "emergencia"])
def test_proposta_sem_dependencia_qrcode(monkeypatch, modo):
    import sys
    monkeypatch.setitem(sys.modules, "qrcode", None)
    dados = {
        "cliente": "Empresa Teste",
        "servicos": "Design personalizado\nLayout responsivo",
        "inicial": "40", "mensal": "90",
        "prazo": "7 dias após aprovação", "pagamento": "Mensal",
        "validade": "7 dias", "instagram_flp": "@flpsystems",
    }
    opcoes = {} if modo == "original" else {modo: True}
    pdf = gerar_proposta_pdf({}, dados, **opcoes)
    assert pdf.startswith(b"%PDF")
    assert b"https://www.instagram.com/flpsystems/" in pdf
