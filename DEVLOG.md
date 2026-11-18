# DEVLOG — Assistente local (Jarvis)

**Atualizado:** 2026-11-16  
**Pasta do projeto:** `C:\Users\joaov\Documents\Codex\2026-11-16\v\outputs\jarvis`  
**Escopo:** registro do estado observado nesta data. “Implementado” descreve o código; “verificado” descreve somente o que foi executado nesta conferência.

> **Atualização posterior nesta data:** a seleção e o teste de microfone descritos na seção 11 foram adicionados depois do levantamento inicial abaixo. Para o estado atual, a seção 11 e o `STATUS.md` têm precedência sobre as observações anteriores sobre microfone ainda não selecionável.

## 1. Funcionalidades implementadas

- Chat de terminal em `jarvis.py`, usando o modelo local `qwen3:4b-instruct` pelo endpoint do Ollama `http://127.0.0.1:11434/api/chat`.
- Janela desktop em `app.pyw`, feita com Tkinter. Ela mantém mensagens na memória enquanto o processo está aberto e exibe respostas em fluxo.
- Integração com a bandeja do Windows via `pystray`: código para esconder/reabrir a janela e encerrar o app.
- Preferências em `assistant_settings.json`: nome do assistente, tema e cor. O arquivo presente nesta conferência contém `Pedro`, `dark` e `blue`.
- Menu lateral recolhível com cores azul, roxo e vermelho; botão superior para alternar claro/escuro; opção de seguir o tema do Windows.
- O app tenta iniciar o Ollama portátil em segundo plano se não encontrar a API ativa. Usa `local-profile` e `models` dentro da pasta do projeto.
- Entrada de voz com botão iniciar/parar. O código grava blocos do microfone em memória, converte-os para 16 kHz e usa Whisper local em português. Quando a transcrição termina, o texto é enviado pelo mesmo fluxo do chat.
- Áudio não é salvo como arquivo pelo código de captura; a transcrição usa o buffer em memória.

## 2. Arquivos criados, modificados ou excluídos

| Caminho | Estado | Função |
|---|---|---|
| `app.pyw` | Criado e modificado durante o desenvolvimento | Interface, tema, menu, bandeja, inicialização do Ollama e integração do chat/voz. |
| `voice_input.py` | Criado | Captura do microfone, conversão de taxa de amostragem e transcrição Whisper. |
| `jarvis.py` | Modificado | Cliente do Ollama; prompt aceita nome escolhido e a resposta pode ser transmitida em partes. A interface de terminal permanece no arquivo. |
| `requirements.txt` | Criado e atualizado | Dependências Python externas. |
| `preparar_assistente.bat` | Criado e ajustado | Cria `.venv` e instala as dependências listadas. |
| `iniciar_assistente.bat` | Criado | Inicia `app.pyw` com `pythonw.exe`, sem console. |
| `.gitignore` | Criado e atualizado | Ignora `.venv`, cache Python, preferências locais e `speech-models`. |
| `README.md` | Atualizado | Instruções, estrutura e limitações descritas ao longo do desenvolvimento. |
| `assistant_settings.json` | Arquivo de configuração presente | Preferências atuais: assistente `Pedro`, tema escuro, azul. |
| `speech-models/ggml-base.bin` | Modelo baixado | Modelo de voz Whisper base, 147.951.465 bytes (aprox. 141 MiB). |
| `.venv/` | Ambiente instalado localmente | Python e dependências do app; ignorado pelo `.gitignore`. |
| `DEVLOG.md`, `STATUS.md` | Criados neste registro | Histórico técnico e estado atual. |

`ollama-runtime/`, `models/` e `local-profile/` já estavam presentes antes desta atualização de relatório. Nenhum arquivo-fonte foi excluído durante esta etapa. A pasta não contém metadados Git; portanto não foi possível confirmar um diff ou histórico completo de exclusões com `git status`.

## 3. Bibliotecas e dependências instaladas

Python do ambiente: **3.14.3**. Dependências diretas declaradas em `requirements.txt` (sem versões fixadas):

