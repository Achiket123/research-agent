from agents.chat_agent import ChatSession, HELP_TEXT
from clients import db_client, vector_store


def main():
    print("Market Research Assistant")
    print("Type /help for commands, /exit to quit.\n")

    db_client.init_db()
    vector_store.ensure_collection()

    session = ChatSession()

    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break

        if not user_input:
            continue
        if user_input in ("/exit", "/quit"):
            print("Goodbye.")
            break

        response = session.handle(user_input)
        print(f"\nAssistant: {response}\n")


if __name__ == "__main__":
    main()
