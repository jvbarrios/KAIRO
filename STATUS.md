# STATUS — Assistente local (Jarvis)

**Atualizado:** 2026-11-16  
**Estado geral:** MVP local com chat e configuração de microfone implementados. A integração por código foi verificada com dispositivos simulados; a gravação física e a validação visual ainda dependem de teste manual no Windows.

**Correção recente:** resolvido o erro `'NoneType' object has no attribute 'flush'` na inicialização do Whisper via `pythonw.exe`; verificação sintética com `sys.stderr=None` passou. Falta confirmar com fala real no app.

## Microfone

- Página **Configurações** acessível pela barra lateral, com dropdown de dispositivos de entrada, atualização da lista e botão **Testar microfone**.
- A escolha é salva em `assistant_settings.json` (`input_device`) e recuperada ao iniciar. O índice selecionado é enviado ao `VoiceInput`; a gravação para Whisper abre explicitamente esse dispositivo.
- O teste captura 0,8 segundo em memória e mede RMS; não salva áudio.
- Nenhuma entrada: a página informa que não encontrou microfones. Se o índice salvo não estiver listado, avisa e permite selecionar outro. Falhas ao abrir o dispositivo geram aviso.

## Verificações executadas

- `py_compile` de `app.pyw`, `jarvis.py` e `voice_input.py`: passou.
- Teste controlado com `sounddevice` simulado: a listagem filtrou dispositivos sem canais de entrada e a gravação passou `device=2` e o samplerate correspondente para `RawInputStream`.
- Enumeração real por `sounddevice.query_devices()` encontrou entradas no computador, incluindo SteelSeries Sonar e fifine.
- A conexão local ao Qwen e a construção dos widgets da GUI foram verificadas anteriormente, conforme o `DEVLOG.md`.

## Ainda requer teste manual

- Abrir **Configurações**, selecionar um dispositivo diferente e confirmar o rótulo exibido.
- Reiniciar o app e confirmar que a seleção continua escolhida.
- Acionar **Testar microfone** falando ou produzindo som durante a amostra; confirmar a indicação de sinal.
- Fazer uma gravação curta pelo botão **Falar** e confirmar que o Whisper transcreve usando o dispositivo selecionado.
- Conferir a tela e o fluxo da bandeja em sessão Windows normal; a bandeja já apresentou `WinError 5` no ambiente de verificação restrito.

**Limitação:** o valor persistido é o índice PortAudio. A enumeração pode mudar com alterações de drivers/dispositivos; se o índice deixar de existir, a página sinaliza o problema e permite selecionar outro.

Detalhes técnicos e histórico: [DEVLOG.md](DEVLOG.md).