- `Pillow` **13.0.0** — desenha o ícone da bandeja.
- `pystray` **0.19.5** — ícone e menu da bandeja.
- `pywhispercpp` **1.5.1** — bindings Python para `whisper.cpp`; o modo de aceleração do Whisper não foi medido.
- `sounddevice` **0.5.6** — captura de áudio do dispositivo padrão.

Dependências transitivas presentes em `.venv`: `numpy 2.5.5`, `cffi 2.1.1`, `pycparser 3.12`, `requests 2.34.2`, `tqdm 4.70.1`, `platformdirs 4.14.5`, `certifi 2026.10.23`, `charset-normalizer 3.5.2`, `idna 3.20`, `urllib3 2.8.0`, `colorama 0.4.6` e `six 1.17.0`.

Ollama portátil presente: **0.40.16**. Modelo de conversa disponível: **`qwen3:4b-instruct`**. O arquivo Whisper base está em `speech-models/`.

## 4. Alterações na arquitetura

O protótipo começou como um único cliente de terminal. A organização atual separa a interface e as integrações:

1. `app.pyw` cuida da janela Tkinter, da bandeja e dos eventos do usuário.
2. `jarvis.py` mantém o cliente HTTP local do Ollama e o prompt de sistema.
3. `voice_input.py` captura áudio com `sounddevice`, mantém os blocos numa fila em memória, reamostra para 16 kHz com NumPy e chama `pywhispercpp`.
4. Threads executam as chamadas de modelo fora da thread gráfica; uma fila de eventos devolve partes de resposta e resultados à interface.
5. O Ollama e os pesos dos dois modelos ficam locais ao projeto. Preferências são persistidas em JSON; histórico de conversa não é persistido.

## 5. Problemas encontrados e tratamento

- **Dependências de interface e voz ausentes inicialmente:** foi criado `.venv`, atualizado `requirements.txt` e instaladas as dependências nesse ambiente, sem alterar o Python global.
- **Python 3.14 e escolha do reconhecimento de fala:** `pywhispercpp 1.5.1` instalou com wheel Windows para o Python deste projeto. O Whisper base foi baixado para `speech-models/`.
- **Acesso local ao Ollama bloqueado na primeira checagem:** o ambiente da execução recusou a conexão a `127.0.0.1`; após liberar temporariamente o acesso de rede para verificação, a API local respondeu e o teste de chat foi concluído.
- **Bandeja falhou durante o smoke test:** a thread de `pystray` levantou `PermissionError: [WinError 5] Acesso negado` em `ChangeWindowMessageFilterEx`, no backend Win32 da biblioteca. A janela e a conexão ao Ollama chegaram a iniciar, mas o ícone não foi confirmado. A documentação da Microsoft descreve `ERROR_ACCESS_DENIED` para processos em integridade baixa; a execução aqui é gerenciada/restrita, então a causa pode ser específica deste ambiente. Isso não foi corrigido nem confirmado em uma sessão Windows normal. [Documentação Microsoft](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-changewindowmessagefilterex)
- **Aviso Tcl no fim do smoke test:** o harness destruiu diretamente uma janela Tk oculta enquanto havia callback `after` pendente, gerando `invalid command name ... _process_events`. Esse encerramento não reproduziu o fluxo normal do `mainloop`; é registrado como aviso do harness, não como defeito confirmado no encerramento normal.
- **Nenhuma gravação real foi feita:** a transcrição de fala e a qualidade de reconhecimento continuam sem confirmação com fala humana.

## 6. Funcionalidades verificadas

