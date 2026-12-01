<div align="center">

# 🖱️ MacroMouse

**Gravador de macros de mouse simples e leve para Windows.**
Grave, pause, pare e repita os movimentos e cliques do mouse quantas vezes quiser.

![Python](https://img.shields.io/badge/Python-3.8%2B-3776AB?logo=python&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6?logo=windows&logoColor=white)
![Sem dependências](https://img.shields.io/badge/depend%C3%AAncias-nenhuma-brightgreen)

<img src="screenshots/pronto.png" alt="Tela principal do MacroMouse" width="340">

</div>

---

## ✨ Funcionalidades

| | Função | Descrição |
|---|---|---|
| ⏺ | **Gravar** | Grava movimentos e cliques do mouse (esquerdo, direito e meio) |
| ⏸ | **Pausar / Continuar** | Funciona na gravação e na reprodução; o tempo pausado não entra na macro |
| ⏹ | **Parar** | Interrompe a qualquer momento, sem deixar botão do mouse "preso" |
| 🔁 | **Repetir** | Campo de quantidade de repetições (`0` = infinito) |
| 💾 | **Abrir / Salvar** | Salva macros em `.json` e importa arquivos `.mrf` do *Macro Recorder* |

Outros detalhes:

- ⌨️ **Atalhos globais** funcionam mesmo com a janela em segundo plano.
- 📌 A janela fica sempre por cima das outras.
- 🧠 Lembra o último arquivo aberto e a quantidade de repetições.
- 🖥️ Suporta múltiplos monitores e escala de tela (125%, 150%...).
- 🟢 Mantém o status ativo no Teams/Slack: a reprodução gera entrada real de mouse e impede a tela de apagar.
- 🪶 Um único arquivo, sem nenhuma biblioteca externa.

## 📸 Capturas de tela

<div align="center">

| Gravando | Reproduzindo | Pausado |
|:---:|:---:|:---:|
| <img src="screenshots/gravando.png" width="260"> | <img src="screenshots/reproduzindo.png" width="260"> | <img src="screenshots/pausado.png" width="260"> |

</div>

## ⬇️ Download (sem precisar de Python)

Baixe o **`MacroMouse.exe`** na página de [**Releases**](https://github.com/sttavo/MacroMouse/releases/latest) e dê dois cliques. Não precisa instalar nada.

> ⚠️ Por ser um `.exe` sem assinatura digital, o Windows SmartScreen pode exibir um aviso.
> Clique em **Mais informações → Executar assim mesmo**. Alguns antivírus também podem acusar
> falso positivo em executáveis gerados com PyInstaller; nesse caso use a versão em Python abaixo.

## 🚀 Instalação (versão Python)

1. Instale o [Python 3.8+](https://www.python.org/downloads/) (marque **"Add Python to PATH"** na instalação).
2. Baixe o projeto:
   ```bash
   git clone https://github.com/sttavo/MacroMouse.git
   ```
   ou clique em **Code → Download ZIP** e extraia.
3. Dê **dois cliques** em `MacroMouse.pyw`. Pronto! 🎉

> 💡 Como o arquivo é `.pyw`, ele abre sem a janela preta do terminal.
> Se preferir pelo terminal: `python MacroMouse.pyw`

## 🎮 Como usar

### Gravar uma macro
1. Clique em **⏺ Gravar** (ou aperte `F9`).
2. Faça os movimentos e cliques que deseja gravar.
3. Aperte `F12` (ou clique em **⏹ Parar**) para encerrar.

> Os cliques feitos nos botões do próprio MacroMouse são ignorados automaticamente.

### Reproduzir
1. Defina em **Repetir** quantas vezes a macro deve rodar (`0` = infinito).
2. Clique em **▶ Reproduzir** (ou `F10`).
3. Use `F11` para pausar/continuar e `F12` para parar.

### Salvar e abrir
- **Salvar...** grava a macro atual em um arquivo `.json`.
- **Abrir...** carrega um `.json` do MacroMouse ou um `.mrf` do Macro Recorder.

## ⌨️ Atalhos

| Tecla | Ação |
|:---:|---|
| `F9` | Gravar |
| `F10` | Reproduzir |
| `F11` | Pausar / Continuar |
| `F12` | Parar |

> ⚠️ Durante a reprodução o mouse fica "ocupado" pela macro; use `F12` para parar.

## 📂 Formato do arquivo

As macros são salvas em JSON legível. Cada evento é `[tempo_em_segundos, tipo, x, y, botão?]`:

```json
{
  "version": 1,
  "events": [
    [0.0,   "move", 500, 300],
    [0.25,  "down", 500, 300, "left"],
    [0.31,  "up",   500, 300, "left"]
  ]
}
```

### Compatibilidade com Macro Recorder (`.mrf`)
É possível importar arquivos `.mrf` do aplicativo *Macro Recorder*. Por enquanto apenas os **movimentos do mouse** são importados; outros tipos de evento são ignorados (com aviso).

## 📦 Gerar o .exe

O executável é gerado com [PyInstaller](https://pyinstaller.org/). Basta rodar:

```bat
build.bat
```

O script instala as dependências de build (`requirements-dev.txt`) e gera **`dist\MacroMouse.exe`**,
um arquivo único que abre sem janela de terminal. Ou, manualmente:

```bash
pip install -r requirements-dev.txt
python -m PyInstaller --onefile --windowed --name MacroMouse MacroMouse.pyw
```

> No `.exe`, o arquivo de configurações (`MacroMouse.settings.json`) é salvo na mesma pasta do executável.

## 🛠️ Limitações conhecidas

- A rolagem da roda do mouse ainda não é gravada.
- Teclado não é gravado (somente mouse).
- Apenas Windows.

---

<div align="center">
Feito com ☕ e Python
</div>
