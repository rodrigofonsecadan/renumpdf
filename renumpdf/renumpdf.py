"""renumpdf — renomeia PDFs numerados na pasta do script, com prefixo e sufixo."""

from __future__ import annotations

import re
import tkinter as tk
from pathlib import Path
from tkinter import ttk, messagebox

# Match arquivos como "01.pdf", "2.pdf", "100.PDF". Case-insensitive.
NUMERIC_PDF_RE = re.compile(r"^(\d+)\.pdf$", re.IGNORECASE)

# Caracteres proibidos em nomes de arquivo no Windows.
INVALID_FILENAME_CHARS = set('<>:"/\\|?*')


def build_new_name(original_stem: str, prefix: str, suffix: str) -> str:
    """Monta o nome final do arquivo.

    Args:
        original_stem: Nome do arquivo sem extensão (ex.: "01").
        prefix: Prefixo (já com strip feito pelo caller).
        suffix: Sufixo (já com strip feito pelo caller).

    Returns:
        Nome completo com extensão ".pdf".
    """
    parts = [p for p in (prefix, original_stem, suffix) if p]
    return "-".join(parts) + ".pdf"


def validate_affix(value: str) -> str | None:
    """Valida um prefixo ou sufixo.

    Returns:
        None se válido; string com a mensagem de erro se inválido.
    """
    bad = [ch for ch in value if ch in INVALID_FILENAME_CHARS]
    if bad:
        return f"Caractere inválido: {bad[0]!r}"
    return None


def scan_folder(folder: Path) -> list[Path]:
    """Lista PDFs com nome puramente numérico na pasta, ordenados pelo número.

    Não é recursivo. Ignora arquivos cujo nome não é `\\d+.pdf`.
    """
    matches: list[tuple[int, Path]] = []
    for entry in folder.iterdir():
        if not entry.is_file():
            continue
        m = NUMERIC_PDF_RE.match(entry.name)
        if m:
            matches.append((int(m.group(1)), entry))
    matches.sort(key=lambda pair: pair[0])
    return [path for _, path in matches]


def build_preview(
    files: list[Path], prefix: str, suffix: str
) -> list[tuple[Path, str, bool, str]]:
    """Constrói o preview das renomeações.

    Returns:
        Lista de tuplas (origem, novo_nome, ok, motivo).
        `ok=False` indica conflito; `motivo` explica qual.
    """
    prefix = prefix.strip()
    suffix = suffix.strip()

    # Calcula todos os destinos pretendidos.
    planned: list[tuple[Path, str]] = []
    for src in files:
        stem = src.stem  # preserva zeros à esquerda
        new_name = build_new_name(stem, prefix, suffix)
        planned.append((src, new_name))

    # Conta quantas vezes cada destino aparece (colisão interna).
    dest_counts: dict[str, int] = {}
    for _, dest in planned:
        dest_counts[dest] = dest_counts.get(dest, 0) + 1

    # Conjunto de nomes originais (case-insensitive) para renomear sobre si mesmo.
    original_names_ci = {p.name.lower() for p in files}

    # Arquivos pré-existentes na pasta (qualquer tipo).
    folder = files[0].parent if files else Path.cwd()
    existing_names_ci = {entry.name.lower() for entry in folder.iterdir()}

    result: list[tuple[Path, str, bool, str]] = []
    for src, new_name in planned:
        reason = ""
        ok = True

        # Se o novo nome é igual ao original, no-op (não é erro, mas não renomeia).
        if new_name.lower() == src.name.lower():
            reason = "sem mudança"
            ok = True  # Ainda considerado OK — só não age.
        elif dest_counts[new_name] > 1:
            ok = False
            reason = "colisão entre arquivos a renomear"
        elif (
            new_name.lower() in existing_names_ci
            and new_name.lower() not in original_names_ci
        ):
            ok = False
            reason = "destino já existe"

        result.append((src, new_name, ok, reason))
    return result


