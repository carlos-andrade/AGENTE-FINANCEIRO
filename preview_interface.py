
from __future__ import annotations

import tkinter as tk
from datetime import date
from decimal import Decimal, InvalidOperation
from tkinter import ttk

from agente_financeiro.application import (
    ApplicationController,
    ApplicationEventType,
)
from agente_financeiro.core.contracts import TaskStatus


class AgenteFinanceiroPreview:
    """Interface gráfica do AGENTE FINANCEIRO.

    As páginas gerais permanecem demonstrativas. A página Mercado B3
    permite consultas históricas reais sob demanda pela BRAPI, fonte
    pública secundária e não oficial da B3.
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
        self.market_query_button: tk.Button | None = None
        self.market_symbol_var: tk.StringVar | None = None
        self.market_audit_label: tk.Label | None = None

        self.application_controller = ApplicationController()
        self._closing = False
        self._poll_after_id: str | None = None

        self._configure_styles()
        self._build_layout()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.show_page("Dashboard")
        self._poll_after_id = self.root.after(
            100,
            self._poll_application_events,
        )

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
            text="B3 • BRAPI SOB DEMANDA",
            bg=self.PANEL,
            fg=self.ORANGE,
            padx=12,
            pady=8,
            font=("Segoe UI", 8, "bold"),
        ).pack(side="left")

    def clear_content(self) -> None:
        self.market_table = None
        self.market_status = None
        self.market_query_button = None
        self.market_symbol_var = None
        self.market_audit_label = None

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
            text=(
                "Este painel permanece demonstrativo. Consultas históricas "
                "reais estão disponíveis sob demanda na página Mercado B3."
            ),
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
            (
                "Histórico diário consultado sob demanda pela BRAPI, "
                "fonte pública secundária e não oficial da B3."
            ),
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

        self.market_symbol_var = tk.StringVar(value="PETR4")

        entry = tk.Entry(
            controls,
            textvariable=self.market_symbol_var,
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
            values=(
                "1 semana",
                "1 mês",
                "3 meses",
                "6 meses",
                "1 ano",
                "2 anos",
                "5 anos",
                "10 anos",
            ),
            state="readonly",
            width=12,
        )
        period.set("1 ano")
        period.pack(
            side="left",
            padx=8,
        )

        self.market_query_button = tk.Button(
            controls,
            text="CONSULTAR BRAPI",
            bg=self.ACCENT,
            fg="white",
            relief="flat",
            padx=15,
            pady=8,
            cursor="hand2",
            command=lambda: self._start_market_query(
                self.market_symbol_var.get(),
                {
                    "1 semana": "5d",
                    "1 mês": "1mo",
                    "3 meses": "3mo",
                    "6 meses": "6mo",
                    "1 ano": "1y",
                    "2 anos": "2y",
                    "5 anos": "5y",
                    "10 anos": "10y",
                }.get(period.get(), "1y"),
            ),
        )
        self.market_query_button.pack(
            side="left",
            padx=15,
        )

        self.market_status = tk.Label(
            self.content,
            text=(
                "Pronto para consultar. Nenhuma cotação foi carregada "
                "nesta sessão."
            ),
            bg=self.BG,
            fg=self.MUTED,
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

        self.market_audit_label = tk.Label(
            info,
            text=(
                "Origem: NÃO CONSULTADA | Evidência: NÃO DISPONÍVEL | "
                "Proveniência: NÃO DISPONÍVEL"
            ),
            bg=self.PANEL,
            fg=self.MUTED,
            font=("Segoe UI", 9),
            wraplength=950,
            justify="left",
        )
        self.market_audit_label.pack(
            anchor="w",
            pady=10,
        )

        self._render_current_market_state()

    def _start_market_query(
        self,
        symbol: str,
        history_range: str,
    ) -> None:
        """Solicita consulta histórica sem bloquear a interface."""

        normalized_symbol = symbol.strip().upper()

        if not normalized_symbol:
            self._set_market_status(
                "Informe um ticker válido.",
                self.RED,
            )
            return

        accepted = self.application_controller.start_query(
            symbol=normalized_symbol,
            history_range=history_range,
        )

        if not accepted:
            self._set_market_status(
                "Já existe uma consulta em execução ou o controlador "
                "foi encerrado.",
                self.ORANGE,
            )
            return

        if self.market_table is not None:
            self.market_table.delete(
                *self.market_table.get_children()
            )

        if self.market_audit_label is not None:
            self.market_audit_label.config(
                text=(
                    "Origem: CONSULTA EM ANDAMENTO | "
                    "Evidência: PENDENTE | Proveniência: PENDENTE"
                ),
                fg=self.ORANGE,
            )

        self._set_market_status(
            f"Consultando {normalized_symbol} pela BRAPI. Aguarde...",
            self.ORANGE,
        )
        self._set_market_controls_enabled(False)

    def _poll_application_events(self) -> None:
        """Consome eventos na thread principal do Tkinter."""

        if self._closing:
            return

        try:
            events = self.application_controller.drain_events()

            for event in events:
                if event.event_type is ApplicationEventType.QUERY_STARTED:
                    self._set_market_status(
                        f"Consulta iniciada: {event.symbol}.",
                        self.ORANGE,
                    )

                elif event.event_type is ApplicationEventType.QUERY_COMPLETED:
                    self._set_market_controls_enabled(True)

                    if event.result is not None:
                        self._display_market_result(event.result)

                elif event.event_type is ApplicationEventType.QUERY_FAILED:
                    self._set_market_controls_enabled(True)
                    self._set_market_status(
                        f"Falha na consulta de {event.symbol}: {event.error}",
                        self.RED,
                    )

                    if self.market_audit_label is not None:
                        self.market_audit_label.config(
                            text=(
                                "Origem: BRAPI | Consulta não concluída | "
                                "Evidência e proveniência não confirmadas."
                            ),
                            fg=self.RED,
                        )

        finally:
            if not self._closing:
                self._poll_after_id = self.root.after(
                    100,
                    self._poll_application_events,
                )

    def _display_market_result(self, task_result) -> None:
        """Valida o envelope e apresenta somente dados rastreáveis."""

        if task_result.status is not TaskStatus.SUCCESS:
            warning_messages = [
                warning.message
                for warning in task_result.warnings
            ]
            detail = " ".join(warning_messages) or (
                "O agente B3 não concluiu a consulta."
            )
            self._set_market_status(
                f"Consulta não concluída: {detail}",
                self.RED,
            )
            return

        data = task_result.result

        if not isinstance(data, dict):
            self._set_market_status(
                "Resultado inválido: conteúdo estruturado ausente.",
                self.RED,
            )
            return

        required_fields = (
            "symbol",
            "bars",
            "records_returned",
            "data_origin",
            "is_synthetic",
            "source_request_uri",
            "source_payload_sha256",
            "source_received_at",
            "price_basis",
            "provider_interval",
        )

        missing_fields = [
            field
            for field in required_fields
            if field not in data or data[field] is None
        ]

        payload_hash = data.get("source_payload_sha256")
        valid_hash = (
            isinstance(payload_hash, str)
            and len(payload_hash) == 64
            and all(
                character in "0123456789abcdef"
                for character in payload_hash
            )
        )

        source_uri = data.get("source_request_uri")
        valid_source_uri = (
            isinstance(source_uri, str)
            and source_uri.startswith("https://")
        )

        bars = data.get("bars")
        valid_bars = isinstance(bars, (list, tuple))

        records_returned = data.get("records_returned")
        valid_record_count = (
            isinstance(records_returned, int)
            and not isinstance(records_returned, bool)
            and valid_bars
            and records_returned == len(bars)
        )

        valid_references = False
        if task_result.sources and task_result.evidence_ids and task_result.provenance_ids:
            source_reference = task_result.sources[0]
            valid_references = (
                bool(set(task_result.evidence_ids).intersection(
                    source_reference.evidence_ids
                ))
                and bool(set(task_result.provenance_ids).intersection(
                    source_reference.provenance_ids
                ))
            )

        integrity_valid = (
            not missing_fields
            and data.get("is_synthetic") is False
            and valid_hash
            and valid_source_uri
            and valid_record_count
            and valid_references
            and isinstance(data.get("data_origin"), str)
            and bool(data.get("data_origin").strip())
        )

        if not integrity_valid:
            details = []

            if missing_fields:
                details.append(
                    "Campos ausentes: " + ", ".join(missing_fields)
                )
            if not valid_hash:
                details.append("Hash SHA-256 inválido.")
            if not valid_source_uri:
                details.append("URI da fonte inválida.")
            if not valid_record_count:
                details.append("Quantidade de registros inconsistente.")
            if not valid_references:
                details.append(
                    "Referências de fonte, evidência ou proveniência ausentes."
                )
            if data.get("is_synthetic") is not False:
                details.append("A origem sintética não foi descartada.")

            self._set_market_status(
                "Falha na validação de integridade. " + " ".join(details),
                self.RED,
            )
            return

        expected_symbol = self.application_controller.state.symbol
        if data.get("symbol") != expected_symbol:
            self._set_market_status(
                "Falha de integridade: o símbolo retornado diverge "
                "do símbolo solicitado.",
                self.RED,
            )
            return

        try:
            formatted_rows = []

            for bar in bars:
                if not isinstance(bar, dict):
                    raise ValueError("Registro OHLCV inválido.")

                trading_date = date.fromisoformat(
                    str(bar["trading_date"])
                )

                formatted_rows.append(
                    (
                        trading_date.strftime("%d/%m/%Y"),
                        self._format_market_decimal(bar["open"]),
                        self._format_market_decimal(bar["high"]),
                        self._format_market_decimal(bar["low"]),
                        self._format_market_decimal(bar["close"]),
                        self._format_market_decimal(bar["volume"]),
                    )
                )

        except (KeyError, TypeError, ValueError, InvalidOperation) as exc:
            self._set_market_status(
                f"Falha ao interpretar os registros OHLCV: {exc}",
                self.RED,
            )
            return

        if self.market_table is not None:
            self.market_table.delete(
                *self.market_table.get_children()
            )

            for row in reversed(formatted_rows):
                self.market_table.insert(
                    "",
                    "end",
                    values=row,
                )

        source_name = str(data["data_origin"])
        price_basis = str(data["price_basis"])
        provider_interval = str(data["provider_interval"])
        received_at = str(data["source_received_at"])

        self._set_market_status(
            (
                f"{expected_symbol} | {len(formatted_rows)} registros "
                "| Fonte secundária BRAPI | Consulta concluída."
            ),
            self.GREEN,
        )

        if self.market_audit_label is not None:
            self.market_audit_label.config(
                text=(
                    f"Origem: {source_name} | "
                    f"Base de preço: {price_basis} | "
                    f"Intervalo: {provider_interval} | "
                    f"Recebido em: {received_at} | "
                    f"SHA-256: {payload_hash} | "
                    f"Evidências: {len(task_result.evidence_ids)} | "
                    f"Proveniências: {len(task_result.provenance_ids)}"
                ),
                fg=self.GREEN,
            )

    @staticmethod
    def _format_market_decimal(value: object) -> str:
        """Formata Decimal sem arredondar e usa separadores brasileiros."""

        try:
            number = Decimal(str(value))
        except (InvalidOperation, ValueError) as exc:
            raise ValueError("Valor numérico inválido.") from exc

        if not number.is_finite():
            raise ValueError("Valor numérico não finito.")

        formatted = format(number, ",f")
        return (
            formatted
            .replace(",", "\\0")
            .replace(".", ",")
            .replace("\\0", ".")
        )

    def _render_current_market_state(self) -> None:
        """Restaura o estado da consulta ao abrir novamente a página B3."""

        state = self.application_controller.state

        if state.is_busy:
            self._set_market_status(
                f"Consulta de {state.symbol} em andamento...",
                self.ORANGE,
            )
            self._set_market_controls_enabled(False)
            return

        self._set_market_controls_enabled(True)

        if state.last_result is not None:
            self._display_market_result(state.last_result)
        elif state.last_error is not None:
            self._set_market_status(
                state.last_error,
                self.RED,
            )

    def _set_market_status(
        self,
        message: str,
        color: str,
    ) -> None:
        if (
            self.market_status is not None
            and self.market_status.winfo_exists()
        ):
            self.market_status.config(
                text=message,
                fg=color,
            )

    def _set_market_controls_enabled(self, enabled: bool) -> None:
        if (
            self.market_query_button is not None
            and self.market_query_button.winfo_exists()
        ):
            self.market_query_button.config(
                state="normal" if enabled else "disabled"
            )

    def _on_close(self) -> None:
        """Encerra o controlador antes de destruir a janela."""

        if self._closing:
            return

        self._closing = True

        if self._poll_after_id is not None:
            try:
                self.root.after_cancel(self._poll_after_id)
            except tk.TclError:
                pass

        self.application_controller.close(wait=False)
        self.root.destroy()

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
