# 🧅 DSP - DeepSeekProxy - #OpenSource

### Interface de terminal para interação com o DeepSeek usando Python, Playwright e Chrome DevTools Protocol (CDP).

**Versão:** 1.0  
**Status:** Funcional  
**Desenvolvimento:** Gabriel Machado

---

## 📌 Sobre o projeto

O **DSP - DeepSeekProxy** é uma ferramenta desenvolvida em Python que permite interagir com o chatbot DeepSeek diretamente pelo terminal do Windows.

Utilizando o Google Chrome, Playwright e Chrome DevTools Protocol (CDP), o projeto automatiza o envio de mensagens e a captura das respostas através da interface web oficial do DeepSeek.

A proposta é proporcionar uma experiência simples e prática, permitindo que o usuário envie prompts e receba respostas sem precisar interagir manualmente com a caixa de mensagens do navegador.

## ⚙️ Funcionalidades

- Inicialização automática do Google Chrome com depuração remota.
- Conexão com o navegador utilizando Playwright e CDP.
- Utilização de perfil persistente do Chrome.
- Persistência local de cookies e sessões.
- Inicialização manual alternativa do navegador.
- Acesso automático à interface web do DeepSeek.
- Autenticação manual pelo navegador.
- Envio de prompts diretamente pelo terminal.
- Captura automática das respostas.
- Monitoramento da estabilidade do conteúdo recebido.
- Exibição das respostas no console.
- Encerramento da conexão sem fechar o Chrome.

## 🧰 Tecnologias utilizadas

| Tecnologia | Finalidade |
|---|---|
| Python 3 | Linguagem principal |
| Playwright | Automação do navegador |
| Google Chrome | Navegador utilizado |
| Chrome DevTools Protocol | Comunicação com o navegador |
| asyncio | Execução assíncrona |
| subprocess | Inicialização de processos |

---

# 📥 Instalação

## 1. Requisitos

Antes de começar, instale os seguintes programas:

- Windows 10 ou Windows 11.
- Python 3.10 ou superior.
- Google Chrome.
- Git (opcional, mas recomendado).
- Conexão com a internet.

Links oficiais:

- Python: https://www.python.org/downloads/
- Google Chrome: https://www.google.com/chrome/
- Git: https://git-scm.com/downloads
- DeepSeek: https://chat.deepseek.com/

**Importante:** durante a instalação do Python no Windows, marque a opção `Add Python to PATH`, caso esteja disponível.

## 2. Baixando o DSP - DeepSeekProxy

Existem duas maneiras de obter o projeto.

### Opção A — Clonando pelo Git

Abra o PowerShell e execute:

```powershell
git clone https://github.com/secdevdf/DSP-DeepSeekProxy.git
```

Entre na pasta:

```powershell
cd DSP - DeepSeekProxy
```

Substitua `SEU-USUARIO` pelo usuário responsável pelo repositório no GitHub.

### Opção B — Download pelo GitHub

1. Acesse o repositório do DSP - DeepSeekProxy.
2. Clique no botão verde `Code`.
3. Selecione `Download ZIP`.
4. Extraia o arquivo baixado.
5. Abra o PowerShell dentro da pasta extraída.

## 3. Criando o ambiente virtual (venv)

O ambiente virtual mantém as dependências do projeto isoladas das demais instalações Python do computador.

Dentro da pasta do DSP - DeepSeekProxy, execute:

```powershell
python -m venv venv
```

Isso criará uma pasta chamada `venv` contendo o ambiente virtual do projeto.

## 4. Ativando o ambiente virtual

No PowerShell, execute:

```powershell
.\venv\Scripts\Activate.ps1
```

Se tudo funcionar corretamente, o terminal apresentará algo semelhante a:

```text
(venv) PS C:\...\DSP - DeepSeekProxy>
```

O prefixo `(venv)` indica que o ambiente virtual está ativo.

### Caso o PowerShell bloqueie a ativação

Se aparecer uma mensagem informando que a execução de scripts está desabilitada, execute:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Confirme a alteração quando solicitado e tente novamente:

```powershell
.\venv\Scripts\Activate.ps1
```

