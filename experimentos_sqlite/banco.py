import sqlite3
from datetime import datetime

conexao = sqlite3.connect("jarvis_memory.db")

cursor = conexao.cursor()

cursor.execute("""
    CREATE TABLE IF NOT EXISTS mensagens (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        papel TEXT NOT NULL,
        mensagem TEXT NOT NULL,
        data_hora TEXT NOT NULL
)
""")

conexao.commit()


def salvar_mensagem(papel, mensagem):
    data_hora = datetime.now().isoformat()

    cursor.execute(
        "INSERT INTO mensagens (papel, mensagem, data_hora) VALUES (?, ?, ?)",
        (papel, mensagem, data_hora)
    )

    conexao.commit()


salvar_mensagem("user", "Olá, Jarvis!")
salvar_mensagem("assistant", "Olá, senhor!")


def buscar_mensagens():
    cursor.execute(
        "SELECT * FROM mensagens "
        "ORDER BY id ASC"
    )
    mensagens = cursor.fetchall()
    return (mensagens)


historico = buscar_mensagens()

for mensagem in historico:
    print(f"[{mensagem[1]}]: {mensagem[2]}")
