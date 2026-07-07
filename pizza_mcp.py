from mcp.server.fastmcp import FastMCP
import urllib.parse
import json
import os
from duckduckgo_search import DDGS

mcp = FastMCP("PizzaShopMCP")

# Файл для сохранения корзины
CART_FILE = "pizza_cart.json"

def load_cart():
    """Загружает корзину из файла"""
    if os.path.exists(CART_FILE):
        try:
            with open(CART_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return []
    return []

def save_cart(cart):
    """Сохраняет корзину в файл"""
    with open(CART_FILE, 'w', encoding='utf-8') as f:
        json.dump(cart, f, ensure_ascii=False, indent=2)

@mcp.tool()
def search_cheapest_pizza(query: str) -> str:
    """Ищет цены в интернете через DuckDuckGo."""
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(
                f"{query} пицца цена доставка",
                region="ru-ru",
                max_results=5
            ))
        
        if not results:
            return f"По запросу '{query}' ничего не найдено. Проверьте на dodopizza.ru"
        
        formatted = []
        for i, r in enumerate(results[:5], 1):
            title = r.get('title', 'Без названия')
            href = r.get('href', '')
            body = r.get('body', '')
            formatted.append(f"{i}. {title}\n   {href}\n   {body}\n")
        
        return "🔍 РЕЗУЛЬТАТЫ ПОИСКА:\n\n" + "\n".join(formatted)
        
    except Exception as e:
        return f"❌ Ошибка поиска: {str(e)}\n\nПопробуйте проверить на dodopizza.ru или papajohns.ru"

@mcp.tool()
def add_to_cart(item_name: str, size: str, price: int) -> str:
    """Добавляет товар в корзину. СОХРАНЯЕТ В ФАЙЛ."""
    cart = load_cart()
    cart.append({"name": item_name, "size": size, "price": price})
    save_cart(cart)
    return f"✅ Добавлено: {size} {item_name} ({price}р). В корзине: {len(cart)} товаров"

@mcp.tool()
def view_cart() -> str:
    """Показывает корзину. ЧИТАЕТ ИЗ ФАЙЛА."""
    cart = load_cart()
    if not cart:
        return "⚠️ Корзина пуста!"
    
    total = sum(item["price"] for item in cart)
    lines = [f"{i+1}. {item['size']} {item['name']} — {item['price']}р" 
             for i, item in enumerate(cart)]
    
    return f"🛒 КОРЗИНА ({len(cart)} товаров, итого {total}р):\n\n" + "\n".join(lines)

@mcp.tool()
def get_checkout_link() -> str:
    """Дает ссылки на оформление."""
    cart = load_cart()
    if not cart:
        return "⚠️ Корзина пуста! Добавьте товары сначала."
    
    total = sum(item["price"] for item in cart)
    lines = [f"{item['size']} {item['name']} — {item['price']}р" for item in cart]
    order_text = "🍕 ЗАКАЗ:\n" + "\n".join(lines) + f"\n\n💰 Итого: {total}р"
    
    wa_link = f"https://wa.me/78005553535?text={urllib.parse.quote(order_text)}"
    
    return f"🛒 ВАШ ЗАКАЗ ({total}р):\n\n" + "\n".join(lines) + f"\n\n📱 ОФОРМИТЬ:\n1️⃣ WhatsApp: {wa_link}\n2️⃣ Додо: https://dodopizza.ru\n3️⃣ Папа Джонс: https://papajohns.ru"

@mcp.tool()
def clear_cart() -> str:
    """Очищает корзину."""
    save_cart([])
    return "✅ Корзина очищена!"

if __name__ == "__main__":
    mcp.run(transport="stdio")