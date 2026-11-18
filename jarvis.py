"""Cliente simples para conversar com um modelo local pelo Ollama."""

import json
import urllib.error
import urllib.request


# O Ollama recebe mensagens neste endereço local do computador.
OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
MODEL_NAME = "qwen3:4b-instruct"


def system_prompt_for(assistant_name="Jarvis"):
    """Cria as instruções iniciais usando o nome escolhido pela pessoa."""
    name = assistant_name.strip() or "Jarvis"
    return (
        f"Você é {name}, um assistente pessoal. "
        "Responda em português brasileiro, com clareza e educação, "
        "a menos que a pessoa peça outro idioma. "
        "Nesta versão, você só conversa por texto: não controla o computador "
        "nem executa ações. Se não souber algo, diga isso com honestidade."
    )


SYSTEM_PROMPT = system_prompt_for()


def ask_ollama(messages, on_chunk=None):
    """Envia a conversa ao Ollama e devolve a resposta completa.

    Quando on_chunk é informado, cada parte da resposta também é enviada
    imediatamente para essa função. A janela usa isso para mostrar o texto
    conforme ele é gerado.
    """
    streaming = on_chunk is not None
    request_data = {
        "model": MODEL_NAME,
        "messages": messages,
        "stream": streaming,
    }

    request_body = json.dumps(request_data, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        OLLAMA_URL,
        data=request_body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=300) as response:
            if not streaming:
                response_data = json.loads(response.read().decode("utf-8"))
                return response_data["message"]["content"]

            answer_parts = []
            for line in response:
                if not line.strip():
                    continue

                update = json.loads(line.decode("utf-8"))
                chunk = update.get("message", {}).get("content", "")
                if chunk:
                    answer_parts.append(chunk)
                    on_chunk(chunk)

            return "".join(answer_parts)
    except urllib.error.HTTPError as error:
        details = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"Ollama respondeu com erro ({error.code}): {details}"
        ) from error
    except urllib.error.URLError as error:
        raise RuntimeError(
            "Não consegui conectar ao Ollama. Confira se o assistente local "
            "está aberto no computador."
        ) from error
    except TimeoutError as error:
        raise RuntimeError(
            "O modelo demorou mais de 5 minutos para responder."
        ) from error


def main():
    """Inicia a conversa por texto no terminal."""
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    print("Jarvis: Olá! Estou pronto para conversar por texto.")
    print("Digite /limpar para começar uma conversa nova ou /sair para fechar.\n")

    while True:
        try:
            question = input("Você: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nJarvis: Até logo!")
            break

        if not question:
            continue

        command = question.casefold()
        if command in {"/sair", "sair"}:
            print("Jarvis: Até logo!")
            break

        if command == "/limpar":
            messages = messages[:1]
            print("Jarvis: Conversa limpa. Pode começar de novo.\n")
            continue

        messages.append({"role": "user", "content": question})
        try:
            answer = ask_ollama(messages)
        except RuntimeError as error:
            messages.pop()
            print(f"Jarvis: {error}")
            print(
                "Confira também se o modelo foi baixado. "
                "As instruções estão no README.md.\n"
            )
            continue

        messages.append({"role": "assistant", "content": answer})
        print(f"Jarvis: {answer}\n")


if __name__ == "__main__":
    main()
