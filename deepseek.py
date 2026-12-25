"""
DSP - DeepSeekProxy— único script.

O que faz (tudo aqui, em um só arquivo):
1. Tenta abrir o Google Chrome com um perfil persistente (user-data-dir) e
   depuração remota (--remote-debugging-port=9222).
   - Se não conseguir lançar (ambiente restrito), mostra o comando exato
     para você abrir o Chrome manualmente e espera você fazer isso.
2. Conecta via CDP (Playwright) ao chat.deepseek.com.
3. Espera você fazer login manualmente no Chrome.
4. Depois volta ao terminal deste script: você digita prompts e recebe
   as respostas do DeepSeek, formatadas profissionalmente no terminal.

Baseado na versão v1 (a mais simples que funcionou).
Nunca fecha o Chrome: apenas encerra a conexão do script ao digitar "sair".
"""
import os
import re
import sys
import time
import asyncio
import tempfile
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

from playwright.async_api import async_playwright

# ============================ Configurações ============================

# Caminho do Google Chrome no Windows. Ajuste se o seu estiver em outro lugar.
CHROME_EXE = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

# Porta de depuração remota (CDP) — o Playwright se conecta aqui.
CDP_PORT = 9222
CDP_URL = f"http://127.0.0.1:{CDP_PORT}"

# Pasta do perfil persistente (cookies/login ficam salvos aqui).
PROFILE_DIR = Path(__file__).resolve().parent / "deepseek_profile"

URL = "https://chat.deepseek.com/"
ANSWER_SELECTOR = ".ds-assistant-message-main-content"

RESPONSE_TIMEOUT = 180.0   # segundos máximos esperando a resposta
POLL_INTERVAL_MS = 500     # intervalo de verificação do DOM
STABILITY_SECONDS = 3.0    # considera resposta pronta após 3s sem mudar

# Tempo máximo esperando o CDP ficar disponível (segundos).
CDP_WAIT_TIMEOUT = 25

# Diretório temporário local do projeto
TEMP_DIR = Path(__file__).resolve().parent / "_temp"

try:
    TEMP_DIR.mkdir(parents=True, exist_ok=True)

    os.environ["TEMP"] = str(TEMP_DIR)
    os.environ["TMP"] = str(TEMP_DIR)
    tempfile.tempdir = str(TEMP_DIR)

    print(f"[ROBO] Diretório temporário: {TEMP_DIR}")

except OSError as erro:
    print(f"[ERRO] Não foi possível criar TEMP: {erro}")
    raise

# ============================ Cores ANSI ============================

class C:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    ITALIC = "\033[3m"
    UNDERLINE = "\033[4m"

    BLACK = "\033[30m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"

    BRIGHT_BLACK = "\033[90m"
    BRIGHT_RED = "\033[91m"
    BRIGHT_GREEN = "\033[92m"
    BRIGHT_YELLOW = "\033[93m"
    BRIGHT_BLUE = "\033[94m"
    BRIGHT_MAGENTA = "\033[95m"
    BRIGHT_CYAN = "\033[96m"
    BRIGHT_WHITE = "\033[97m"

    BG_BLACK = "\033[40m"
    BG_BLUE = "\033[44m"
    BG_CYAN = "\033[46m"

# Habilita cores ANSI no terminal do Windows (Windows 10+).
if os.name == "nt":
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        # ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
        kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)
    except Exception:
        pass

# ============================ Utilitários ============================

def chrome_com_cdp_rodando():
    """Verifica se o CDP já responde na porta 9222."""
    try:
        with urllib.request.urlopen(CDP_URL + "/json/version", timeout=2) as _:
            return True
    except Exception:
        return False


def lancar_chrome():
    """Inicia o Chrome com CDP e informa erros reais."""
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)

    if not Path(CHROME_EXE).is_file():
        raise FileNotFoundError(f"Chrome não encontrado em: {CHROME_EXE}")

    args = [
        CHROME_EXE,
        f"--remote-debugging-port={CDP_PORT}",
        f"--user-data-dir={PROFILE_DIR}",
        "--no-first-run",
        "--no-default-browser-check",
    ]

    try:
        processo = subprocess.Popen(
            args,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=(
                subprocess.DETACHED_PROCESS |
                subprocess.CREATE_NEW_PROCESS_GROUP
            ),
        )
        print(f"[ROBO] Chrome iniciado. PID: {processo.pid}")
        return processo
    except Exception as erro:
        print(f"[ERRO] Falha ao iniciar Chrome: {erro}")
        return None


