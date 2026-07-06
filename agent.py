import os
from dotenv import load_dotenv
from datetime import datetime
from typing import TypedDict, Annotated
from langchain_openai import ChatOpenAI
from langchain_community.tools import DuckDuckGoSearchRun
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from pytz import timezone

load_dotenv()

llm = ChatOpenAI(
    model="gemini-3-flash-preview",
    api_key=os.getenv("AI_TUNNEL_API_KEY"),
    base_url=os.getenv("AI_TUNNEL_BASE_URL"),
    temperature=0.2
)
search_tool = DuckDuckGoSearchRun()
moscow_tz = timezone('Europe/Moscow')

def get_moscow_time():
    return datetime.now(moscow_tz).strftime("%d.%m.%Y %H:%M")

class PizzaState(TypedDict):
    messages: Annotated[list, add_messages]
    order: dict
    step: int
    mode: str
    validated: bool

QUESTIONS = [
    ("size", "Какого размера пиццу? (маленькая/средняя/большая)", ["маленькая", "средняя", "большая", "мал", "сред", "бол"]),
    ("crust", "Какое тесто? (тонкое/традиционное/пышное)", ["тонкое", "традиционное", "пышное", "тонк", "трад", "пыш"]),
    ("toppings", "Какие начинки хотите?", []),
    ("drinks", "Какие напитки? (или 'нет')", []),
    ("address", "Куда доставить? (укажите адрес)", []),
    ("phone", "Ваш номер телефона?", []),
]

def validate_answer(state: PizzaState) -> PizzaState:
    """LLM проверяет, подходит ли ответ к вопросу"""
    step = state.get("step", 0)
    if step >= len(QUESTIONS):
        return {"validated": True}
    
    field, question, examples = QUESTIONS[step]
    answer = state["messages"][-1].content.strip()
    
    prompt = f"""Вопрос: {question}
Ответ клиента: "{answer}"

Подходит ли ответ к вопросу? 
- Для размера: должно быть маленькая/средняя/большая
- Для теста: тонкое/традиционное/пышное
- Для начинок/напитков: список еды/напитков или "нет"
- Для адреса: реальный адрес (улица, дом)
- Для телефона: номер телефона (цифры)

Если ответ НЕ подходит (мат, бред, "привет", "ау", "даун" и т.п.) — ответь NO.
Если ответ подходит — ответь YES.

Только YES или NO:"""
    
    try:
        result = llm.invoke([HumanMessage(content=prompt)])
        is_valid = "YES" in result.content.upper()
    except:
        is_valid = True
    
    return {"validated": is_valid}

def check_mode(state: PizzaState) -> PizzaState:
    last_msg = state["messages"][-1].content.lower().strip()
    
    if last_msg in ["выход", "exit", "quit", "стоп"]:
        return {"mode": "exit"}
    
    if any(w in last_msg for w in ["время", "час", "который час", "дата", "число"]):
        return {"mode": "time"}
    
    if any(w in last_msg for w in ["найди", "поищи", "погода", "курс", "новости", "что такое"]):
        return {"mode": "search"}
    
    return {"mode": "order"}

def handle_time(state: PizzaState) -> PizzaState:
    msg = AIMessage(content=f"🕐 Сейчас в Москве: {get_moscow_time()}")
    return {"messages": [msg]}

def handle_search(state: PizzaState) -> PizzaState:
    query = state["messages"][-1].content
    try:
        result = search_tool.run(query)
        msg = AIMessage(content=f"🔍 {result[:400]}")
    except:
        msg = AIMessage(content="❌ Не удалось найти.")
    return {"messages": [msg]}

def reject_answer(state: PizzaState) -> PizzaState:
    step = state.get("step", 0)
    q = QUESTIONS[step][1] if step < len(QUESTIONS) else ""
    msg = AIMessage(content=f"⚠️ Это не ответ на вопрос. {q}")
    return {"messages": [msg]}

