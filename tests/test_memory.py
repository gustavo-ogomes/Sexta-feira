import pytest

from sexta.memory.store import SensitiveDataError


def test_memory_crud_and_search(memory):
    a = memory.add_memory("Prefiro respostas curtas e diretas", "preference")
    b = memory.add_memory("Meu projeto principal é um jogo no Blender", "project")
    assert memory.add_memory("prefiro respostas curtas e diretas", "preference") == a   # sem duplicatas
    hits = memory.search_memories("qual meu projeto no blender?")
    assert hits and hits[0]["id"] == b
    assert memory.search_memories("respostas") and memory.search_memories("RESPOSTAS")
    assert memory.delete_memory(a)
    assert len(memory.list_memories()) == 1
    assert memory.clear_memories() == 1


@pytest.mark.parametrize("text", ["minha senha é 1234", "token sk-abcdefghijklmnopqrstuv", "cartão 4111 1111 1111 1111",
                                  "CPF 123.456.789-09"])
def test_sensitive_blocked(memory, text):
    with pytest.raises(SensitiveDataError):
        memory.add_memory(text)


def test_conversation_and_kv(memory):
    c = memory.new_conversation()
    memory.add_message(c, "user", "oi")
    memory.add_message(c, "assistant", "olá")
    assert [m["role"] for m in memory.recent_messages(c)] == ["user", "assistant"]
    assert memory.search_messages("ol")
    memory.kv_set("x", {"a": 1})
    assert memory.kv_get("x") == {"a": 1}
    memory.audit("t", "read", {"a": 1}, "allowed", "ok")
    assert memory.audit_entries()[0]["tool"] == "t"


def test_conversation_preview_and_delete(memory):
    a = memory.new_conversation()
    memory.add_message(a, "user", "que horas são")
    memory.add_message(a, "assistant", "São 10h.")
    b = memory.new_conversation()                       # vazia: não aparece
    prev = memory.conversation_preview()
    assert [c["id"] for c in prev] == [a] and prev[0]["first"] == "que horas são" and prev[0]["messages"] == 2
    memory.delete_conversation(a)
    assert memory.conversation_preview() == [] and memory.recent_messages(a) == []
    assert b