def mostrar_comando_manual():
    """Exibe o comando compatível com PowerShell."""
    print("\n" + "!" * 70)
    print("! O script não conseguiu lançar o Chrome automaticamente.")
    print("! Copie e cole este comando no PowerShell:")
    print("!")
    comando = (
        f'& "{CHROME_EXE}" '
        f'--remote-debugging-port={CDP_PORT} '
        f'--user-data-dir="{PROFILE_DIR}" '
        '--no-first-run --no-default-browser-check'
    )
    print(comando)
    print("!")
    print("! Depois que o Chrome abrir, volte aqui e pressione ENTER.")
    print("!" * 70 + "\n")


async def esperar_cdp(timeout=CDP_WAIT_TIMEOUT):
    """Aguarda o CDP ficar disponível."""
    inicio = time.monotonic()
    while time.monotonic() - inicio < timeout:
        if chrome_com_cdp_rodando():
            return True
        await asyncio.sleep(1)
    return False


# ============================ Extração do DOM ============================

# JavaScript executado no navegador para extrair a resposta como Markdown.
# Retorna uma string Markdown fiel à estrutura HTML original.
EXTRACT_JS = r"""
(root) => {
    // ------------------------------------------------------------------
    // Utilitários
    // ------------------------------------------------------------------
    const BUTTON_TEXTS = new Set([
        'copiar', 'copy', 'baixar', 'download', 'run', 'executar',
        'edit', 'editar', 'save', 'salvar', 'share', 'compartilhar',
        'regenerate', 'regenerar', 'like', 'dislike', 'thumbs up', 'thumbs down'
    ]);

    const UI_CLASS_HINTS = [
        'copy', 'download', 'toolbar', 'action', 'button', 'icon',
        'ds-icon', 'ds-button', 'code-block-header', 'code-header',
        'md-code-block-header', 'code-block-toolbar'
    ];

    function isUIShallow(el) {
        if (!el || el.nodeType !== 1) return false;
        const tag = el.tagName.toLowerCase();
        if (tag === 'button') return true;
        if (tag === 'svg' || tag === 'path' || tag === 'i') return true;
        const role = (el.getAttribute('role') || '').toLowerCase();
        if (role === 'button' || role === 'toolbar' || role === 'menuitem') return true;
        const cls = (el.getAttribute('class') || '').toLowerCase();
        for (const hint of UI_CLASS_HINTS) {
            if (cls.includes(hint)) return true;
        }
        return false;
    }

    function isCopyOnly(el) {
        if (!el || el.nodeType !== 1) return false;
        const txt = (el.textContent || '').trim().toLowerCase();
        if (BUTTON_TEXTS.has(txt)) return true;
        return false;
    }

    // Detecta linguagem do bloco de código
    function detectLanguage(preEl, codeEl) {
        const candidates = [codeEl, preEl, preEl && preEl.parentElement];
        for (const el of candidates) {
            if (!el || el.nodeType !== 1) continue;
            const cls = (el.getAttribute('class') || '');
            let m = cls.match(/language-([a-z0-9+#_-]+)/i);
            if (m) return m[1].toLowerCase();
            m = cls.match(/lang(?:uage)?-([a-z0-9+#_-]+)/i);
            if (m) return m[1].toLowerCase();
            const dl = el.getAttribute('data-language') || el.getAttribute('data-lang');
            if (dl) return dl.toLowerCase();
        }
        // Tenta cabeçalho próximo (irmão anterior ou pai com header)
        let node = preEl;
        for (let i = 0; i < 3 && node; i++) {
            node = node.parentElement;
            if (!node) break;
            const hdr = node.querySelector('.code-block-header, .md-code-block-header, [class*="code-header"]');
            if (hdr) {
                const t = (hdr.textContent || '').trim().toLowerCase();
                const m = t.match(/\b(python|bash|sh|shell|powershell|pwsh|cmd|javascript|js|typescript|ts|json|html|css|sql|yaml|yml|xml|java|c|cpp|csharp|go|rust|ruby|php)\b/);
                if (m) return m[1];
            }
        }
        return '';
    }

    // ------------------------------------------------------------------
    // Conversão recursiva para Markdown
    // ------------------------------------------------------------------
    function convert(node) {
        if (!node) return '';
        if (node.nodeType === 3) { // texto
            return node.nodeValue || '';
        }
        if (node.nodeType !== 1) return '';

        const tag = node.tagName.toLowerCase();

        // Ignora elementos de interface
        if (isUIShallow(node)) return '';
        if (isCopyOnly(node)) return '';

        // Bloco de código: <pre> (pode conter <code>)
        if (tag === 'pre') {
            const codeEl = node.querySelector('code') || node;
            const lang = detectLanguage(node, codeEl);
            let code = codeEl.textContent || '';
            // Remove apenas uma quebra inicial/final comum
            code = code.replace(/^\n+/, '').replace(/\n+$/, '');
            const fence = '```';
            return `\n${fence}${lang}\n${code}\n${fence}\n`;
        }

        // Código inline
        if (tag === 'code') {
            const txt = node.textContent || '';
            if (!txt) return '';
            // Se contém quebra de linha, trata como bloco
            if (txt.includes('\n')) {
                return `\n\`\`\`\n${txt}\n\`\`\`\n`;
            }
            return '`' + txt + '`';
        }

        // Títulos
        if (/^h[1-6]$/.test(tag)) {
            const level = parseInt(tag[1], 10);
            const inner = childrenToText(node).trim();
            if (!inner) return '';
            return '\n' + '#'.repeat(level) + ' ' + inner + '\n';
        }

        // Separador
        if (tag === 'hr') return '\n---\n';

        // Quebra
        if (tag === 'br') return '\n';

        // Citação
        if (tag === 'blockquote') {
            const inner = childrenToText(node).trim();
            if (!inner) return '';
            const lines = inner.split('\n').map(l => '> ' + l).join('\n');
            return '\n' + lines + '\n';
        }

        // Listas
        if (tag === 'ul' || tag === 'ol') {
            const items = [];
            let idx = 1;
            for (const child of node.children) {
                const ctag = child.tagName.toLowerCase();
                if (ctag === 'li') {
                    const inner = childrenToText(child).trim().replace(/\n+/g, ' ');
                    if (inner) {
                        const prefix = tag === 'ol' ? `${idx}. ` : '- ';
                        items.push(prefix + inner);
                        idx++;
                    }
                } else {
                    const txt = childrenToText(child).trim();
                    if (txt) items.push(txt);
                }
            }
            return '\n' + items.join('\n') + '\n';
        }

        // Parágrafo
        if (tag === 'p') {
            const inner = childrenToText(node).trim();
            if (!inner) return '';
            return '\n' + inner + '\n';
        }

        // Tabela (conversão simples)
        if (tag === 'table') {
            const rows = [];
            for (const tr of node.querySelectorAll('tr')) {
                const cells = [];
                for (const cell of tr.querySelectorAll('th, td')) {
                    cells.push(childrenToText(cell).trim().replace(/\n+/g, ' '));
                }
                if (cells.length) rows.push('| ' + cells.join(' | ') + ' |');
            }
            if (rows.length >= 2) {
                const sep = '| ' + rows[0].split('|').slice(1, -1).map(() => '---').join(' | ') + ' |';
                return '\n' + rows[0] + '\n' + sep + '\n' + rows.slice(1).join('\n') + '\n';
            }
            return '\n' + rows.join('\n') + '\n';
        }

        // Div / span / outros: apenas percorre filhos
        return childrenToText(node);
    }

    function childrenToText(node) {
        let out = '';
        for (const child of node.childNodes) {
            out += convert(child);
        }
        return out;
    }

    // ------------------------------------------------------------------
    // Execução
    // ------------------------------------------------------------------
    if (!root) return '';
    const clone = root.cloneNode(true);

    // Remove elementos de interface conhecidos antes de converter
    const selectors = [
        'button',
        '[role="button"]',
        '[role="toolbar"]',
        'svg',
        '.ds-icon',
        '[class*="copy"]',
        '[class*="download"]',
        '[class*="toolbar"]',
        '[class*="action"]',
        '.code-block-header',
        '.md-code-block-header',
        '[class*="code-header"]'
    ];
    for (const sel of selectors) {
        try {
            clone.querySelectorAll(sel).forEach(el => {
                // Não remove se contiver <pre> ou <code> (evita apagar bloco real)
                if (el.querySelector && el.querySelector('pre, code')) return;
                el.remove();
            });
        } catch (e) { /* seletor inválido, ignora */ }
    }

    let md = childrenToText(clone);

    // Normaliza quebras de linha excessivas
    md = md.replace(/\r\n/g, '\n');
    md = md.replace(/[ \t]+\n/g, '\n');
    md = md.replace(/\n{3,}/g, '\n\n');

    return md.trim();
}
"""


