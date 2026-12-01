"""Primitivas do modelo comercial, compatíveis com PyFPDF e fpdf2.

A composição usa somente operações PDF padrão, sem renderizadores SVG,
dry_run ou argumentos exclusivos das versões recentes de fpdf2.
"""
from fpdf import FPDF


class PDFVisualBase(FPDF):
    def _ponto(self, x, y):
        return f"{x*self.k:.4f} {(self.h-y)*self.k:.4f}"

    def polygon(self, points, style="D"):
        comando = [self._ponto(*points[0]) + " m"]
        comando.extend(self._ponto(*p) + " l" for p in points[1:])
        self._out(" ".join(comando) + " h " + {"F": "f", "DF": "B", "FD": "B", "D": "S"}[style or "D"])

    def rect(self, x, y, w, h, style="", round_corners=False, corner_radius=0):
        if not round_corners or not corner_radius:
            return super().rect(x, y, w, h, style or "D")
        r = min(corner_radius, w/2, h/2)
        c = r * 0.5522847498
        p = self._ponto
        ops = [p(x+r,y)+" m", p(x+w-r,y)+" l",
               " ".join((p(x+w-r+c,y),p(x+w,y+r-c),p(x+w,y+r)))+" c",
               p(x+w,y+h-r)+" l",
               " ".join((p(x+w,y+h-r+c),p(x+w-r+c,y+h),p(x+w-r,y+h)))+" c",
               p(x+r,y+h)+" l",
               " ".join((p(x+r-c,y+h),p(x,y+h-r+c),p(x,y+h-r)))+" c",
               p(x,y+r)+" l",
               " ".join((p(x,y+r-c),p(x+r-c,y),p(x+r,y)))+" c"]
        self._out(" ".join(ops) + " h " + {"F": "f", "DF": "B", "FD": "B", "D": "S"}[style or "D"])

    def will_page_break(self, height):
        return self.get_y() + height > self.page_break_trigger and not self.in_footer

    def cell(self, w, h=0, txt="", *args, **kwargs):
        nx = kwargs.pop("new_x", None)
        ny = kwargs.pop("new_y", None)
        if nx is None and ny is None:
            return super().cell(w, h, txt, *args, **kwargs)
        x = self.get_x()
        result = super().cell(w, h, txt, *args, **kwargs)
        y = self.get_y()
        self.set_xy(self.l_margin if nx == "LMARGIN" else x if nx == "LEFT" else self.get_x(),
                    y+h if ny == "NEXT" else y)
        return result

    def linhas(self, texto, largura):
        """Quebra palavras e URLs longas sem depender da API dry_run."""
        maximo = largura - 2*self.c_margin
        resultado = []
        for paragrafo in texto.split("\n"):
            if not paragrafo:
                resultado.append("")
                continue
            resto = paragrafo
            while self.get_string_width(resto) > maximo:
                # Busca o maior prefixo que cabe na largura.
                a, b = 1, len(resto)
                while a < b:
                    m = (a+b+1)//2
                    if self.get_string_width(resto[:m]) <= maximo:
                        a = m
                    else:
                        b = m-1
                corte = resto.rfind(" ", 0, a+1)
                if corte < 1:
                    corte = a
                resultado.append(resto[:corte].rstrip())
                resto = resto[corte:].lstrip()
            resultado.append(resto)
        return resultado

    def multi_cell(self, w, h, txt="", *args, **kwargs):
        nx = kwargs.pop("new_x", None)
        ny = kwargs.pop("new_y", None)
        if nx is None and ny is None:
            return super().multi_cell(w, h, txt, *args, **kwargs)
        x = self.get_x()
        linhas = self.linhas(txt, w)
        for linha in linhas:
            self.set_x(x)
            super().cell(w, h, linha, align=kwargs.get("align", "L"))
            self.set_y(self.get_y()+h)
        self.set_x(self.l_margin if nx == "LMARGIN" else x if nx == "LEFT" else x+w)
