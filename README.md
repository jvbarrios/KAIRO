# Assistente local

Esta etapa transforma a conversa do terminal em uma janela própria do Windows. O modelo continua sendo o Qwen3 local, atendido pelo Ollama que já está dentro desta pasta.

## O que esta versão faz

- Abre uma janela de conversa fora do VS Code.
- Pergunta o nome do assistente na primeira abertura e guarda a escolha em `assistant_settings.json`.
- Tem um menu lateral que pode ser aberto e escondido pelo botão no canto superior esquerdo.
- Permite escolher azul, roxo ou vermelho no menu lateral; a cor escolhida também aparece no ícone da bandeja.
- Tem um botão no canto superior direito para alternar entre modo claro e escuro. O menu lateral permite voltar a seguir o tema do Windows.
- Guarda o nome, o tema e a cor escolhidos em `assistant_settings.json`.
- Tem o botão **Falar**: clique para começar a gravação e clique em **Parar** quando terminar.
- Transcreve a fala em português com Whisper no próprio computador e envia o texto reconhecido para o Qwen.
- Mantém o áudio temporário apenas na memória; o app não grava um arquivo de áudio.
- Mostra as respostas enquanto são geradas.
- Coloca um ícone na bandeja do Windows. Fechar a janela a esconde; use o menu do ícone para abri-la de novo ou encerrar o app.
- Inicia o Ollama em segundo plano se ele ainda não estiver aberto. Ao encerrar o app, fecha apenas o processo do Ollama que ele próprio iniciou.
- Mantém a conversa apenas na memória enquanto o app está aberto. Guarda as preferências de nome, tema e cor.

O app ainda não pesquisa na internet e não controla programas ou envia e-mails.

## Primeira utilização

1. Abra `preparar_assistente.bat` uma vez. Ele cria um ambiente Python separado nesta pasta e instala as bibliotecas usadas pelo app.
2. Abra `iniciar_assistente.bat` para conversar. A janela pode ser fechada sem sair do app; ele permanece na bandeja do Windows.
3. Para encerrar, clique com o botão direito no ícone e escolha **Encerrar**.

O modelo de fala Whisper base ocupa cerca de 142 MB e fica na pasta `speech-models`. Ele já foi baixado nesta cópia do projeto. Se o Windows perguntar, permita o acesso do aplicativo ao microfone.

O app depende do Python instalado no Windows. O ambiente isolado fica em `.venv`; para recriá-lo, abra `preparar_assistente.bat` novamente.

## Conversa no terminal

O arquivo `jarvis.py` ainda permite usar a versão simples pelo terminal:

```powershell
python jarvis.py
```

Digite `/limpar` para começar uma conversa nova ou `/sair` para fechar.

## Como revisar o código

- `app.pyw` monta a janela, a bandeja do Windows e o início do Ollama.
- `jarvis.py` conversa com a API local do Ollama e monta as instruções iniciais do assistente.
- `voice_input.py` captura o microfone e converte o áudio em texto localmente.
- `assistant_settings.json` é criado na primeira abertura para guardar o nome, o modo claro/escuro e a cor escolhida.
- `requirements.txt` lista as bibliotecas do ícone da bandeja e do microfone.

O app não salva mensagens nem envia áudio para uma API externa. A transcrição de voz roda localmente; as mensagens de texto seguem para `127.0.0.1:11434`, o serviço do Ollama no próprio computador.

## Se algo não abrir

- Se aparecer uma mensagem dizendo que faltam dependências, abra `preparar_assistente.bat`.
- Se o modelo não for encontrado, confira se a pasta `models` continua nesta pasta do projeto.
- Se o ícone não aparecer imediatamente, confira também os ícones ocultos perto do relógio do Windows.