async def extrair_resposta_markdown(locator):
    """
    Extrai o conteúdo da resposta como Markdown estruturado.
    Usa avaliação de JS no elemento para clonar e converter o DOM.
    """
    try:
        md = await locator.evaluate(EXTRACT_JS)
        if md and md.strip():
            return md
    except Exception as erro:
        print(f"[AVISO] Falha na extração estruturada: {erro}")

    # Fallback: inner_text simples (caso o JS falhe)
    try:
        return await locator.inner_text()
    except Exception:
        return ""


# ============================ Limpeza do Markdown ============================

# Palavras que, isoladas em uma linha fora de bloco de código, são artefatos de UI.
_UI_LINE_WORDS = {
    "copiar", "copy", "baixar", "download", "run", "executar",
    "edit", "editar", "save", "salvar", "share", "compartilhar",
    "regenerate", "regenerar",
}

# Linha que é apenas uma referência numérica isolada (ex: "-2", "-7", "-14")
# ou um número solto no início de linha seguido de espaço.
_RE_ISOLATED_NUM = re.compile(r"^\s*-?\d{1,3}\s*$")
_RE_LEADING_NUM = re.compile(r"^\s*-?\d{1,3}\s+(?=[A-Za-zÀ-ÿ])")


def limpar_markdown(md: str) -> str:
    """
    Limpeza conservadora do Markdown:
    - Remove linhas que são apenas rótulos de botões de UI.
    - Remove linhas que são apenas números isolados (artefatos de interface).
    - Não toca em conteúdo dentro de blocos de código (``` ... ```).
    - Não remove números que fazem parte de texto legítimo.
    """
    if not md:
        return ""

    linhas = md.split("\n")
    resultado = []
    dentro_codigo = False

    for linha in linhas:
        stripped = linha.strip()

        # Detecta início/fim de bloco de código
        if stripped.startswith("```"):
            dentro_codigo = not dentro_codigo
            resultado.append(linha)
            continue

        if dentro_codigo:
            resultado.append(linha)
            continue

        # Remove rótulos de botão isolados
        if stripped.lower() in _UI_LINE_WORDS:
            continue

        # Remove números isolados (ex: "-2", "-7", "-14")
        if _RE_ISOLATED_NUM.match(stripped):
            continue

        # Remove número no início de linha seguido de texto, apenas se for
        # claramente artefato (número pequeno com sinal negativo). Isso é
        # conservador: só remove quando há sinal negativo e o número é pequeno.
        m = _RE_LEADING_NUM.match(linha)
        if m and stripped.startswith("-") and len(stripped) <= 4:
            # Ex: "-2 algo" — provavelmente artefato; remove o número
            linha = linha[m.end():]
            resultado.append(linha)
            continue

        resultado.append(linha)

    # Remove linhas vazias consecutivas
    final = []
    vazias = 0
    for l in resultado:
        if l.strip() == "":
            vazias += 1
            if vazias <= 1:
                final.append("")
        else:
            vazias = 0
            final.append(l)

    return "\n".join(final).strip()


