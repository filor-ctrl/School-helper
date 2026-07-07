# agent.py - Агент со строгим промптом
import asyncio
import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_core.messages import HumanMessage, SystemMessage

load_dotenv()

llm = ChatOpenAI(
    model="gemini-3-flash-preview",
    api_key=os.getenv("AI_TUNNEL_API_KEY"),
    base_url=os.getenv("AI_TUNNEL_BASE_URL"),
    temperature=0.2  # Ещё меньше креативности
)

async def main():
    print("🍕 PIZZA GPT + MCP")
    print("="*50)
    
    client = MultiServerMCPClient({
        "pizza_shop": {
            "command": "py",
            "args": ["-3.12", "pizza_mcp.py"],
            "transport": "stdio",
        }
    })
    
    try:
        tools = await client.get_tools()
        print("✅ MCP подключен!")
    except Exception as e:
        print(f"❌ Ошибка MCP: {e}")
        return

    # СТРОГИЙ промпт с примерами
    system_prompt = """Ты помощник пиццерии. У тебя есть 3 инструмента. ОБЯЗАТЕЛЬНО используй их!

ПРАВИЛА:
1. Если клиент называет пиццу/напиток/товар → СРАЗУ вызови add_to_cart с параметрами (item_name, size, price). НЕ пиши "добавил" без вызова инструмента!
2. Если клиент просит ссылку/корзину → СРАЗУ вызови get_checkout_link.
3. Если клиент спрашивает про цены → вызови search_cheapest_pizza.
4. Отвечай КОРОТКО после вызова инструмента.

ПРИМЕРЫ:
Пользователь: "хочу Пепперони большую за 600р"
Ты: [вызываешь add_to_cart(item_name="Пепперони", size="большая", price=600)]
Ты: "✅ Добавил!"

Пользователь: "дай ссылку на корзину"
Ты: [вызываешь get_checkout_link()]
Ты: "🛒 Вот ссылки: ..."

Пользователь: "найди дешевую пиццу"
Ты: [вызываешь search_cheapest_pizza(query="пицца")]
Ты: "🔍 Вот варианты: ..."

НЕ выдумывай действия! ВСЕГДА вызывай реальные инструменты!"""

    agent = create_react_agent(llm, tools, prompt=SystemMessage(content=system_prompt))
    
    print("Готов! Примеры: 'добавь Пепперони за 500р', 'дай ссылку на корзину'")
    print("="*50)
    
    messages = []
    config = {"configurable": {"thread_id": "1"}}

    while True:
        try:
            user_input = input("\n👤 Вы: ")
            if user_input.lower() in ["выход", "exit", "пока"]:
                print(" Пока!"); break
            
            messages.append(HumanMessage(content=user_input))
            print("🤖 ...")
            
            response = await agent.ainvoke({"messages": messages}, config=config)
            last_msg = response["messages"][-1].content
            print(f"🎧 {last_msg}")
            messages = response["messages"]
            
        except KeyboardInterrupt:
            print("\n👋"); break
        except Exception as e:
            print(f"❌ {e}")

if __name__ == "__main__":
    asyncio.run(main())