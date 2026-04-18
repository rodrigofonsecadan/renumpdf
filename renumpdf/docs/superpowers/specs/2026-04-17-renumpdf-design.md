# renumpdf — Design

**Data:** 2026-04-17
**Objetivo:** Utilitário desktop para renomear PDFs numerados (`01.pdf`, `02.pdf`, …) em uma pasta, aplicando prefixo e sufixo configuráveis via GUI.

## 1. Visão geral

Script Python único (`renumpdf.py`) com GUI em tkinter. Opera sempre na pasta onde o próprio script está localizado. Usuário preenche prefixo e sufixo, visualiza o resultado antes de aplicar, então confirma a renomeação in-place.

**Caso de uso típico:** usuário copia `renumpdf.py` para uma pasta que contém `01.pdf`, `02.pdf`, `03.pdf`… Abre o script, digita prefixo `ARA` e sufixo `2026`, clica Visualizar, confere a lista, clica Aplicar. Resultado: `ARA-01-2026.pdf`, `ARA-02-2026.pdf`, `ARA-03-2026.pdf`.

## 2. Stack e restrições

- **Linguagem:** Python 3 (compatível com Python 3.8+).
- **Dependências:** apenas stdlib — `tkinter`, `pathlib`, `re`, `os`.
- **Plataforma:** Windows (prioridade). Código portável pode rodar em Linux/macOS se tkinter disponível.
- **Forma de execução:** `python renumpdf.py` ou clique duplo no arquivo.
- **Pasta de trabalho:** `Path(__file__).resolve().parent`. Não configurável — é sempre a pasta onde o `.py` está.

## 3. GUI

Janela única, redimensionável com layout elástico (o preview cresce junto com a janela). Layout vertical:

1. **Linha 1 — Pasta atual:** label somente-leitura exibindo o caminho absoluto da pasta de trabalho. Serve de confirmação visual.
2. **Linha 2 — Prefixo:** label + campo de texto.
3. **Linha 3 — Sufixo:** label + campo de texto.
4. **Linha 4 — Botões:** `[Visualizar]` e `[Aplicar]` lado a lado. `Aplicar` começa desabilitado.
5. **Linha 5 — Preview:** `ttk.Treeview` (ou `tk.Listbox` com `tag_configure` para colorir) mostrando uma linha por arquivo no formato `origem.pdf  →  destino.pdf`. Usar `ttk.Treeview` por permitir colorir linhas conflitantes em vermelho.
6. **Linha 6 — Status:** label no rodapé com mensagens (`N arquivos encontrados`, `N arquivos renomeados`, erros, etc.).

### Fluxo de interação

1. Ao abrir, o script varre a pasta e exibe no status quantos PDFs numerados foram encontrados. O preview fica vazio.
2. Usuário preenche prefixo e/ou sufixo.
3. Clica **Visualizar** → preview populado, `Aplicar` habilita.
4. Se o usuário edita prefixo ou sufixo após visualizar, `Aplicar` volta a desabilitar (força novo Visualizar com valores atualizados).
5. Clica **Aplicar** → renomeia in-place, status mostra resultado, preview é limpo, botão `Aplicar` desabilita.

## 4. Regras de renomeação

### Detecção de arquivos elegíveis

- Lê apenas a pasta raiz (não recursivo).
- Regex de match no nome do arquivo: `^\d+\.pdf$`, case-insensitive.
  - **Match:** `01.pdf`, `2.pdf`, `100.PDF`.
  - **Não match:** `relatorio.pdf`, `01_antigo.pdf`, `001-bak.pdf`, `anexo.docx`.
- O próprio `renumpdf.py` é ignorado (não é PDF, então já sai pela regex, mas vale explicitar).
- Ordenação do preview e da aplicação: numérica (pelo inteiro do nome), não lexicográfica. Ex.: `1, 2, 10` — não `1, 10, 2`.
- **Zeros à esquerda preservados:** o nome original é mantido como está. `01.pdf` vira `PREFIXO-01-SUFIXO.pdf`, não `PREFIXO-1-SUFIXO.pdf`.

### Montagem do nome final

Sejam `P` = prefixo (após `.strip()`), `S` = sufixo (após `.strip()`), `NN` = nome original sem extensão.

| P      | S      | Resultado       |
|--------|--------|-----------------|
| cheio  | cheio  | `P-NN-S.pdf`    |
| cheio  | vazio  | `P-NN.pdf`      |
| vazio  | cheio  | `NN-S.pdf`      |
| vazio  | vazio  | `NN.pdf` (no-op)|

Extensão final sempre minúscula (`.pdf`), mesmo que o original esteja em maiúsculas.

### Validação

- **Caracteres inválidos para nomes de arquivo no Windows** (`< > : " / \ | ? *`) no prefixo ou sufixo: pinta o campo em vermelho, exibe mensagem no status, não gera preview.
- **Prefixo e sufixo ambos vazios:** gera preview mostrando que nenhum arquivo mudaria de nome; `Aplicar` desabilitado com status "Prefixo e sufixo vazios — nada a fazer."

## 5. Casos de borda

1. **Nenhum PDF numérico na pasta.** Status: `"Nenhum PDF numerado encontrado."` Preview vazio, `Visualizar` e `Aplicar` desabilitados.
2. **Colisão de destino.** Ex.: pasta tem `3.pdf` e `03.pdf`, e o resultado de ambos colidiria. Linha da colisão no preview em vermelho, `Aplicar` bloqueado com status explicativo.
3. **Destino já existe** (ex.: rodou o script duas vezes, ou existe um arquivo `ARA-01-2026.pdf` pré-existente). Mesmo tratamento da colisão: marca em vermelho, bloqueia `Aplicar`.
4. **Permissão negada** ao renomear (arquivo aberto em outro programa, read-only, etc.). Popup de erro com o nome do arquivo que falhou, interrompe o lote ali, status mostra quantos foram renomeados com sucesso antes do erro.
5. **Pasta somente-leitura.** Detectado como caso 4 ao tentar renomear; preview funciona normalmente.

## 6. Estrutura do código

Um arquivo só, `renumpdf.py`, dividido em seções:

- **Constantes e helpers:** regex de match, set de caracteres inválidos, função `build_new_name(original, prefix, suffix)`.
- **Função de varredura:** `scan_folder(path) -> list[Path]` retorna PDFs numerados ordenados.
- **Função de preview:** `build_preview(files, prefix, suffix) -> list[tuple[Path, str, bool]]` retorna `(origem, destino, ok)` — `ok=False` marca colisões/conflitos.
- **Função de aplicação:** `apply_renames(preview) -> tuple[int, Exception | None]` retorna `(quantidade_feita, erro_se_houver)`.
- **Classe da GUI:** `RenumpdfApp` — monta widgets, wire-up de eventos.
- **`main()`:** instancia e roda.

Funções puras (scan/build/apply) separadas da GUI facilitam teste manual rápido via `python -c` se necessário. Sem framework de testes automatizados nesta primeira versão — utilitário pequeno, teste manual basta.

## 7. Fora de escopo (v1)

- Desfazer renomeação.
- Log em arquivo.
- Configurar separador (fixo em `-`).
- Processar subpastas.
- Outros formatos além de `.pdf`.
- Empacotar como `.exe`.
- Suporte a arquivos cujo nome não é puramente numérico.

Itens acima podem virar v2 se necessidade aparecer.
