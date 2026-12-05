"""Finti gspread e Streamlit per provare il codice senza rete."""
import sys
import types


class WorksheetNotFound(Exception):
    pass


class FakeWorksheet:
    def __init__(self, righe=None):
        self.grid = [list(r) for r in (righe or [])]
        self.row_count, self.col_count = max(len(self.grid), 1) + 10, 20
        self.fail_update = False

    def get_all_values(self):
        while self.grid and all(c in ("", None) for c in self.grid[-1]):
            self.grid.pop()
        return [list(r) for r in self.grid]

    def get_all_records(self, value_render_option=None):
        v = self.get_all_values()
        if not v:
            return []
        h = v[0]
        return [{h[i]: (r[i] if i < len(r) else "") for i in range(len(h))} for r in v[1:]]

    def add_rows(self, n):
        self.row_count += n

    def add_cols(self, n):
        self.col_count += n

    def update(self, values, range_name):
        if self.fail_update:
            raise RuntimeError("APIError: 429 Quota exceeded")
        assert range_name == "A1"
        for i, r in enumerate(values):
            while len(self.grid) <= i:
                self.grid.append([])
            self.grid[i][:len(r)] = list(r) if len(self.grid[i]) <= len(r) else list(r) + self.grid[i][len(r):]

    def batch_clear(self, ranges):
        import re
        for rg in ranges:
            m = re.fullmatch(r"A(\d+):([A-Z]+)(\d+)", rg)
            a, b = int(m[1]), int(m[3])
            for i in range(a - 1, b):
                if i < len(self.grid):
                    self.grid[i] = []


class FakeSpreadsheet:
    def __init__(self, schede=None):
        self.schede = {k: FakeWorksheet(v) for k, v in (schede or {}).items()}

    def worksheet(self, nome):
        if nome not in self.schede:
            raise WorksheetNotFound(nome)
        return self.schede[nome]


def installa_fake_gspread(spreadsheet=None, errore=None):
    g = types.ModuleType("gspread")
    g.exceptions = types.SimpleNamespace(WorksheetNotFound=WorksheetNotFound)

    class Client:
        def open_by_url(self, url):
            if errore:
                raise errore
            return spreadsheet

        open = open_by_url

    g.service_account_from_dict = lambda cfg: Client()
    sys.modules["gspread"] = g
    return g


def foglio_da_righe(intestazioni, righe):
    return [list(intestazioni)] + [list(r) for r in righe]


# ------------------------------------------------------------------ finto Streamlit
class Stop(Exception):
    pass


class Rerun(Exception):
    pass


class Ctx:
    def __init__(self, st):
        self._st = st

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def __getattr__(self, n):
        return getattr(self._st, n)


class CacheDeco:
    def __init__(self):
        self.cleared = 0

    def __call__(self, *a, **k):
        return a[0] if a and callable(a[0]) else (lambda f: f)

    def clear(self):
        self.cleared += 1


class ColumnConfig:
    def __getattr__(self, nome):
        return lambda *a, **k: {"tipo": nome, "args": a, **k}


class FakeSt:
    """Registra cio' che viene mostrato (out) e i pulsanti disegnati (buttons)."""

    def __init__(self, secrets=None):
        self.session_state, self.secrets = {}, secrets or {}
        self.cache_data, self.cache_resource, self.column_config = CacheDeco(), CacheDeco(), ColumnConfig()
        self.out, self.buttons, self.charts, self.downloads = [], [], [], []
        self.pressed, self.edits, self.tab_labels = set(), {}, None

    def _mostra(self, nome):
        def f(*a, **k):
            self.out.append((nome, " ".join(str(x) for x in a)))
        return f

    def __getattr__(self, n):
        if n in {"markdown", "write", "caption", "subheader", "header", "title", "metric", "success", "warning", "info",
                 "error", "code", "divider", "text", "set_page_config"}:
            return self._mostra(n)
        raise AttributeError(n)

    def testo(self, tipo=None):
        return "\n".join(f"{n}: {t}" for n, t in self.out if tipo in (None, n))

    def tabs(self, labels):
        self.tab_labels = list(labels)
        return [Ctx(self) for _ in labels]

    def columns(self, spec, **k):
        return [Ctx(self) for _ in range(spec if isinstance(spec, int) else len(spec))]

    def container(self, **k):
        return Ctx(self)

    def expander(self, *a, **k):
        return Ctx(self)

    def selectbox(self, label, options, index=0, format_func=str, key=None, **k):
        options = list(options)
        v = self.session_state[key] if key in self.session_state and self.session_state[key] in options else options[index]
        self.session_state[key] = v
        return v

    def text_input(self, label, value="", key=None, **k):
        self.session_state.setdefault(key, value)
        return self.session_state[key]

    def checkbox(self, label, key=None, value=False, **k):
        self.session_state.setdefault(key, value)
        return self.session_state[key]

    def button(self, label, on_click=None, args=(), kwargs=None, key=None, **k):
        self.buttons.append({"label": label, "key": key, "cb": on_click, "args": args, "kwargs": kwargs or {}})
        return key in self.pressed

    def data_editor(self, df, **k):
        out = df.copy()
        for (i, col), v in self.edits.items():
            out.loc[out.index[i], col] = v
        return out

    def plotly_chart(self, fig, **k):
        self.charts.append(fig)

    def download_button(self, label, data=None, **k):
        self.downloads.append((label, data, k))

    def rerun(self):
        raise Rerun()

    def stop(self):
        raise Stop()

    # -- comandi del test
    def click(self, key):
        b = next(b for b in reversed(self.buttons) if b["key"] == key)
        if b["cb"]:
            b["cb"](*b["args"], **b["kwargs"])

    def render(self, ui, volte=3):
        for _ in range(volte):
            self.out, self.buttons, self.charts, self.downloads = [], [], [], []
            try:
                ui.main()
                return
            except Stop:
                return
            except Rerun:
                self.pressed = set()


def installa_fake_plotly():
    class Fig:
        def __init__(self, tipo, kw):
            self.tipo, self.kw = tipo, kw

        def update_layout(self, **k):
            return self

    px = types.ModuleType("plotly.express")
    px.pie = lambda **k: Fig("pie", k)
    px.bar = lambda **k: Fig("bar", k)
    pl = types.ModuleType("plotly")
    pl.express = px
    sys.modules["plotly"], sys.modules["plotly.express"] = pl, px