Essa configuração altera a política de execução para o usuário atual do Windows.

**Alternativa:** pelo CMD, você pode ativar o ambiente com:

```cmd
venv\Scripts\activate.bat
```

## 5. Instalando as dependências com PIP

Com o ambiente virtual ativado, atualize o gerenciador de pacotes:

```powershell
python -m pip install --upgrade pip
```

Agora instale o Playwright:

```powershell
pip install playwright
```

O DSP - DeepSeekProxy utiliza o Google Chrome instalado no sistema através do CDP, portanto não é necessário executar `playwright install chromium`.

### Verificando a instalação

Execute:

```powershell
pip show playwright
```

Se as informações do pacote forem exibidas, a instalação foi concluída.

## 6. Executando o DSP - DeepSeekProxy

Com todas as dependências instaladas e o ambiente virtual ativado, execute:

```powershell
python .\deepseek_unico.py
```

Pronto! O DSP - DeepSeekProxy tentará iniciar o Chrome automaticamente.

---

# 🚀 Primeiro uso

Na primeira execução, o programa poderá criar automaticamente os diretórios necessários:

```text
DSP - DeepSeekProxy/
│
├── deepseek_unico.py
├── venv/
├── deepseek_profile/
└── _temp/
```

**Descrição:**

- `deepseek_unico.py`: script principal.
- `venv/`: ambiente virtual Python.
- `deepseek_profile/`: perfil persistente do Chrome.
- `_temp/`: arquivos temporários utilizados pelo Playwright.

O usuário deverá realizar o login manualmente no DeepSeek, caso ainda não esteja autenticado.

Após entrar na conversa, volte ao terminal e pressione ENTER.

## 💬 Utilização

Após a inicialização, o terminal apresentará:

```text
Você:
```

Digite sua mensagem e pressione ENTER.

### Exemplo

```text
Você: Boa tarde, quanto é 25 * 20?

[ROBO] Mensagem enviada. Aguardando resposta...

============================================================
DEEPSEEK:
============================================================
Boa tarde! 25 * 20 = 500.
============================================================

Você:
```

### Encerrando o programa

Digite:

```text
sair
```

Também são aceitos:

```text
exit
quit
```

O script encerrará sua conexão com o navegador, mas não fechará o Chrome.

---

# 🔧 Configurações

As principais configurações podem ser alteradas no início do arquivo `deepseek_unico.py`.

### Caminho do Chrome

```python
CHROME_EXE = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
```

Se o Chrome estiver instalado em outro local, ajuste o caminho.

### Porta CDP

```python
CDP_PORT = 9222
CDP_URL = f"http://127.0.0.1:{CDP_PORT}"
```

A porta 9222 é utilizada para estabelecer a comunicação entre o Playwright e o navegador.

### Perfil persistente

```python
PROFILE_DIR = Path(__file__).resolve().parent / "deepseek_profile"
```

Armazena os dados do perfil utilizado pelo Chrome, permitindo preservar a sessão entre execuções, enquanto ela continuar válida.

### Diretório temporário

```python
TEMP_DIR = Path(__file__).resolve().parent / "_temp"
```

Utiliza um diretório temporário próprio para evitar problemas de permissão no diretório TEMP padrão do Windows.

### Tempos de espera

```python
RESPONSE_TIMEOUT = 180.0
POLL_INTERVAL_MS = 500
STABILITY_SECONDS = 3.0
CDP_WAIT_TIMEOUT = 25
```

| Parâmetro | Descrição |
|---|---|
| RESPONSE_TIMEOUT | Tempo máximo de espera pela resposta |
| POLL_INTERVAL_MS | Intervalo de verificação do conteúdo |
| STABILITY_SECONDS | Tempo sem alterações para considerar a resposta estabilizada |
| CDP_WAIT_TIMEOUT | Tempo máximo de espera pela disponibilidade do CDP |

---

# 🖥️ Inicialização manual do Chrome

Caso a inicialização automática falhe, o DSP - DeepSeekProxy exibirá um comando para abrir o Chrome manualmente.

O comando seguirá este formato:

```powershell
& "CAMINHO_DO_CHROME" --remote-debugging-port=9222 --user-data-dir="CAMINHO_DO_PERFIL" --no-first-run --no-default-browser-check
```

