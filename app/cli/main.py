from app.core import brain, memory

SESSION_ID = "cli"


def print_rag(rag: dict) -> None:
    print(f"[RAG] used={'yes' if rag['used'] else 'no'} ({rag['reason']}) | "
          f"chunks={rag['chunks_used']}/{rag['chunks_found']} | injected={rag['context_chars']} chars")
    for i, c in enumerate(rag["closest"], 1):
        print(f"  {i}. [{'USED' if c['used'] else 'SKIP'}] {c['score']:.3f} {c['source']} - {c['snippet']}")


def main():
    print("RAAHAT — type 'exit' to quit.\n")
    while True:
        try:
            text = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if text.lower() in ("exit", "quit"):
            break
        if text:
            result = brain.chat(memory.temporary(SESSION_ID), text)
            print(f"\nRAAHAT: {result['response']}\n")
            print_rag(result["rag"])
            print()


if __name__ == "__main__":
    main()