def apply_renames(
    preview: list[tuple[Path, str, bool, str]],
) -> tuple[int, str | None]:
    """Aplica as renomeações. Pula linhas com ok=False ou 'sem mudança'.

    Returns:
        (quantidade_renomeada, mensagem_de_erro_ou_None).
        Em caso de erro, a renomeação para no arquivo que falhou.
    """
    done = 0
    for src, new_name, ok, reason in preview:
        if not ok:
            continue
        if reason == "sem mudança":
            continue
        dest = src.with_name(new_name)
        try:
            src.rename(dest)
            done += 1
        except OSError as e:
            return done, f"{src.name}: {e}"
    return done, None


class RenumpdfApp:
    def __init__(self, root: tk.Tk, folder: Path) -> None:
        self.root = root
        self.folder = folder
        self.current_preview: list[tuple[Path, str, bool, str]] = []

        root.title("Renumerar PDFs")
        root.minsize(500, 400)

        # Estilo para campos inválidos (spec §4).
        style = ttk.Style(root)
        style.configure("Invalid.TEntry", fieldbackground="#ffe5e8", foreground="#b00020")

        # Grid principal com expansão no preview.
        root.columnconfigure(0, weight=1)
        root.rowconfigure(4, weight=1)

        # Linha 0: pasta atual (readonly).
        folder_frame = ttk.Frame(root, padding=(10, 10, 10, 0))
        folder_frame.grid(row=0, column=0, sticky="ew")
        folder_frame.columnconfigure(1, weight=1)
        ttk.Label(folder_frame, text="Pasta:").grid(row=0, column=0, sticky="w")
        ttk.Label(
            folder_frame, text=str(folder), foreground="gray25"
        ).grid(row=0, column=1, sticky="w", padx=(6, 0))

        # Linha 1: prefixo.
        form = ttk.Frame(root, padding=(10, 8, 10, 0))
        form.grid(row=1, column=0, sticky="ew")
        form.columnconfigure(1, weight=1)
        ttk.Label(form, text="Prefixo:").grid(row=0, column=0, sticky="w")
        self.prefix_var = tk.StringVar()
        self.prefix_entry = ttk.Entry(form, textvariable=self.prefix_var)
        self.prefix_entry.grid(row=0, column=1, sticky="ew", padx=(6, 0))

        # Linha 2: sufixo.
        ttk.Label(form, text="Sufixo:").grid(row=1, column=0, sticky="w", pady=(6, 0))
        self.suffix_var = tk.StringVar()
        self.suffix_entry = ttk.Entry(form, textvariable=self.suffix_var)
        self.suffix_entry.grid(row=1, column=1, sticky="ew", padx=(6, 0), pady=(6, 0))

        # Linha 3: botões.
        buttons = ttk.Frame(root, padding=(10, 10, 10, 0))
        buttons.grid(row=2, column=0, sticky="ew")
        self.preview_btn = ttk.Button(buttons, text="Visualizar", command=self._on_preview)
        self.preview_btn.pack(side="left")
        self.apply_btn = ttk.Button(
            buttons, text="Aplicar", state="disabled", command=self._on_apply
        )
        self.apply_btn.pack(side="left", padx=(8, 0))

        # Linha 4: preview (Treeview).
        tree_frame = ttk.Frame(root, padding=(10, 10, 10, 0))
        tree_frame.grid(row=3, column=0, sticky="nsew")
        root.rowconfigure(3, weight=1)
        tree_frame.columnconfigure(0, weight=1)
        tree_frame.rowconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            tree_frame,
            columns=("from", "to", "note"),
            show="headings",
            selectmode="none",
        )
        self.tree.heading("from", text="Original")
        self.tree.heading("to", text="Novo nome")
        self.tree.heading("note", text="")
        self.tree.column("from", width=120, anchor="w")
        self.tree.column("to", width=260, anchor="w")
        self.tree.column("note", width=140, anchor="w")
        self.tree.tag_configure("bad", foreground="#b00020")
        self.tree.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.grid(row=0, column=1, sticky="ns")

        # Linha 5: status.
        self.status_var = tk.StringVar()
        status_label = ttk.Label(
            root, textvariable=self.status_var, padding=(10, 6, 10, 10)
        )
        status_label.grid(row=4, column=0, sticky="ew")

        self._refresh_initial_status()
        self.prefix_var.trace_add("write", self._on_affix_changed)
        self.suffix_var.trace_add("write", self._on_affix_changed)

    def _refresh_initial_status(self) -> None:
        files = scan_folder(self.folder)
        n = len(files)
        if n == 0:
            self.status_var.set("Nenhum PDF numerado encontrado.")
            self.preview_btn.state(["disabled"])
        else:
            self.status_var.set(f"{n} arquivo(s) numerado(s) encontrado(s).")

    def _on_affix_changed(self, *_args) -> None:
        # Qualquer edição invalida o preview anterior.
        self.apply_btn.state(["disabled"])

    def _on_preview(self) -> None:
        prefix_raw = self.prefix_var.get()
        suffix_raw = self.suffix_var.get()

        # Limpa o estilo de erro antes de revalidar.
        self.prefix_entry.configure(style="TEntry")
        self.suffix_entry.configure(style="TEntry")

        # Validação de caracteres (spec §4 — campo em vermelho quando inválido).
        first_error: str | None = None
        for label, value, entry in (
            ("Prefixo", prefix_raw, self.prefix_entry),
            ("Sufixo", suffix_raw, self.suffix_entry),
        ):
            err = validate_affix(value)
            if err is not None:
                entry.configure(style="Invalid.TEntry")
                if first_error is None:
                    first_error = f"{label}: {err}"
        if first_error is not None:
            self.status_var.set(first_error)
            self.apply_btn.state(["disabled"])
            return

        prefix = prefix_raw.strip()
        suffix = suffix_raw.strip()

        files = scan_folder(self.folder)
        if not files:
            self.status_var.set("Nenhum PDF numerado encontrado.")
            self._clear_tree()
            self.apply_btn.state(["disabled"])
            return

        self.current_preview = build_preview(files, prefix, suffix)
        self._populate_tree(self.current_preview)

        if not prefix and not suffix:
            self.status_var.set("Prefixo e sufixo vazios — nada a fazer.")
            self.apply_btn.state(["disabled"])
            return

        has_conflict = any(not ok for _, _, ok, _ in self.current_preview)
        to_change = [
            row for row in self.current_preview
            if row[2] and row[3] != "sem mudança"
        ]
        if has_conflict:
            self.status_var.set(
                f"{len(to_change)} a renomear, "
                f"conflito(s) bloqueando — veja linhas em vermelho."
            )
            self.apply_btn.state(["disabled"])
        elif not to_change:
            self.status_var.set("Nenhuma mudança a aplicar.")
            self.apply_btn.state(["disabled"])
        else:
            self.status_var.set(f"Pronto: {len(to_change)} arquivo(s) a renomear.")
            self.apply_btn.state(["!disabled"])

    def _clear_tree(self) -> None:
        for iid in self.tree.get_children():
            self.tree.delete(iid)

    def _populate_tree(
        self, preview: list[tuple[Path, str, bool, str]]
    ) -> None:
        self._clear_tree()
        for src, new_name, ok, reason in preview:
            tag = () if ok else ("bad",)
            self.tree.insert(
                "", "end", values=(src.name, new_name, reason), tags=tag
            )

    def _on_apply(self) -> None:
        done, err = apply_renames(self.current_preview)
        if err is not None:
            messagebox.showerror(
                "Erro ao renomear",
                f"Renomeou {done} arquivo(s) antes do erro.\n\n{err}",
            )
        self.current_preview = []
        self._clear_tree()
        self.apply_btn.state(["disabled"])
        # Atualiza varredura e status.
        files = scan_folder(self.folder)
        n = len(files)
        if err is None:
            self.status_var.set(
                f"{done} arquivo(s) renomeado(s). {n} arquivo(s) numerado(s) restante(s)."
            )
        else:
            self.status_var.set(
                f"{done} renomeado(s); erro interrompeu o lote."
            )


def main() -> None:
    folder = Path(__file__).resolve().parent
    root = tk.Tk()
    RenumpdfApp(root, folder)
    root.mainloop()


if __name__ == "__main__":
    main()