Copie o comando apresentado pelo próprio programa e cole no PowerShell.

Depois que o Chrome abrir, retorne ao terminal do DSP - DeepSeekProxy e pressione ENTER.

**Atenção:** no PowerShell, execute o comando em uma única linha. A barra invertida (`\`) não funciona como continuação de linha.

---

# 🛠️ Solução de problemas

### Erro: Python não reconhecido

Verifique se o Python está instalado e configurado no PATH.

Teste:

```powershell
python --version
```

### Erro: Não foi possível ativar o venv

Verifique se o ambiente virtual foi criado:

```powershell
python -m venv venv
```

Depois tente novamente:

```powershell
.\venv\Scripts\Activate.ps1
```

### Erro: No module named 'playwright'

Ative o ambiente virtual e execute:

```powershell
pip install playwright
```

### Erro: Chrome não está rodando com depuração remota

Verifique se o navegador foi iniciado com:

```text
--remote-debugging-port=9222
```

Verifique também se a porta não está sendo utilizada por outro processo.

### Erro: EPERM — operation not permitted, mkdtemp

Esse erro pode ocorrer quando o Playwright não consegue criar arquivos temporários no diretório padrão do Windows.

O DSP - DeepSeekProxy utiliza o diretório local `_temp` para contornar esse problema.

Verifique se o usuário possui permissão de escrita na pasta do projeto.

### Erro: Não encontrei a caixa de mensagem

Verifique se:

- O DeepSeek terminou de carregar.
- Você está na página de conversa.
- Sua sessão está autenticada.
- A interface do DeepSeek não sofreu alterações que afetem os seletores utilizados.

### Erro: Não consegui capturar uma resposta

Verifique sua conexão com a internet e se o DeepSeek recebeu a mensagem.

Se necessário, aumente o valor de `RESPONSE_TIMEOUT`.

---

# 🔐 Segurança e privacidade

O DSP - DeepSeekProxy utiliza um perfil local do Chrome para preservar a sessão do usuário.

Alguns cuidados importantes:

- Não compartilhe a pasta `deepseek_profile`.
- Não publique cookies ou dados de autenticação.
- Não exponha a porta CDP à rede.
- Mantenha o Chrome atualizado.
- Utilize o projeto somente em contas e ambientes autorizados.

A porta CDP permite controle significativo do navegador. Mantenha seu acesso restrito ao próprio computador.

---

# 📁 Estrutura recomendada para distribuição

```text
DSP - DeepSeekProxy/
│
├── deepseek_unico.py
├── README.md
├── requirements.txt
├── .gitignore
│
├── venv/                 # Não distribuir
├── deepseek_profile/     # Não distribuir
└── _temp/                # Não distribuir
```

### requirements.txt

Para instalar as dependências através de um único comando, disponibilize um arquivo `requirements.txt` com:

```text
playwright
```

Assim, a instalação poderá ser realizada com:

```powershell
pip install -r requirements.txt
```

### .gitignore

Recomendamos utilizar o seguinte conteúdo:

```gitignore
venv/
.venv/
__pycache__/
*.py[cod]

deepseek_profile/
_temp/

.env
*.log
```

Esses arquivos e diretórios não devem ser enviados ao repositório público.

---

# ⚠️ Aviso legal

O DSP - DeepSeekProxy é um projeto independente e não possui vínculo oficial com a DeepSeek ou com o Google.

Seu funcionamento depende da disponibilidade da interface web do DeepSeek e dos seletores utilizados para identificar os elementos da página.

Alterações na interface do serviço poderão exigir atualizações no código.

O usuário é responsável pelo uso adequado da ferramenta, respeitando os termos de serviço das plataformas envolvidas.

---

# 👨‍💻 Créditos

**Projeto:** DSP - DeepSeekProxy  
**Desenvolvimento:** Gabriel Machado  
**Linguagem:** Python  
**Automação:** Playwright + Chrome DevTools Protocol

---

### 🧅 DSP - DeepSeekProxy

*Terminal Interface. Persistent Session. Direct Interaction.*

**by Gabriel Machado**