| Verificação executada | Resultado observado | O que comprova |
|---|---|---|
| `python -m py_compile app.pyw jarvis.py voice_input.py` | Sucesso | Os três arquivos compilam sintaticamente. |
| Importar Pillow, pystray, pywhispercpp, sounddevice e `VoiceInput` no `.venv` | Sucesso | Dependências instaladas e módulos importáveis. |
| `GET /api/tags` local | `qwen3:4b-instruct` listado | Ollama e modelo local estavam disponíveis. |
| `POST /api/chat` local com pergunta curta | Qwen respondeu `OK` | A chamada real ao modelo pelo endpoint Ollama funciona. |
| `ollama ps` após a chamada | 100% GPU, contexto 4096, runner `llamacpp`, uso reportado de 3,2 GB | O modelo carregou e usou a GPU nesta execução. |
| Construção oculta de `AssistantWindow` e inspeção dos widgets | Janela, transcript, sidebar, botão de tema e botão de microfone criados; estado `backend_ready=True` | Inicialização dos widgets e detecção do Ollama; não comprova interação visual nem envio pelo botão da janela. |
| Carregar Whisper base e transcrever 1 segundo de silêncio sintético | Modelo carregou; retornou 1 segmento | Biblioteca, arquivo do modelo e caminho de transcrição processam uma entrada silenciosa; não comprova precisão de fala. |
| Consultar dispositivo de entrada do Windows | `SteelSeries Sonar - Microphone`, 2 canais, 44.100 Hz | O sistema expõe um dispositivo padrão; o microfone não foi aberto nem gravou áudio. |

## 7. Funcionalidades ainda incompletas

- Exercitar o chat pelo botão da janela, não apenas pela API direta.
- Confirmar visualmente sidebar, tema, cores, bandeja, reabertura e encerramento numa sessão Windows normal.
- Fazer uma gravação autorizada pelo usuário e avaliar a transcrição de português brasileiro de ponta a ponta.
- Decidir se a transcrição deve ser enviada imediatamente ou exibida para revisão antes do envio. O código atual envia automaticamente depois de parar a gravação.
- Pesquisa web com resultados e fontes.
- Abrir aplicativos por uma lista de permissões.
- Integração de e-mail com autorização OAuth e confirmação antes de enviar.
- Memória persistente de conversa ou fatos escolhidos pelo usuário.
- Síntese de voz (TTS), palavra de ativação e inicialização junto com o Windows.
- Empacotamento como `.exe`; atualmente o app depende do Python e do `.venv`.

## 8. Erros conhecidos e limitações

- O funcionamento do ícone de bandeja está **não verificado**: `pystray` falhou no ambiente restrito com WinError 5. É necessário repetir o teste na sessão normal do usuário.
- A interface foi criada em janela oculta para o smoke test; aparência e interações não foram inspecionadas visualmente.
- A captura usa o dispositivo padrão do Windows; não há seletor de microfone nem indicador de nível de entrada.
- A amostra é gravada até o usuário clicar em **Parar**; não há limite de duração nem detecção de silêncio. A captura acumula blocos em memória.
- Reamostragem atual usa interpolação NumPy simples; a qualidade pode variar. O reconhecimento com fala real ainda não foi avaliado.
- A transcrição é enviada automaticamente ao chat, sem etapa de revisão. É aceitável para conversa simples, mas ações futuras devem ter confirmação separada.
- O histórico do chat se perde ao encerrar o app. Apenas nome, tema e cor são persistidos.
- `requirements.txt` não fixa versões; instalações futuras podem resolver versões diferentes.
- Não há suite automatizada de testes nem repositório Git nesta pasta.

## 9. Decisões técnicas e justificativas