# ============================ Renderização no Terminal ============================

def _render_inline(texto: str) -> str:
    """Aplica cores a códigos inline (`code`) e negrito (**texto**)."""
    # Código inline
    texto = re.sub(
        r"`([^`\n]+)`",
        lambda m: f"{C.BRIGHT_YELLOW}{m.group(1)}{C.RESET}",
        texto,
    )
    # Negrito
    texto = re.sub(
        r"\*\*([^*\n]+)\*\*",
        lambda m: f"{C.BOLD}{m.group(1)}{C.RESET}",
        texto,
    )
    # Itálico
    texto = re.sub(
        r"(?<!\*)\*([^*\n]+)\*(?!\*)",
        lambda m: f"{C.ITALIC}{m.group(1)}{C.RESET}",
        texto,
    )
    return texto


def renderizar_markdown_terminal(md: str) -> str:
    """
    Converte Markdown em saída colorida para terminal.
    Reconhece títulos, listas, citações, separadores e blocos de código.
    """
    if not md:
        return ""

    linhas = md.split("\n")
    saida = []
    dentro_codigo = False
    lang = ""
    buffer_codigo = []

    LARGURA_BORDA = 60

    for linha in linhas:
        stripped = linha.strip()

        # Início de bloco de código
        if not dentro_codigo and stripped.startswith("```"):
            dentro_codigo = True
            lang = stripped[3:].strip()
            buffer_codigo = []
            continue

        # Fim de bloco de código
        if dentro_codigo and stripped == "```":
            dentro_codigo = False
            rotulo = lang.upper() if lang else "CÓDIGO"
            # Borda superior
            topo = f"{C.BRIGHT_CYAN}┌── {rotulo} " + "─" * max(1, LARGURA_BORDA - len(rotulo) - 5)
            saida.append(topo + C.RESET)
            # Conteúdo
            for cl in buffer_codigo:
                saida.append(f"{C.BRIGHT_CYAN}│{C.RESET} {C.BRIGHT_WHITE}{cl}{C.RESET}")
            # Borda inferior
            saida.append(f"{C.BRIGHT_CYAN}└" + "─" * LARGURA_BORDA + C.RESET)
            saida.append("")
            lang = ""
            buffer_codigo = []
            continue

        if dentro_codigo:
            buffer_codigo.append(linha)
            continue

        # Títulos
        m = re.match(r"^(#{1,6})\s+(.*)$", linha)
        if m:
            nivel = len(m.group(1))
            texto = m.group(2)
            if nivel == 1:
                saida.append(f"{C.BOLD}{C.BRIGHT_WHITE}{texto}{C.RESET}")
            elif nivel == 2:
                saida.append(f"{C.BOLD}{C.BRIGHT_CYAN}{texto}{C.RESET}")
            else:
                saida.append(f"{C.BOLD}{C.CYAN}{texto}{C.RESET}")
            continue

        # Separador
        if stripped == "---" or stripped == "***":
            saida.append(f"{C.BRIGHT_BLACK}{'─' * LARGURA_BORDA}{C.RESET}")
            continue

        # Citação
        if stripped.startswith(">"):
            conteudo = stripped[1:].strip()
            saida.append(f"{C.BRIGHT_BLACK}│{C.RESET} {C.ITALIC}{_render_inline(conteudo)}{C.RESET}")
            continue

        # Lista não ordenada
        m = re.match(r"^(\s*)[-*+]\s+(.*)$", linha)
        if m:
            indent = m.group(1)
            conteudo = m.group(2)
            saida.append(f"{indent}{C.BRIGHT_GREEN}•{C.RESET} {_render_inline(conteudo)}")
            continue

        # Lista ordenada
        m = re.match(r"^(\s*)(\d+)\.\s+(.*)$", linha)
        if m:
            indent = m.group(1)
            num = m.group(2)
            conteudo = m.group(3)
            saida.append(f"{indent}{C.BRIGHT_GREEN}{num}.{C.RESET} {_render_inline(conteudo)}")
            continue

        # Linha vazia
        if stripped == "":
            saida.append("")
            continue

        # Texto normal
        saida.append(_render_inline(linha))

    # Se o bloco de código não foi fechado (resposta truncada), renderiza mesmo assim
    if dentro_codigo and buffer_codigo:
        rotulo = lang.upper() if lang else "CÓDIGO"
        saida.append(f"{C.BRIGHT_CYAN}┌── {rotulo} (não fechado) " + "─" * 20 + C.RESET)
        for cl in buffer_codigo:
            saida.append(f"{C.BRIGHT_CYAN}│{C.RESET} {cl}")
        saida.append(f"{C.BRIGHT_CYAN}└" + "─" * LARGURA_BORDA + C.RESET)

    return "\n".join(saida)


