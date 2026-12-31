
from __future__ import annotations

import tkinter as tk
from tkinter import ttk


class AgenteFinanceiroPreview:
    """Interface gráfica demonstrativa do AGENTE FINANCEIRO.

    Os dados exibidos nesta versão são exclusivamente ilustrativos.
    Nenhuma conexão real com provedores, bancos ou agentes é realizada.
    """

    BG = "#0B1220"
    SIDEBAR = "#111B2E"
    PANEL = "#172338"
    PANEL_ALT = "#1C2B43"
    BORDER = "#293A55"
    TEXT = "#E6EDF7"
    MUTED = "#91A2BA"
    ACCENT = "#3B82F6"
    GREEN = "#22C55E"
    ORANGE = "#F59E0B"
    RED = "#EF4444"

    PAGE_TITLES = (
        "Dashboard",
        "Mercado B3",
        "Agentes",
        "Monitoramento",
        "Logs do sistema",
    )

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("AGENTE FINANCEIRO | Intelligence Platform")
        self.root.geometry("1440x880")
        self.root.minsize(1120, 700)
        self.root.configure(bg=self.BG)

        self.current_page = "Dashboard"
        self.nav_buttons: dict[str, tk.Button] = {}
        self.market_table: ttk.Treeview | None = None
        self.market_status: tk.Label | None = None

        self._configure_styles()
        self._build_layout()
        self.show_page("Dashboard")

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")

        style.configure(
            "Treeview",
            background=self.PANEL,
            foreground=self.TEXT,
            fieldbackground=self.PANEL,
            borderwidth=0,
            rowheight=34,
            font=("Segoe UI", 9),
        )

        style.configure(
            "Treeview.Heading",
            background=self.PANEL_ALT,
            foreground=self.MUTED,
            borderwidth=0,
            font=("Segoe UI", 9, "bold"),
        )

        style.map(
            "Treeview",
            background=[("selected", "#244B7A")],
            foreground=[("selected", "#FFFFFF")],
        )

    def _build_layout(self) -> None:
        self.sidebar = tk.Frame(
            self.root,
            bg=self.SIDEBAR,
            width=245,
        )
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        self.main = tk.Frame(
            self.root,
            bg=self.BG,
        )
        self.main.pack(side="right", fill="both", expand=True)

        self._build_sidebar()
        self._build_header()

        self.content = tk.Frame(
            self.main,
            bg=self.BG,
        )
        self.content.pack(
            fill="both",
            expand=True,
            padx=28,
            pady=22,
        )

    def _build_sidebar(self) -> None:
        logo = tk.Frame(
            self.sidebar,
            bg=self.SIDEBAR,
        )
        logo.pack(
            fill="x",
            padx=22,
            pady=(27, 35),
        )

        tk.Label(
            logo,
            text="AF",
            bg=self.ACCENT,
            fg="white",
            font=("Segoe UI", 19, "bold"),
            width=3,
            height=1,
        ).pack(side="left")

        brand = tk.Frame(
            logo,
            bg=self.SIDEBAR,
        )
        brand.pack(side="left", padx=11)

        tk.Label(
            brand,
            text="AGENTE",
            bg=self.SIDEBAR,
            fg=self.TEXT,
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor="w")

        tk.Label(
            brand,
            text="FINANCEIRO",
            bg=self.SIDEBAR,
            fg=self.MUTED,
            font=("Segoe UI", 8, "bold"),
        ).pack(anchor="w")

        tk.Label(
            self.sidebar,
            text="PLATAFORMA",
            bg=self.SIDEBAR,
            fg="#60738F",
            font=("Segoe UI", 8, "bold"),
        ).pack(
            anchor="w",
            padx=23,
            pady=(0, 12),
        )

        items = [
            ("Dashboard", "01"),
            ("Mercado B3", "02"),
            ("Agentes", "03"),
            ("Monitoramento", "04"),
            ("Logs do sistema", "05"),
        ]

        for name, number in items:
            button = tk.Button(
                self.sidebar,
                text=f"   {number}    {name}",
                anchor="w",
                relief="flat",
                bd=0,
                padx=12,
                pady=13,
                bg=self.SIDEBAR,
                fg=self.MUTED,
                activebackground=self.PANEL_ALT,
                activeforeground=self.TEXT,
                font=("Segoe UI", 10),
                cursor="hand2",
                command=lambda page=name: self.show_page(page),
            )
            button.pack(
                fill="x",
                padx=12,
                pady=2,
            )
            self.nav_buttons[name] = button

        spacer = tk.Frame(
            self.sidebar,
            bg=self.SIDEBAR,
        )
        spacer.pack(fill="both", expand=True)

        tk.Frame(
            self.sidebar,
            bg=self.BORDER,
            height=1,
        ).pack(
            fill="x",
            padx=18,
            pady=12,
        )

        tk.Label(
            self.sidebar,
            text="AMBIENTE DE DEMONSTRAÇÃO",
            bg=self.SIDEBAR,
            fg=self.ORANGE,
            font=("Segoe UI", 8, "bold"),
        ).pack(
            anchor="w",
            padx=22,
            pady=(4, 5),
        )

        tk.Label(
            self.sidebar,
            text="Versão visual 0.1",
            bg=self.SIDEBAR,
            fg=self.MUTED,
            font=("Segoe UI", 8),
        ).pack(
            anchor="w",
            padx=22,
            pady=(0, 20),
        )

    def _build_header(self) -> None:
        header = tk.Frame(
            self.main,
            bg=self.BG,
            height=76,
        )
        header.pack(
            fill="x",
            padx=28,
            pady=(18, 0),
        )
        header.pack_propagate(False)

        left = tk.Frame(
            header,
            bg=self.BG,
        )
        left.pack(
            side="left",
            fill="y",
        )

        tk.Label(
            left,
            text="INTELLIGENCE CENTER",
            bg=self.BG,
            fg=self.MUTED,
            font=("Segoe UI", 8, "bold"),
        ).pack(
            anchor="w",
            pady=(8, 2),
        )

        self.page_title = tk.Label(
            left,
            text="Dashboard",
            bg=self.BG,
            fg=self.TEXT,
            font=("Segoe UI", 19, "bold"),
        )
        self.page_title.pack(anchor="w")

        right = tk.Frame(
            header,
            bg=self.BG,
        )
        right.pack(
            side="right",
            fill="y",
        )

        tk.Label(
            right,
            text="●  SISTEMA VISUAL",
            bg=self.BG,
            fg=self.GREEN,
            font=("Segoe UI", 9, "bold"),
        ).pack(
            side="left",
            padx=14,
        )

        tk.Label(
            right,
            text="DEMO • SEM DADOS REAIS",
            bg=self.PANEL,
            fg=self.ORANGE,
            padx=12,
            pady=8,
            font=("Segoe UI", 8, "bold"),
        ).pack(side="left")

    def clear_content(self) -> None:
        for widget in self.content.winfo_children():
            widget.destroy()

    def show_page(self, page: str) -> None:
        if page not in self.PAGE_TITLES:
            raise ValueError(f"Página não reconhecida: {page}")

        self.current_page = page
        self.page_title.config(text=page)

        for name, button in self.nav_buttons.items():
            if name == page:
                button.configure(
                    bg="#203B60",
                    fg="#FFFFFF",
                    font=("Segoe UI", 10, "bold"),
                )
            else:
                button.configure(
                    bg=self.SIDEBAR,
                    fg=self.MUTED,
                    font=("Segoe UI", 10),
                )

        self.clear_content()

        pages = {
            "Dashboard": self._dashboard,
            "Mercado B3": self._market_page,
            "Agentes": self._agents_page,
            "Monitoramento": self._monitoring_page,
            "Logs do sistema": self._logs_page,
        }

        pages[page]()

    def _section_title(
        self,
        parent: tk.Widget,
        title: str,
        subtitle: str,
    ) -> None:
        tk.Label(
            parent,
            text=title,
            bg=self.BG,
            fg=self.TEXT,
            font=("Segoe UI", 14, "bold"),
        ).pack(anchor="w")

        tk.Label(
            parent,
            text=subtitle,
            bg=self.BG,
            fg=self.MUTED,
            font=("Segoe UI", 9),
        ).pack(
            anchor="w",
            pady=(4, 15),
        )

    def _card(
        self,
        parent: tk.Widget,
        title: str,
        value: str,
        subtitle: str,
        color: str | None = None,
    ) -> None:
        card = tk.Frame(
            parent,
            bg=self.PANEL,
            highlightbackground=self.BORDER,
            highlightthickness=1,
            padx=18,
            pady=15,
        )
        card.pack(
            side="left",
            fill="both",
            expand=True,
            padx=5,
        )

        tk.Label(
            card,
            text=title.upper(),
            bg=self.PANEL,
            fg=self.MUTED,
            font=("Segoe UI", 8, "bold"),
        ).pack(anchor="w")

        tk.Label(
            card,
            text=value,
            bg=self.PANEL,
            fg=color or self.ACCENT,
            font=("Segoe UI", 23, "bold"),
        ).pack(
            anchor="w",
            pady=(10, 4),
        )

        tk.Label(
            card,
            text=subtitle,
            bg=self.PANEL,
            fg=self.MUTED,
            font=("Segoe UI", 8),
        ).pack(anchor="w")

    def _dashboard(self) -> None:
        self._section_title(
            self.content,
            "Visão geral da plataforma",
            "Painel demonstrativo de inteligência e monitoramento financeiro.",
        )

        cards = tk.Frame(
            self.content,
            bg=self.BG,
        )
        cards.pack(
            fill="x",
            pady=(0, 20),
        )

        self._card(
            cards,
            "Agentes registrados",
            "08",
            "Estrutura ilustrativa",
        )
        self._card(
            cards,
            "Agentes ativos",
            "03",
            "Estado demonstrativo",
            self.GREEN,
        )
        self._card(
            cards,
            "Mercados",
            "04",
            "Domínios planejados",
        )
        self._card(
            cards,
            "Alertas",
            "02",
            "Exemplos fictícios",
            self.ORANGE,
        )

        section = tk.Frame(
            self.content,
            bg=self.BG,
        )
        section.pack(
            fill="both",
            expand=True,
        )

        left = tk.Frame(
            section,
            bg=self.PANEL,
            highlightbackground=self.BORDER,
            highlightthickness=1,
        )
        left.pack(
            side="left",
            fill="both",
            expand=True,
            padx=(0, 8),
        )

        right = tk.Frame(
            section,
            bg=self.PANEL,
            highlightbackground=self.BORDER,
            highlightthickness=1,
            width=310,
        )
        right.pack(
            side="right",
            fill="y",
            padx=(8, 0),
        )
        right.pack_propagate(False)

        tk.Label(
            left,
            text="  ATIVIDADE RECENTE",
            bg=self.PANEL,
            fg=self.TEXT,
            font=("Segoe UI", 10, "bold"),
        ).pack(
            anchor="w",
            pady=15,
        )

        events = [
            ("09:42", "Consulta B3 demonstrativa", "INFO", self.GREEN),
            ("09:38", "Validação OHLCV simulada", "INFO", self.GREEN),
            ("09:30", "Inicialização da interface", "OK", self.ACCENT),
            ("09:15", "Agente macroeconômico", "DEMO", self.ORANGE),
            ("09:00", "Ambiente visual iniciado", "OK", self.ACCENT),
        ]

        for hour, description, status, color in events:
            row = tk.Frame(
                left,
                bg=self.PANEL,
            )
            row.pack(
                fill="x",
                padx=15,
                pady=9,
            )

            tk.Label(
                row,
                text=hour,
                bg=self.PANEL,
                fg=self.MUTED,
                font=("Segoe UI", 9),
                width=8,
                anchor="w",
            ).pack(side="left")

            tk.Label(
                row,
                text=description,
                bg=self.PANEL,
                fg=self.TEXT,
                font=("Segoe UI", 9),
            ).pack(side="left")

            tk.Label(
                row,
                text=status,
                bg=self.PANEL,
                fg=color,
                font=("Segoe UI", 8, "bold"),
            ).pack(
                side="right",
                padx=10,
            )

        tk.Label(
            right,
            text="  ESTADO DO AMBIENTE",
            bg=self.PANEL,
            fg=self.TEXT,
            font=("Segoe UI", 10, "bold"),
        ).pack(
            anchor="w",
            pady=15,
        )

        self._status_line(
            right,
            "Interface gráfica",
            "Disponível",
            self.GREEN,
        )
        self._status_line(
            right,
            "Conexão B3",
            "Desconectada",
            self.MUTED,
        )
        self._status_line(
            right,
            "Banco de dados",
            "Não conectado",
            self.MUTED,
        )
        self._status_line(
            right,
            "Provedores externos",
            "Desativados",
            self.MUTED,
        )

        tk.Label(
            right,
            text="Nenhum dado real está sendo coletado ou processado.",
            wraplength=250,
            justify="left",
            bg=self.PANEL,
            fg=self.ORANGE,
            font=("Segoe UI", 8),
        ).pack(
            anchor="w",
            padx=15,
            pady=25,
        )

    def _status_line(
        self,
        parent: tk.Widget,
        label: str,
        value: str,
        color: str,
    ) -> None:
        row = tk.Frame(
            parent,
            bg=self.PANEL,
        )
        row.pack(
            fill="x",
            padx=15,
            pady=9,
        )

        tk.Label(
            row,
            text=label,
            bg=self.PANEL,
            fg=self.MUTED,
            font=("Segoe UI", 8),
        ).pack(anchor="w")

        tk.Label(
            row,
            text=f"●  {value}",
            bg=self.PANEL,
            fg=color,
            font=("Segoe UI", 9, "bold"),
        ).pack(
            anchor="w",
            pady=(3, 0),
        )

    def _market_page(self) -> None:
        self._section_title(
            self.content,
            "Mercado B3",
            "Consulta histórica demonstrativa de ativos brasileiros.",
        )

        controls = tk.Frame(
            self.content,
            bg=self.PANEL,
            padx=15,
            pady=15,
        )
        controls.pack(
            fill="x",
            pady=(0, 18),
        )

        tk.Label(
            controls,
            text="ATIVO",
            bg=self.PANEL,
            fg=self.MUTED,
            font=("Segoe UI", 8, "bold"),
        ).pack(side="left")

        symbol = tk.StringVar(value="PETR4")

        entry = tk.Entry(
            controls,
            textvariable=symbol,
            bg=self.PANEL_ALT,
            fg=self.TEXT,
            insertbackground=self.TEXT,
            relief="flat",
            font=("Segoe UI", 10),
            width=12,
        )
        entry.pack(
            side="left",
            padx=10,
            ipady=7,
        )

        tk.Label(
            controls,
            text="PERÍODO",
            bg=self.PANEL,
            fg=self.MUTED,
            font=("Segoe UI", 8, "bold"),
        ).pack(
            side="left",
            padx=(20, 5),
        )

        period = ttk.Combobox(
            controls,
            values=("1 mês", "3 meses", "6 meses", "1 ano"),
            state="readonly",
            width=12,
        )
        period.set("1 ano")
        period.pack(
            side="left",
            padx=8,
        )

        tk.Button(
            controls,
            text="CONSULTAR DEMO",
            bg=self.ACCENT,
            fg="white",
            relief="flat",
            padx=15,
            pady=8,
            cursor="hand2",
            command=lambda: self._demo_query(symbol.get()),
        ).pack(
            side="left",
            padx=15,
        )

        self.market_status = tk.Label(
            self.content,
            text="Dados fictícios para demonstração da interface.",
            bg=self.BG,
            fg=self.ORANGE,
            font=("Segoe UI", 9),
        )
        self.market_status.pack(
            anchor="w",
            pady=(0, 10),
        )

        columns = (
            "date",
            "open",
            "high",
            "low",
            "close",
            "volume",
        )

        table = ttk.Treeview(
            self.content,
            columns=columns,
            show="headings",
            height=12,
        )

        headings = {
            "date": "DATA",
            "open": "ABERTURA",
            "high": "MÁXIMA",
            "low": "MÍNIMA",
            "close": "FECHAMENTO",
            "volume": "VOLUME",
        }

        widths = {
            "date": 130,
            "open": 130,
            "high": 130,
            "low": 130,
            "close": 130,
            "volume": 150,
        }

        for column in columns:
            table.heading(
                column,
                text=headings[column],
            )
            table.column(
                column,
                width=widths[column],
                anchor="center",
            )

        table.pack(
            fill="x",
            expand=False,
        )

        self.market_table = table
        self._demo_query("PETR4")

        info = tk.Frame(
            self.content,
            bg=self.PANEL,
            padx=15,
            pady=15,
        )
        info.pack(
            fill="x",
            pady=20,
        )

        tk.Label(
            info,
            text="AUDITORIA E QUALIDADE",
            bg=self.PANEL,
            fg=self.TEXT,
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w")

        tk.Label(
            info,
            text=(
                "Origem: DEMO | Evidência: SIMULADA | "
                "Calendário: NÃO VALIDADO | "
                "Qualidade: NÃO REPRESENTA UMA CONSULTA REAL"
            ),
            bg=self.PANEL,
            fg=self.ORANGE,
            font=("Segoe UI", 9),
            wraplength=950,
            justify="left",
        ).pack(
            anchor="w",
            pady=10,
        )

    def _demo_query(self, symbol: str) -> None:
        if self.market_table is None or self.market_status is None:
            return

        normalized_symbol = symbol.strip().upper()

        if not normalized_symbol:
            self.market_status.config(
                text="Informe um ticker para a demonstração.",
                fg=self.RED,
            )
            return

        self.market_table.delete(
            *self.market_table.get_children()
        )

        rows = [
            ("29/12/2026", "38,10", "38,80", "37,90", "38,50", "12.500.000"),
            ("28/12/2026", "37,70", "38,20", "37,50", "38,10", "10.800.000"),
            ("23/12/2026", "37,40", "37,90", "37,10", "37,70", "9.700.000"),
            ("22/12/2026", "37,80", "38,00", "37,20", "37,40", "11.200.000"),
            ("21/12/2026", "37,20", "37,90", "37,00", "37,80", "8.900.000"),
        ]

        for row in rows:
            self.market_table.insert(
                "",
                "end",
                values=row,
            )

        self.market_status.config(
            text=f"{normalized_symbol} | Registros fictícios carregados.",
            fg=self.ORANGE,
        )

    def _agents_page(self) -> None:
        self._section_title(
            self.content,
            "Arquitetura multiagente",
            "Representação ilustrativa dos domínios planejados.",
        )

        agents = [
            ("B3 Market Agent", "Mercado brasileiro", "DEMONSTRAÇÃO"),
            ("Macro Agent", "Macroeconomia", "PLANEJADO"),
            ("Global Markets Agent", "Mercados internacionais", "PLANEJADO"),
            ("Crypto Agent", "Criptoativos", "PLANEJADO"),
            ("Data Quality Agent", "Qualidade de dados", "DEMONSTRAÇÃO"),
            ("Evidence Agent", "Evidências e proveniência", "PLANEJADO"),
            ("Risk Agent", "Risco e validação", "PLANEJADO"),
            ("Report Agent", "Relatórios analíticos", "PLANEJADO"),
        ]

        for name, description, status in agents:
            card = tk.Frame(
                self.content,
                bg=self.PANEL,
                highlightbackground=self.BORDER,
                highlightthickness=1,
                padx=15,
                pady=12,
            )
            card.pack(
                fill="x",
                pady=5,
            )

            tk.Label(
                card,
                text=name,
                bg=self.PANEL,
                fg=self.TEXT,
                font=("Segoe UI", 10, "bold"),
            ).pack(side="left")

            tk.Label(
                card,
                text=description,
                bg=self.PANEL,
                fg=self.MUTED,
                font=("Segoe UI", 9),
            ).pack(
                side="left",
                padx=25,
            )

            tk.Label(
                card,
                text=status,
                bg=self.PANEL,
                fg=self.ORANGE,
                font=("Segoe UI", 8, "bold"),
            ).pack(side="right")

    def _monitoring_page(self) -> None:
        self._section_title(
            self.content,
            "Monitoramento",
            "Estado ilustrativo dos componentes da plataforma.",
        )

        components = [
            ("Interface", "Executando", self.GREEN),
            ("Runtime", "Não conectado", self.MUTED),
            ("Provider BRAPI", "Desativado", self.MUTED),
            ("Banco de dados", "Desconectado", self.MUTED),
            ("Agendador", "Não configurado", self.MUTED),
            ("Serviço de alertas", "Não configurado", self.MUTED),
        ]

        for name, status, color in components:
            self._status_line(
                self.content,
                name,
                status,
                color,
            )

    def _logs_page(self) -> None:
        self._section_title(
            self.content,
            "Logs do sistema",
            "Eventos locais da interface demonstrativa.",
        )

        panel = tk.Frame(
            self.content,
            bg="#080E19",
            highlightbackground=self.BORDER,
            highlightthickness=1,
        )
        panel.pack(
            fill="both",
            expand=True,
        )

        log = tk.Text(
            panel,
            bg="#080E19",
            fg="#A8BEDB",
            insertbackground=self.TEXT,
            relief="flat",
            font=("Consolas", 10),
            padx=15,
            pady=15,
            wrap="word",
        )
        log.pack(
            fill="both",
            expand=True,
        )

        messages = [
            "[INFO] Interface AGENTE FINANCEIRO iniciada.",
            "[INFO] Modo de demonstração ativado.",
            "[INFO] Nenhum provider externo foi inicializado.",
            "[INFO] Nenhuma credencial foi carregada.",
            "[INFO] Nenhuma operação financeira está habilitada.",
            "[INFO] Navegação gráfica disponível.",
        ]

        log.insert(
            "end",
            "\n".join(messages),
        )
        log.configure(state="disabled")


def main() -> None:
    root = tk.Tk()
    AgenteFinanceiroPreview(root)
    root.mainloop()


if __name__ == "__main__":
    main()