def save_answer(state: PizzaState) -> PizzaState:
    step = state.get("step", 0)
    answer = state["messages"][-1].content.strip()
    order = state.get("order", {})
    if step < len(QUESTIONS):
        order[QUESTIONS[step][0]] = answer
    return {"order": order, "step": step + 1}

def ask_next(state: PizzaState) -> PizzaState:
    step = state.get("step", 0)
    if step < len(QUESTIONS):
        msg = AIMessage(content=f"🍕 {QUESTIONS[step][1]}")
        return {"messages": [msg]}
    else:
        order = state.get("order", {})
        text = "✅ Заказ:\n"
        for k, v in order.items():
            text += f"  {k}: {v}\n"
        text += "\nПодтвердить? (да/нет)"
        return {"messages": [AIMessage(content=text)], "step": 99}

def handle_chat(state: PizzaState) -> PizzaState:
    sys_msg = SystemMessage(content="Ты помощник пиццерии. Отвечай кратко.")
    try:
        result = llm.invoke([sys_msg, state["messages"][-1]])
        return {"messages": [AIMessage(content=result.content)]}
    except:
        return {"messages": [AIMessage(content="Не могу ответить.")]}

def handle_exit(state: PizzaState) -> PizzaState:
    return {"messages": [AIMessage(content="👋 Пока!")], "mode": "done"}

# ГРАФ
workflow = StateGraph(PizzaState)
workflow.add_node("check", check_mode)
workflow.add_node("validate", validate_answer)
workflow.add_node("time", handle_time)
workflow.add_node("search", handle_search)
workflow.add_node("reject", reject_answer)
workflow.add_node("save", save_answer)
workflow.add_node("ask", ask_next)
workflow.add_node("chat", handle_chat)
workflow.add_node("exit", handle_exit)

workflow.set_entry_point("check")

def route_check(s):
    m = s.get("mode", "")
    if m == "exit": return "exit"
    if m == "time": return "time"
    if m == "search": return "search"
    return "validate"

workflow.add_conditional_edges("check", route_check, {"exit":"exit","time":"time","search":"search","validate":"validate"})

def route_validate(s):
    return "save" if s.get("validated", False) else "reject"

workflow.add_conditional_edges("validate", route_validate, {"save":"save","reject":"reject"})

workflow.add_edge("time", "ask")
workflow.add_edge("search", "ask")
workflow.add_edge("reject", END)
workflow.add_edge("save", "ask")
workflow.add_edge("ask", END)
workflow.add_edge("chat", END)
workflow.add_edge("exit", END)

app = workflow.compile()

# ЗАПУСК
print("="*50)
print("🍕 PIZZA GPT — LangGraph + DuckDuckGo")
print("="*50)
print(f"🕐 Москва: {get_moscow_time()}")
print("="*50)

state = {"messages": [AIMessage(content=f"🍕 {QUESTIONS[0][1]}")], "order": {}, "step": 0, "mode": "", "validated": False}

while True:
    try:
        last = state["messages"][-1]
        if isinstance(last, AIMessage):
            print(f"\n🤖 {last.content}")
        
        if state.get("step") == 99:
            ans = input("\n👤 Ты: ").strip().lower()
            if ans in ["да","yes","y"]:
                print("\n🎉 Заказ принят!")
            else:
                print("\n❌ Отменено.")
                state = {"messages": [AIMessage(content=f"🍕 {QUESTIONS[0][1]}")], "order": {}, "step": 0, "mode": "", "validated": False}
            continue
        
        user_input = input("\n👤 Ты: ").strip()
        if not user_input: continue
        if user_input.lower() in ["выход","exit"]:
            print("👋"); break
        
        state["messages"].append(HumanMessage(content=user_input))
        result = app.invoke(state)
        state.update(result)
    except KeyboardInterrupt:
        print("\n👋"); break
    except Exception as e:
        print(f"❌ {e}")