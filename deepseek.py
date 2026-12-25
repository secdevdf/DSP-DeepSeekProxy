"""
DSP - DeepSeekProxy — único script.

O que faz (tudo aqui, em um só arquivo):
1. Tenta abrir o Google Chrome com um perfil persistente (user-data-dir) e
   depuração remota (--remote-debugging-port=9222).
   - Se não conseguir lançar (ambiente restrito), mostra o comando exato
     para você abrir o Chrome manualmente e espera você fazer isso.
2. Conecta via CDP (Playwright) ao chat.deepseek.com.
3. Espera você fazer login manualmente no Chrome.
4. Depois volta ao terminal deste script: você digita prompts e recebe
   as respostas do DeepSeek.

Baseado na versão v1 (a mais simples que funcionou).
Nunca fecha o Chrome: apenas encerra a conexão do script ao digitar "sair".
"""
import os
import tempfile
import asyncio
import subprocess
import sys
import time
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
# NOTA: evite pastas sincronizadas pelo OneDrive (pode travar o lock do Chrome).
# Se tiver problemas, mude para um caminho fora do OneDrive, ex:
#   PROFILE_DIR = Path(r"C:\Users\gabri\DSP - DeepSeekProxy_profile")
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
        raise FileNotFoundError(
            f"Chrome não encontrado em: {CHROME_EXE}"
        )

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

        # 3. Loop de prompt/resposta (mesmo comportamento da v1).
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
                print("\n" + "=" * 60)
                print("DEEPSEEK:")
                print("=" * 60)
                print(resposta)
                print("=" * 60)
            else:
                print("[ERRO] Não consegui capturar uma resposta.")
                print("[INFO] Verifique se a mensagem foi enviada.")

        # Não fecha o Chrome: apenas encerra a conexão do script.
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