- **Python/Tkinter:** reaproveita a linguagem do protótipo e a biblioteca de interface já incluída no Python.
- **Ollama + Qwen local:** mantém a conversa no computador e evita cobrança por chamada de API. O teste direto confirmou resposta local e uso da GPU nesta máquina.
- **Threads + fila de eventos:** evita bloquear a janela enquanto Ollama ou Whisper processam.
- **`pystray`:** fornece ícone/menu de bandeja sem implementar mensagens Win32 à mão. A execução ainda precisa ser validada fora do ambiente restrito.
- **`pywhispercpp` + Whisper base:** escolhido por ter wheel Windows para o Python 3.14 deste ambiente e disponibilizar modelo multilíngue local. O modelo ocupa cerca de 142 MiB; não foi comparado em precisão nem aceleração com outras opções nesta máquina. [Modelo Whisper base](https://github.com/ggml-org/whisper.cpp/blob/master/models/README.md)
- **`sounddevice` com gravação explícita:** o microfone só é aberto depois do clique em **Falar**. A implementação mantém os bytes em memória e reamostra o dispositivo padrão para a taxa exigida pelo Whisper.
- **Configuração JSON local:** simples de inspecionar e editar; guarda nome/tema/cor, sem salvar o histórico.
- **`.venv` no projeto:** isola as dependências do Jarvis do Python global; `.gitignore` impede incluir o ambiente e modelos grandes num futuro repositório.

## 10. Próximas etapas recomendadas

1. Abrir `iniciar_assistente.bat` numa sessão normal do Windows e validar bandeja, recolher/abrir, temas e cores. Se o WinError 5 se repetir, escolher um fallback ou substituir a abordagem de bandeja.
2. Fazer uma interação de texto completa pela janela e confirmar que a resposta em fluxo aparece corretamente.
3. Com o usuário presente, permitir acesso ao microfone, ditar uma frase curta e comparar a transcrição com o que foi falado. Corrigir seleção de dispositivo, captura ou reamostragem conforme o resultado.
4. Decidir se o texto reconhecido deve ser revisado antes de enviar. Manter confirmação explícita antes de futuras ações externas, como e-mail.
5. Adicionar testes automatizados para cliente Ollama, conversão de áudio e estados da interface quando a arquitetura estiver estável.
6. Avaliar e fixar versões de dependências para tornar a instalação repetível.
7. Depois do uso básico estável, adicionar pesquisa web com fontes, ações locais allowlistadas e só então OAuth de e-mail.
8. Considerar empacotar em `.exe` e iniciar com Windows depois de estabilizar instalação e bandeja.

## 11. Atualização — configurações de microfone

- `voice_input.py` agora lista entradas usando `sounddevice.query_devices()`, filtra dispositivos com `max_input_channels > 0`, e aceita `device_index` no construtor. Tanto `RawInputStream` da gravação para Whisper quanto o teste curto recebem esse índice explicitamente. O samplerate vem das propriedades do mesmo dispositivo.
- `app.pyw` agora inclui a página Configurações acessível pela barra lateral, com dropdown, atualização da lista, indicação do dispositivo e botão **Testar microfone**. A seleção é salva em `assistant_settings.json` como `input_device` e aplicada ao objeto `VoiceInput` na sessão atual e nas seguintes.
- O teste captura 0,8 s diretamente com `sounddevice.rec`, calcula nível RMS em memória e não cria arquivo de áudio. Erros de acesso são mostrados como aviso; lista vazia e dispositivo salvo ausente têm mensagens na página.
- Verificações executadas após a alteração: `py_compile` passou; teste com `sounddevice` simulado confirmou filtragem de entradas e que `RawInputStream` recebeu o índice 2 e samplerate daquele dispositivo; enumeração real listou entradas no computador. Não foi feita gravação real, teste visual da página nem reinicialização manual do app.
- Limitação: os índices de dispositivo vêm do PortAudio e podem mudar quando drivers/dispositivos são alterados. Se o índice salvo desaparecer, a página avisa e permite escolher outro; uma alteração de ordem que ainda aponte a um índice válido pode exigir conferência pelo usuário.

## 12. Correção — erro `NoneType.flush` na transcrição

- A captura de tela correspondia à inicialização/transcrição do Whisper executada pelo `pythonw.exe`, que não fornece `sys.stderr` como um fluxo de arquivo. `pywhispercpp` recebeu `redirect_whispercpp_logs_to=None`; na versão instalada, essa opção tenta executar `sys.stderr.flush()`, causando `'NoneType' object has no attribute 'flush'`.
- Alterado em `voice_input.py` para `redirect_whispercpp_logs_to=False`, opção documentada pela biblioteca para não redirecionar stderr e que evita acessar o fluxo ausente.
- Verificação: `VoiceInput.transcribe()` foi executada com o modelo Whisper real e `sys.stderr=None` usando áudio sintético de silêncio; concluiu sem a exceção. A transcrição sintética não é teste de precisão. `py_compile` também passou. É necessário confirmar no app aberto com `pythonw.exe` e fala real.
