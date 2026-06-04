import asyncio
import logging
import re
import math
import cmath
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message
from aiogram.filters import Command
from aiogram.utils.keyboard import ReplyKeyboardBuilder

from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext

TOKEN = ""

bot = Bot(token=TOKEN)
dp = Dispatcher()

class RootStates(StatesGroup):
    waiting_for_degree = State()
    waiting_for_value = State()


def calculate_complex_roots(val, n):
    z = complex(val)
    r, theta = cmath.polar(z)
    
    roots = []
    for k in range(n):
        r_root = r ** (1.0 / n)
        theta_root = (theta + 2 * math.pi * k) / n
        w = cmath.rect(r_root, theta_root)

        real = w.real if abs(w.real) > 1e-9 else 0.0
        imag = w.imag if abs(w.imag) > 1e-9 else 0.0
        
        roots.append(complex(real, imag))
    return roots

def format_complex(c):
    real = round(c.real, 4)
    imag = round(c.imag, 4)
    
    def fmt_num(num):
        return str(int(num)) if num.is_integer() else str(num)
        
    if imag == 0:
        return fmt_num(real)
    if real == 0:
        if imag == 1: return "i"
        if imag == -1: return "-i"
        return f"{fmt_num(imag)}i"

    sign = "+" if imag > 0 else "-"
    abs_imag = abs(imag)
    imag_part = "i" if abs_imag == 1 else f"{fmt_num(abs_imag)}i"
    
    return f"{fmt_num(real)} {sign} {imag_part}"


def get_main_menu():
    builder = ReplyKeyboardBuilder()
    builder.button(text="Стандартный режим 🎱")
    builder.button(text="Расширенный режим 🤖")
    builder.adjust(2)
    return builder.as_markup(resize_keyboard=True)

def get_advanced_menu():
    builder = ReplyKeyboardBuilder()
    builder.button(text="🌵 Корни")
    builder.button(text="↩️ Назад")
    builder.adjust(1)
    return builder.as_markup(resize_keyboard=True)

def get_degree_menu():
    builder = ReplyKeyboardBuilder()
    builder.button(text="Квадратный (2)")
    builder.button(text="Кубический (3)")
    builder.button(text="↩️ Отмена")
    builder.adjust(2, 1)
    return builder.as_markup(resize_keyboard=True)

def get_cancel_menu():
    builder = ReplyKeyboardBuilder()
    builder.button(text="↩️ Отмена")
    return builder.as_markup(resize_keyboard=True)


@dp.message(Command("start"))
async def cmd_start(message: Message):
    await message.answer(
        "Приветики! Я твой текстовый калькулятор.\n"
        "Создан для решения невыносимых задач и трудоемких примеров (Например: 77+33)\n\n"
        "Выберите режим работы в меню ниже",
        reply_markup=get_main_menu()
    )

@dp.message(F.text == "Стандартный режим 🎱")
async def mode_standard(message: Message):
    await message.answer(
        "Выбран стандартный режим 📝\n"
        "Просто отправь мне обычный пример, и я его решу."
    )

@dp.message(F.text == "Расширенный режим 🤖")
async def mode_advanced(message: Message):
    await message.answer(
        "Выбран расширенный режим 🧬\n"
        "Здесь будут сложные вычисления. Выберите категорию:",
        reply_markup=get_advanced_menu()
    )

@dp.message(F.text == "↩️ Назад")
async def mode_back(message: Message):
    await message.answer(
        "Возвращаемся в главное меню. Что будем считать?",
        reply_markup=get_main_menu()
    )


@dp.message(F.text == "🌵 Корни")
async def category_roots(message: Message, state: FSMContext):
    await state.set_state(RootStates.waiting_for_degree)
    await message.answer(
        "Вы открыли раздел Корни 🌵\n"
        "Какая будет степень корня? Выберите вариант на кнопках или введите любое целое число больше 2:",
        reply_markup=get_degree_menu()
    )

@dp.message(RootStates.waiting_for_degree, F.text == "↩️ Отмена")
@dp.message(RootStates.waiting_for_value, F.text == "↩️ Отмена")
async def cancel_root_process(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Вычисление корня отменено уже навсегда...", reply_markup=get_advanced_menu())

@dp.message(RootStates.waiting_for_degree)
async def process_degree(message: Message, state: FSMContext):
    text = message.text
    
    if text == "Квадратный (2)":
        n = 2
    elif text == "Кубический (3)":
        n = 3
    else:
        try:
            n = int(text)
            if n < 2:
                raise ValueError
        except ValueError:
            await message.answer("❌ Ошибочка! Введите корректное целое число больше или равное 2.")
            return

    await state.update_data(chosen_degree=n)
    await state.set_state(RootStates.waiting_for_value)
    await message.answer(
        f"Отлично! Степень корня: {n}.\n"
        f"Теперь отправьте число или математическое выражение:",
        reply_markup=get_cancel_menu()
    )

@dp.message(RootStates.waiting_for_value)
async def process_root_value(message: Message, state: FSMContext):
    user_input = message.text.replace(" ", "")

    if not re.match(r"^[0-9+\-*/.()]+$", user_input):
        await message.reply(
            "❌ Ошибочка! Принимаются только цифры и знаки операций (+, -, *, /).\n"
            "Попробуйте снова или нажмите ↩️ Отмена"
        )
        return

    try:
        val = eval(user_input)

        user_data = await state.get_data()
        n = user_data['chosen_degree']

        roots = calculate_complex_roots(val, n)

        response = f"📐 *Все корни {n}-й степени из числа {val}:*\n\n"
        for i, root in enumerate(roots, 1):
            response += f"{i}) `{format_complex(root)}`\n"
            
        await message.answer(response, parse_mode="Markdown", reply_markup=get_advanced_menu())
        await state.clear()
        
    except ZeroDivisionError:
        await message.reply("Ошибочка: Деление на ноль под корнем невозможно! 😥")
    except Exception:
        await message.reply("Ошибочка в синтаксисе подкоренного выражения. Проверьте скобки или знаки 🧩")


@dp.message(F.text)
async def calculate_text(message: Message):
    user_input = message.text.replace(" ", "")

    if not re.match(r"^[0-9+\-*/.()]+$", user_input):
        await message.reply(
            "❌❌❌ Ошибочка! ❌❌❌\n"
            "Я принимаю только цифры и знаки операций: +, -, *, /, десятичные точки и скобки.\n"
            "Попробуйте снова!"
        )
        return

    try:
        result = eval(user_input)
        await message.reply(f"Результат:  `{result}`", parse_mode="Markdown")
    except ZeroDivisionError:
        await message.reply("Ошибочка: Деление на ноль невозможно! 🤯 Или возможно...")
    except Exception:
        await message.reply("Ошибочка в синтаксисе примера. Проверьте скобки или знаки 🧐")


async def main():
    logging.basicConfig(level=logging.INFO)
    print("Бот запущен и готов к работе...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
