# Сначала установи библиотеку (выполни один раз в терминале VS Code):
# pip install openai

from openai import OpenAI

# Настройки
API_KEY = "sk-aitunnel-6nSOCdFD2jUgDD3fzNwfJtqFbtQl8BaL"

client = OpenAI(
    api_key=API_KEY,
    base_url="https://api.aitunnel.ru/v1/",
)

SYSTEM_PROMPT = "Ты — дружелюбный помощник. Отвечай кратко, просто и по делу. Используй эмодзи. Отвечай на русском."

history = [{"role": "system", "content": SYSTEM_PROMPT}]

print("=" * 50)
print("🤖 Простой чат-бот (AITunnel + Gemini)")
print("=" * 50)
print("Для выхода напишите: exit\n")

while True:
    user_input = input("🧑 Вы: ").strip()
    
    if not user_input:
        continue
        
    if user_input.lower() in ["exit", "выход"]:
        print("👋 До свидания!")
        break
    
    history.append({"role": "user", "content": user_input})
    
    try:
        response = client.chat.completions.create(
            model="gemini-3-flash-preview",
            messages=history,
            max_tokens=1000,
            temperature=0.7,
        )
        
        answer = response.choices[0].message.content
        history.append({"role": "assistant", "content": answer})
        print(f"🤖 Бот: {answer}\n")
        
    except Exception as e:
        print(f"❌ Ошибка: {e}\n")