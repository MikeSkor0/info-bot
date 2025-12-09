import telebot
from telebot import types
import time
import schedule
import threading

# --- ВАШ ТОКЕН ---
API_TOKEN = '8570935500:AAHtoHv7IukmMr0StyHjZIMlJT-zyCKf56A'
# -----------------

bot = telebot.TeleBot(API_TOKEN)

# Основне сховище завдань
# {user_id: {"Робота": {}, "Університет": {}, "Особисті справи": {}}}
user_tasks = {}

# Пам'ять поточної категорії
user_current_section = {}

CATEGORIES = ["Робота", "Університет", "Особисті справи"]

# --- ФУНКЦІЯ ЩОДЕННОГО ЗВІТУ ---
def send_daily_report():
    # Перебираємо всіх користувачів, які є в базі
    for user_id, categories in user_tasks.items():
        report = "🌅 *Ваші плани на сьогодні:*\n\n"
        has_tasks = False
        
        for cat_name, tasks in categories.items():
            if tasks: # Якщо в категорії є завдання
                has_tasks = True
                report += f"📂 *{cat_name}:*\n"
                for task_name, task_desc in tasks.items():
                    report += f"  ▫️ {task_name}: {task_desc}\n"
                report += "\n"
        
        if has_tasks:
            try:
                bot.send_message(user_id, report, parse_mode="Markdown")
            except Exception as e:
                print(f"Не вдалося надіслати користувачу {user_id}: {e}")

# Функція для запуску планувальника в окремому потоці
def run_scheduler():
    while True:
        schedule.run_pending()
        time.sleep(60)

# --- БОТ ЛОГІКА ---

@bot.message_handler(commands=['start'])
def send_welcome(message):
    user_id = message.from_user.id
    if user_id not in user_tasks:
        user_tasks[user_id] = {cat: {} for cat in CATEGORIES}
    
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    btn1 = types.KeyboardButton("Робота")
    btn2 = types.KeyboardButton("Університет")
    btn3 = types.KeyboardButton("Особисті справи")
    markup.add(btn1, btn2, btn3)
    
    bot.send_message(message.chat.id, "Привіт! Я буду нагадувати про справи об 11:00. Оберіть категорію:", reply_markup=markup)

@bot.message_handler(func=lambda message: message.text in CATEGORIES)
def category_menu(message):
    user_id = message.from_user.id
    user_current_section[user_id] = message.text
    
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add(
        types.KeyboardButton("Переглянути завдання"),
        types.KeyboardButton("Додати завдання"),
        types.KeyboardButton("Редагувати завдання"),
        types.KeyboardButton("Видалити завдання"),
        types.KeyboardButton("Назад у головне меню")
    )
    bot.send_message(message.chat.id, f"Розділ: *{message.text}*", parse_mode="Markdown", reply_markup=markup)

@bot.message_handler(func=lambda message: message.text == "Назад у головне меню")
def go_back(message):
    send_welcome(message)

@bot.message_handler(func=lambda message: message.text == "Переглянути завдання")
def view_tasks(message):
    user_id = message.from_user.id
    category = user_current_section.get(user_id)
    if category:
        tasks = user_tasks[user_id][category]
        if not tasks:
            bot.send_message(message.chat.id, f"У розділі '{category}' пусто.")
        else:
            response = f"Список завдань ({category}):\n"
            for name, text in tasks.items():
                response += f"📌 {name}: {text}\n"
            bot.send_message(message.chat.id, response)

@bot.message_handler(func=lambda message: message.text == "Додати завдання")
def add_task_step1(message):
    msg = bot.send_message(message.chat.id, "Введіть НАЗВУ завдання:")
    bot.register_next_step_handler(msg, process_task_name)

def process_task_name(message):
    task_name = message.text
    msg = bot.send_message(message.chat.id, f"Введіть ОПИС для '{task_name}':")
    bot.register_next_step_handler(msg, process_task_text, task_name)

def process_task_text(message, task_name):
    task_text = message.text
    user_id = message.from_user.id
    category = user_current_section.get(user_id)
    if category:
        user_tasks[user_id][category][task_name] = task_text
        bot.send_message(message.chat.id, "✅ Збережено!")

@bot.message_handler(func=lambda message: message.text == "Видалити завдання")
def delete_task_step1(message):
    user_id = message.from_user.id
    category = user_current_section.get(user_id)
    if not category: return
    
    tasks = user_tasks[user_id][category]
    if not tasks:
        bot.send_message(message.chat.id, "Немає що видаляти.")
        return

    markup = types.InlineKeyboardMarkup()
    for task in tasks:
        markup.add(types.InlineKeyboardButton(task, callback_data=f"del|{task}"))
    bot.send_message(message.chat.id, "Натисніть для видалення:", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("del|"))
def callback_delete(call):
    task_name = call.data.split("|")[1]
    user_id = call.from_user.id
    category = user_current_section.get(user_id)
    if category and task_name in user_tasks[user_id][category]:
        del user_tasks[user_id][category][task_name]
        bot.answer_callback_query(call.id, "Видалено")
        bot.send_message(call.message.chat.id, "🗑 Видалено.")

@bot.message_handler(func=lambda message: message.text == "Редагувати завдання")
def edit_task_step1(message):
    user_id = message.from_user.id
    category = user_current_section.get(user_id)
    tasks = user_tasks[user_id].get(category, {})
    
    if not tasks:
        bot.send_message(message.chat.id, "Немає завдань для редагування.")
        return

    markup = types.InlineKeyboardMarkup()
    for task_name in tasks.keys():
        markup.add(types.InlineKeyboardButton(task_name, callback_data=f"edit|{task_name}"))
    
    bot.send_message(message.chat.id, "Оберіть завдання для редагування:", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("edit|"))
def callback_edit(call):
    task_name = call.data.split("|")[1]
    msg = bot.send_message(call.message.chat.id, f"Введіть новий опис для '{task_name}':")
    bot.register_next_step_handler(msg, save_edited_task, task_name)

def save_edited_task(message, task_name):
    new_text = message.text
    user_id = message.from_user.id
    category = user_current_section.get(user_id)
    
    if category and task_name in user_tasks[user_id][category]:
        user_tasks[user_id][category][task_name] = new_text
        bot.send_message(message.chat.id, "✅ Завдання оновлено!")
    else:
        bot.send_message(message.chat.id, "Помилка оновлення.")


# --- ГОЛОВНИЙ БЛОК ЗАПУСКУ ---
if __name__ == '__main__':
    # 1. Налаштовуємо розклад (Час сервера! 09:00 UTC ≈ 11:00 Київ)
    schedule.every().day.at("09:00").do(send_daily_report)
    
    # 2. Запускаємо планувальник в окремому потоці
    threading.Thread(target=run_scheduler, daemon=True).start()
    
    # 3. Запускаємо бота (Анти-креш)
    while True:
        try:
            print("Бот запущено...")
            bot.infinity_polling(timeout=90, long_polling_timeout=5)
        except Exception as e:
            print(f"Помилка: {e}")
            time.sleep(5)
            continue