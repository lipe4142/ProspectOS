"""Renderização de contingência com apenas operações básicas do FPDF."""
from datetime import date
import logging

from fpdf import FPDF
from proposta_logo import desenhar_logo

logger = logging.getLogger(__name__)
PRETO = (12, 12, 12)
LARANJA = (255, 99, 0)


def _texto_pdf(valor):
    return (str(valor or '').replace('\u202f', ' ').replace('\u00a0', ' ')
            .replace('•', '-').replace('–', '-').replace('—', '-').replace('’', "'")
            .encode('latin-1', 'replace').decode('latin-1'))


class PDFCompativel(FPDF):
    def header(self):
        self.set_fill_color(*PRETO)
        self.rect(0, 0, 210, 28, 'F')
        self.set_fill_color(*LARANJA)
        self.rect(0, 28, 210, 2, 'F')
        try:
            desenhar_logo(self, 12, 3, 67, 24)
        except Exception:
            logger.exception("Logo indisponível no modelo de emergência.")
            self.set_text_color(255, 255, 255)
            self.set_xy(12, 6)
            self.set_font('Helvetica', 'B', 22)
            self.cell(180, 9, 'FLP SYSTEMS')
            self.set_xy(12, 17)
            self.set_font('Helvetica', '', 10)
            self.cell(180, 6, 'Software com precisão')
        self.set_xy(12, 35)
        self.set_text_color(*PRETO)

    def footer(self):
        self.set_fill_color(*PRETO)
        self.rect(0, 284, 210, 13, 'F')
        self.set_text_color(255, 255, 255)
        self.set_xy(12, 288)
        self.set_font('Helvetica', '', 9)
        self.cell(186, 5, 'FLP Systems | flp-systems.vercel.app | Pág. %d' % self.page_no(), align='R', link='https://flp-systems.vercel.app/')


def renderizar_proposta(cliente, projeto, servicos, prazo, pagamento, validade,
                        inicial, mensal, instagram=None, extras=()):
    """Valores já validados; inicial e mensal já formatados em reais."""
    pdf = PDFCompativel(format='A4')
    pdf.set_margins(12, 35, 12)
    pdf.set_auto_page_break(True, 18)
    pdf.set_title(_texto_pdf('Proposta comercial - ' + cliente))
    pdf.set_author('FLP Systems')
    pdf.add_page()

    def texto(valor, tamanho=11, estilo='', altura=5.5):
        pdf.set_x(12)
        pdf.set_font('Helvetica', estilo, tamanho)
        pdf.set_text_color(*PRETO)
        pdf.multi_cell(186, altura, _texto_pdf(valor), align='L')
        pdf.set_x(12)

    def secao(titulo):
        if pdf.get_y() + 17 > 279:
            pdf.add_page()
        pdf.ln(2)
        pdf.set_x(12)
        pdf.set_fill_color(*PRETO)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font('Helvetica', 'B', 12)
        pdf.cell(186, 8, _texto_pdf(titulo), fill=True)
        pdf.ln(10)
        pdf.set_x(12)

    texto('PROPOSTA COMERCIAL', 24, 'B', 10)
    texto(projeto, 14, '', 7)
    texto('Preparada para: ' + cliente, 12, 'B', 6)
    texto('Emissão: ' + date.today().strftime('%d/%m/%Y') + ' | Validade: ' + validade, 10)
    secao('01 | Escopo e entregáveis')
    for item in servicos.splitlines():
        item = item.strip().lstrip('•- ').strip()
        if item:
            texto('- ' + item)
    secao('02 | Investimento')
    if pdf.get_y() + 24 > 279:
        pdf.add_page()
    y = pdf.get_y()
    for x, titulo, valor in ((12, 'Valor inicial', inicial), (107, 'Mensalidade', mensal + '/mês')):
        pdf.set_fill_color(255, 241, 231)
        pdf.rect(x, y, 91, 20, 'F')
        pdf.set_xy(x + 4, y + 2)
        pdf.set_font('Helvetica', 'B', 10)
        pdf.set_text_color(*PRETO)
        pdf.cell(83, 5, titulo)
        pdf.set_xy(x + 4, y + 8)
        pdf.set_font('Helvetica', 'B', 16)
        pdf.set_text_color(*LARANJA)
        pdf.cell(83, 9, _texto_pdf(valor))
    pdf.set_xy(12, y + 23)
    secao('03 | Prazo de entrega')
    texto(prazo)
    secao('04 | Condições de pagamento')
    texto(pagamento)
    texto('Proposta sujeita à aprovação das partes. Não constitui contrato.', 9, 'I')

    if instagram:
        if pdf.get_y() + 34 > 279:
            pdf.add_page()
        y = pdf.get_y() + 2
        try:
            import qrcode
            qr = qrcode.QRCode(box_size=1, border=4)
            qr.add_data(instagram)
            qr.make(fit=True)
            matriz = qr.get_matrix()
            passo = 28 / len(matriz)
            pdf.set_fill_color(255, 255, 255)
            pdf.rect(12, y, 28, 28, 'F')
            pdf.set_fill_color(*PRETO)
            for i, linha in enumerate(matriz):
                for j, escuro in enumerate(linha):
                    if escuro:
                        pdf.rect(12 + j * passo, y + i * passo, passo, passo, 'F')
            pdf.link(12, y, 28, 28, instagram)
        except Exception:
            logger.exception('QR indisponível no modo compatível; mantendo link do Instagram.')
        pdf.set_xy(44, y + 3)
        pdf.set_font('Helvetica', 'B', 11)
        pdf.set_text_color(*PRETO)
        pdf.cell(150, 6, 'Acesse nosso Instagram', link=instagram)
        pdf.set_xy(44, y + 11)
        pdf.set_font('Helvetica', '', 10)
        pdf.cell(150, 6, '@' + instagram.rstrip('/').split('/')[-1], link=instagram)
        pdf.set_xy(12, y + 30)

    if any(valor for _, valor in extras):
        pdf.add_page()
        texto('DETALHES DO PROJETO', 22, 'B', 10)
        for i, (titulo, valor) in enumerate(extras, 5):
            if valor:
                secao('%02d | %s' % (i, titulo))
                texto(valor)
    # PyFPDF devolve str; fpdf2 devolve bytes/bytearray.
    resultado = pdf.output(dest='S')
    return resultado.encode('latin-1') if isinstance(resultado, str) else bytes(resultado)
