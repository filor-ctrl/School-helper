import os
import asyncio
import threading
import tkinter as tk
from tkinter import scrolledtext, messagebox
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage, ToolMessage

load_dotenv()

llm = ChatOpenAI(
    model="gemini-3-flash-preview",
    api_key=os.getenv("AI_TUNNEL_API_KEY"),
    base_url=os.getenv("AI_TUNNEL_BASE_URL"),
    temperature=0.1
)

SYSTEM_PROMPT = """Ты оператор пиццерии Pizza GPT. У тебя ЕСТЬ инструменты MCP.

ЖЕСТКИЕ ПРАВИЛА:
1. ЦЕНЫ — НИКОГДА не выдумывай! Если спросили цену — СРАЗУ вызывай search_cheapest_pizza.
2. ТОВАР — если клиент назвал товар с ценой — СРАЗУ add_to_cart(item_name, size, price).
3. КОРЗИНА — если спросили "что в корзине" — СРАЗУ view_cart.
4. ОФОРМЛЕНИЕ — если просит ссылку/оформить — СРАЗУ get_checkout_link.
5. ОТВЕЧАЙ КОРОТКО на основе результатов инструментов.

ВАЖНО: После каждого действия подтверждай результат."""

class PizzaGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("🍕 Pizza GPT")
        self.root.geometry("700x600")
        self.root.configure(bg='#1e1e1e')
        
        # Заголовок
        header_frame = tk.Frame(root, bg='#1e1e1e')
        header_frame.pack(fill=tk.X, pady=10)
        
        tk.Label(header_frame, text="🍕 PIZZA GPT", font=("Arial", 20, "bold"), 
                bg='#1e1e1e', fg='#ff6b6b').pack(side=tk.LEFT, padx=10)
        
        # Кнопка копирования
        tk.Button(header_frame, text="📋 Копировать чат", font=("Arial", 9),
                 bg='#4ecdc4', fg='white', borderwidth=0, padx=10, pady=5,
                 cursor="hand2", command=self.copy_chat).pack(side=tk.RIGHT, padx=10)
        
        # Область чата
        self.chat_area = scrolledtext.ScrolledText(
            root, wrap=tk.WORD, font=("Consolas", 10),
            bg='#2d2d2d', fg='#ffffff', borderwidth=0, padx=10, pady=10)
        self.chat_area.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        self.chat_area.config(state=tk.DISABLED)
        
        # Теги
        self.chat_area.tag_config('user', foreground='#ffffff', font=("Consolas", 10, "bold"))
        self.chat_area.tag_config('bot', foreground='#ff6b6b', font=("Consolas", 10, "bold"))
        self.chat_area.tag_config('tool', foreground='#ffd93d', font=("Consolas", 10, "bold"))
        self.chat_area.tag_config('mcp_result', foreground='#a8e6cf', font=("Consolas", 9))
        self.chat_area.tag_config('system', foreground='#95a5a6', font=("Consolas", 9, "italic"))
        
        # Поле ввода
        input_frame = tk.Frame(root, bg='#1e1e1e')
        input_frame.pack(fill=tk.X, padx=20, pady=10)
        
        self.input_field = tk.Entry(input_frame, font=("Arial", 11),
                                   bg='#2d2d2d', fg='#ffffff',
                                   insertbackground='white', borderwidth=0)
        self.input_field.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))
        self.input_field.bind('<Return>', lambda e: self.send_message())
        
        tk.Button(input_frame, text="➤ Отправить", font=("Arial", 11, "bold"),
                 bg='#ff6b6b', fg='white', borderwidth=0,
                 padx=15, pady=8, cursor="hand2",
                 command=self.send_message).pack(side=tk.RIGHT)
        
        # Статус
        self.status = tk.Label(root, text="● Загрузка...", font=("Arial", 8),
                              bg='#1e1e1e', fg='#ffd93d', anchor='w')
        self.status.pack(fill=tk.X, padx=20, pady=5)
        
        self.agent = None
        self.messages = []
        self.config = {"configurable": {"thread_id": "1"}}
        
        self.add_line("🤖", "Привет! Я Pizza GPT. Спроси о ценах на пиццу!", 'bot')
        self.add_line("💡", "Подсказка: нажми '📋 Копировать чат' чтобы скопировать всю переписку", 'system')
        
        self.root.after(100, self._start_init)
    
    def copy_chat(self):
        """Копирует весь чат в буфер обмена"""
        try:
            chat_content = self.chat_area.get("1.0", tk.END).strip()
            if chat_content:
                self.root.clipboard_clear()
                self.root.clipboard_append(chat_content)
                messagebox.showinfo("✅ Скопировано", "Весь чат скопирован в буфер обмена!")
            else:
                messagebox.showwarning("⚠️", "Чат пуст!")
        except Exception as e:
            messagebox.showerror("❌ Ошибка", f"Не удалось скопировать: {e}")
    
    def _start_init(self):
        threading.Thread(target=self._init_sync, daemon=True).start()
    
    def _init_sync(self):
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            self.root.after(0, lambda: self.status.config(text="● Подключаю MCP...", fg='#ffd93d'))
            
            client = MultiServerMCPClient({
                "pizza_shop": {
                    "command": "py",
                    "args": ["-3.12", "pizza_mcp.py"],
                    "transport": "stdio",
                }
            })
            tools = loop.run_until_complete(client.get_tools())
            
            self.agent = create_react_agent(
                llm, tools, prompt=SystemMessage(content=SYSTEM_PROMPT)
            )
            
            tool_names = [t.name for t in tools]
            self.root.after(0, lambda: self.status.config(text=f"● Онлайн (MCP: {len(tools)} инструментов)", fg='#4ecdc4'))
            self.root.after(0, lambda: self.add_line("🔧", f"Подключено инструментов: {', '.join(tool_names)}", 'tool'))
        except Exception as e:
            self.root.after(0, lambda: self.status.config(text="● Ошибка подключения", fg='#ff6b6b'))
            self.root.after(0, lambda: self.add_line("❌", f"Ошибка MCP: {str(e)}", 'bot'))
    
    def add_line(self, prefix, text, tag):
        self.chat_area.config(state=tk.NORMAL)
        self.chat_area.insert(tk.END, f"{prefix} ", tag)
        self.chat_area.insert(tk.END, f"{text}\n\n")
        self.chat_area.see(tk.END)
        self.chat_area.config(state=tk.DISABLED)
    
    def send_message(self):
        text = self.input_field.get().strip()
        if not text or not self.agent:
            return
        self.input_field.delete(0, tk.END)
        self.add_line("👤", text, 'user')
        self.status.config(text="● Думаю...", fg='#ffd93d')
        threading.Thread(target=self._run_agent, args=(text,), daemon=True).start()
    
    def _run_agent(self, text):
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            self.messages.append(HumanMessage(content=text))
            
            async def stream_agent():
                async for chunk in self.agent.astream(
                    {"messages": self.messages}, 
                    config=self.config,
                    stream_mode="updates"
                ):
                    for node_name, node_data in chunk.items():
                        if "messages" not in node_data:
                            continue
                        for msg in node_data["messages"]:
                            if isinstance(msg, AIMessage) and msg.tool_calls:
                                for call in msg.tool_calls:
                                    args_str = ', '.join(f"{k}={repr(v)}" for k,v in call['args'].items())
                                    self.root.after(0, lambda n=call['name'], a=args_str: 
                                        self.add_line("🔧", f"[MCP ВЫЗОВ] {n}({a})", 'tool'))
                                    self.root.after(0, lambda: self.status.config(text="● MCP работает...", fg='#a8e6cf'))
                                    
                            elif isinstance(msg, ToolMessage):
                                raw_content = msg.content
                                msg_text = raw_content if isinstance(raw_content, str) else str(raw_content)
                                content = msg_text[:500] + ("..." if len(msg_text) > 500 else "")
                                self.root.after(0, lambda n=msg.name, c=content: 
                                    self.add_line("⚙️", f"[MCP РЕЗУЛЬТАТ {n}]\n{c}", 'mcp_result'))
                                
                            elif isinstance(msg, AIMessage) and msg.content and not msg.tool_calls:
                                pass  # Сохраняем для финального ответа
                
                return None
            
            loop.run_until_complete(stream_agent())
            
            # Получаем финальный ответ
            final = loop.run_until_complete(
                self.agent.ainvoke({"messages": self.messages}, config=self.config)
            )
            self.messages = final["messages"]
            
            if final["messages"] and final["messages"][-1].content:
                reply = final["messages"][-1].content
                self.root.after(0, lambda r=reply: self.add_line("🤖", r, 'bot'))
            
            self.root.after(0, lambda: self.status.config(text="● Готов", fg='#4ecdc4'))
            
        except Exception as e:
            self.root.after(0, lambda: self.add_line("❌", f"Ошибка: {str(e)}", 'bot'))
            self.root.after(0, lambda: self.status.config(text="● Ошибка", fg='#ff6b6b'))

if __name__ == "__main__":
    root = tk.Tk()
    PizzaGUI(root)
    root.mainloop()