def imprimir_resposta(md: str):
    """Imprime a resposta formatada com cabeçalho e rodapé visuais."""
    LARGURA = 60
    print()
    print(f"{C.BRIGHT_CYAN}═" * LARGURA + C.RESET)
    print(f"{C.BOLD}{C.BRIGHT_WHITE}  DSP - DeepSeekProxy// DEEPSEEK RESPONSE{C.RESET}")
    print(f"{C.BRIGHT_CYAN}═" * LARGURA + C.RESET)
    print()
    print(renderizar_markdown_terminal(md))
    print()
    print(f"{C.BRIGHT_CYAN}═" * LARGURA + C.RESET)


# ============================ Fluxo principal ============================

async def main():
    # 1. Garante Chrome rodando com CDP + perfil persistente.
    if not chrome_com_cdp_rodando():
        print("[ROBO] Chrome não está rodando com depuração remota. Tentando iniciar...")
        lancar_chrome()
        ok = await esperar_cdp()
        if not ok:
            print("[AVISO] Não consegui lançar o Chrome automaticamente neste ambiente.")
            mostrar_comando_manual()
            input("[ROBO] Pressione ENTER depois que abrir o Chrome com CDP na porta "
                  f"{CDP_PORT}...")
            if not chrome_com_cdp_rodando():
                print("[ERRO] CDP ainda não responde. Verifique se o Chrome abriu com "
                      "depuração remota ativa.")
                sys.exit(1)
    else:
        print("[ROBO] Chrome já está rodando com CDP na porta "
              f"{CDP_PORT}.")

    # 2. Conecta via Playwright/CDP.
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp(CDP_URL)

        context = browser.contexts[0]
        page = context.pages[0] if context.pages else await context.new_page()
        await page.goto(URL, wait_until="domcontentloaded")

        print("\n[ROBO] Navegador aberto no DeepSeek.")
        print("[ROBO] Se necessário, faça login no DeepSeek no Chrome.")
        input("[ROBO] Pressione ENTER aqui quando estiver na conversa...")

        # 3. Loop de prompt/resposta.
        while True:
            try:
                prompt = input("\nVocê: ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\n[ROBO] Encerrando.")
                break

            if prompt.lower() in ("sair", "exit", "quit"):
                break

            if not prompt:
                continue

            # Localiza a caixa de mensagem (textarea com fallback contenteditable).
            textarea = page.locator("textarea").last

            if await page.locator("textarea").count() == 0:
                editable = page.locator('[contenteditable="true"]').last

                if await editable.count() == 0:
                    print("[ERRO] Não encontrei a caixa de mensagem.")
                    print("[DICA] Verifique se você ainda está na página da conversa.")
                    continue

                await editable.fill(prompt)
                await editable.press("Enter")
            else:
                await textarea.fill(prompt)
                await textarea.press("Enter")

            print("[ROBO] Mensagem enviada. Aguardando resposta...")

            # Guarda o estado anterior para identificar a nova resposta.
            respostas = page.locator(ANSWER_SELECTOR)
            quantidade_anterior = await respostas.count()
            texto_anterior = (
                await respostas.nth(quantidade_anterior - 1).inner_text()
                if quantidade_anterior > 0 else ""
            )

            inicio = time.monotonic()
            ultima_mudanca = inicio
            ultimo_texto = ""
            resposta = ""
            iniciou = False

            while time.monotonic() - inicio < RESPONSE_TIMEOUT:
                await page.wait_for_timeout(POLL_INTERVAL_MS)

                quantidade = await respostas.count()

                if quantidade == 0:
                    continue

                texto_atual = (
                    await respostas.nth(quantidade - 1).inner_text()
                ).strip()

                if not texto_atual:
                    continue

                if quantidade > quantidade_anterior or texto_atual != texto_anterior:
                    iniciou = True

                if texto_atual != ultimo_texto:
                    ultimo_texto = texto_atual
                    resposta = texto_atual
                    ultima_mudanca = time.monotonic()

                # Considera a resposta estabilizada após 3 segundos sem alterações.
                if iniciou and resposta and time.monotonic() - ultima_mudanca >= STABILITY_SECONDS:
                    break

            if resposta:
                # Extrai o conteúdo estruturado do último elemento de resposta.
                try:
                    ultimo = respostas.nth(await respostas.count() - 1)
                    md = await extrair_resposta_markdown(ultimo)
                    md = limpar_markdown(md)
                    if md and md.strip():
                        imprimir_resposta(md)
                    else:
                        # Fallback: usa o texto plano já capturado
                        imprimir_resposta(resposta)
                except Exception as erro:
                    print(f"[AVISO] Falha ao extrair resposta estruturada: {erro}")
                    imprimir_resposta(resposta)
            else:
                print("[ERRO] Não consegui capturar uma resposta.")
                print("[INFO] Verifique se a mensagem foi enviada.")

        # Não fecha o Chrome: apenas encerra a conexão do script.
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
