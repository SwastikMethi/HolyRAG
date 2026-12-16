"""Run the terminal chatbot with session-only history."""
from .config import HISTORY_MESSAGES
from .services.chat_service import answer_turn, open_resources
from .services.generation.citation_service import format_answer
from .services.retrieval.reranker_service import rank_line, score_passages


# Display progress in the terminal.
def print_evidence(event):
    if event["type"] != "evidence":
        return
    lines = list(event["notices"])
    if event["mode"] == "semantic" and event["evidence"]:
        previous = object()
        for row in event["evidence"]:
            scope = row["rank_scope"]
            if previous != scope:
                lines.append(f"{scope.title()} passage ranks" if scope else "Passage ranks")
            previous = scope
            lines.append(rank_line(row["reference"], row["qdrant_rank"],
                                   row["minilm_rank"], row["llama_position"]))
    if lines:
        print("\n" + "\n".join(lines), flush=True)


# Run the session memory loop.
def chat(client, embeddings, model, books, *, score=score_passages):
    history = []
    print("Scripture chatbot. Type /exit to quit.")
    while True:
        try:
            question = input("\nYou: ").strip()
        except EOFError:
            break
        if question.casefold() == "/exit":
            break
        if not question:
            continue
        turn = answer_turn(question, history, client, embeddings, model, books,
                           score=score, emit=print_evidence)
        retrieved = ({**row, "number": row["llama_position"]} for row in turn["evidence"]
                     if row["llama_position"] is not None)
        output = format_answer(turn["answer"], turn["citations"], retrieved=retrieved)
        print(f"\n{output}")
        history.extend([("human", question), ("ai", output)])
        history = history[-HISTORY_MESSAGES:]


# Run the local terminal chatbot.
def main():
    resources = open_resources()
    try:
        chat(*resources)
    finally:
        resources[0].close()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print()
    except ImportError as error:
        raise SystemExit(f"Install requirements first: python -m pip install -r backend/requirements.txt\n{error}")
    except Exception as error:
        raise SystemExit(f"Chat failed: {error}") from error
