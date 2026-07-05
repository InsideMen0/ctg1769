import asyncio
import logging
import re
import math
import cmath  # Библиотека для комплексного анализа
import io

# Инструменты для Data Science и отрисовки графиков
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, BufferedInputFile
from aiogram.filters import Command
from aiogram.utils.keyboard import ReplyKeyboardBuilder

# Импорты для работы с Состояниями (FSM)
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext

TOKEN = "8976923526:AAEFcBq_9z5awpYmGINnNW0YBgDBPDHMRjw"

bot = Bot(token=TOKEN)
dp = Dispatcher()


# --- ОПРЕДЕЛЕНИЕ СОСТОЯНИЙ (FSM) ---

class RootStates(StatesGroup):
    waiting_for_degree = State()  # Ожидание степени корня
    waiting_for_value = State()   # Ожидание подкоренного выражения

class LogStates(StatesGroup):
    waiting_for_base = State()      # Ожидание основания логарифма
    waiting_for_argument = State()  # Ожидание подлогорифмического аргумента

class TrigStates(StatesGroup):
    waiting_for_func = State()      # Ожидание выбора гиперболической функции
    waiting_for_argument = State()  # Ожидание аргумента x

class PlotStates(StatesGroup):
    waiting_for_formula = State()   # Ожидание формулы для построения графика


# --- ГЛОБАЛЬНЫЕ МАТЕМАТИЧЕСКИЕ ХЕЛПЕРЫ ---

def validate_input(text: str) -> bool:
    """Проверяет строку на безопасность в стандартных режимах"""
    user_input = text.replace(" ", "")
    return bool(re.match(r"^[0-9+\-*/.()eπi]+$", user_input))

def validate_plot_input(text: str) -> bool:
    """Проверяет строку для графика (разрешает x, популярные функции, константы, запрещает i)"""
    user_input = text.replace(" ", "").lower()
    # Разрешенные символы: цифры, знаки, скобки, греческая пи и буквы: e, x, s, i, n, c, o, t, g, h, a, q, r, l
    return bool(re.match(r"^[0-9+\-*/.()eπxsincotghaqrl]+$", user_input))

def parse_and_eval(text: str):
    """Преобразует математические символы в понятные для Python и вычисляет выражение"""
    s = text.replace(" ", "")
    s = s.replace("π", f"({math.pi})")
    s = s.replace("e", f"({math.e})")
    s = s.replace("i", "(1j)")  # Переводим математическую i в комплексную 1j
    return eval(s)

def format_complex(c: complex) -> str:
    """Красиво форматирует комплексное число, заменяя j на i и округляя хвосты"""
    real = c.real if abs(c.real) > 1e-9 else 0.0
    imag = c.imag if abs(c.imag) > 1e-9 else 0.0
    
    real = round(real, 4)
    imag = round(imag, 4)
    
    if real == 0.0: real = 0.0
    if imag == 0.0: imag = 0.0
        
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


# --- КЛАВИАТУРЫ ---

def get_main_menu():
    builder = ReplyKeyboardBuilder()
    builder.button(text="Стандартный режим 🎱")
    builder.button(text="Расширенный режим 🤖")
    builder.adjust(2)
    return builder.as_markup(resize_keyboard=True)

def get_advanced_menu():
    builder = ReplyKeyboardBuilder()
    builder.button(text="🌵 Корни")
    builder.button(text="🪵 Логарифмы")
    builder.button(text="📐 Тригонометрия")
    builder.button(text="🃏 Графики")
    builder.button(text="↩️ Назад")
    builder.adjust(2, 2, 1)
    return builder.as_markup(resize_keyboard=True)

def get_degree_menu():
    builder = ReplyKeyboardBuilder()
    builder.button(text="Квадратный (2)")
    builder.button(text="Кубический (3)")
    builder.button(text="↩️ Отмена")
    builder.adjust(2, 1)
    return builder.as_markup(resize_keyboard=True)

def get_log_base_menu():
    builder = ReplyKeyboardBuilder()
    builder.button(text="Натуральный (e)")
    builder.button(text="Десятичный (10)")
    builder.button(text="Двоичный (2)")
    builder.button(text="↩️ Отмена")
    builder.adjust(3, 1)
    return builder.as_markup(resize_keyboard=True)

def get_hyperbolic_menu():
    builder = ReplyKeyboardBuilder()
    builder.button(text="Шинус (sinh(x)) ♠️")
    builder.button(text="Кошинус (cosh(x)) ♥️")
    builder.button(text="Танх (tanh(x)) ♦️")
    builder.button(text="Котанх (ctanh(x)) ♣️")
    builder.button(text="↩️ Отмена")
    builder.adjust(2, 2, 1)
    return builder.as_markup(resize_keyboard=True)

def get_cancel_menu():
    builder = ReplyKeyboardBuilder()
    builder.button(text="↩️ Отмена")
    return builder.as_markup(resize_keyboard=True)


# --- ХЭНДЛЕРЫ МЕНЮ И КОМАНД ---

@dp.message(Command("start"))
async def cmd_start(message: Message):
    await message.answer(
        "Приветики! Я твой текстовый калькулятор\n"
        "Создан для решения невыносимых задач и трудоемких примеров (Например: 77+33)\n\n"
        "Выберите режим работы в меню ниже",
        reply_markup=get_main_menu()
    )

@dp.message(F.text == "Стандартный режим 🎱")
async def mode_standard(message: Message):
    await message.answer(
        "Выбран стандартный режим 📝\n"
        "Просто отправь мне выражение (можно использовать π, e, i), и я его решу"
    )

@dp.message(F.text == "Расширенный режим 🤖")
async def mode_advanced(message: Message):
    await message.answer(
        "Выбран расширенный режим 🧬\n"
        "Выберите категорию вычислений:",
        reply_markup=get_advanced_menu()
    )

@dp.message(F.text == "↩️ Назад")
async def mode_back(message: Message):
    await message.answer(
        "Возвращаемся в главное меню. Что будем считать?",
        reply_markup=get_main_menu()
    )


# --- ОБЩИЙ ХЭНДЛЕР ОТМЕНЫ ДЛЯ ВСЕХ СОСТОЯНИЙ ---

@dp.message(RootStates.waiting_for_degree, F.text == "↩️ Отмена")
@dp.message(RootStates.waiting_for_value, F.text == "↩️ Отмена")
@dp.message(LogStates.waiting_for_base, F.text == "↩️ Отмена")
@dp.message(LogStates.waiting_for_argument, F.text == "↩️ Отмена")
@dp.message(TrigStates.waiting_for_func, F.text == "↩️ Отмена")
@dp.message(TrigStates.waiting_for_argument, F.text == "↩️ Отмена")
@dp.message(PlotStates.waiting_for_formula, F.text == "↩️ Отмена")
async def cancel_process(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Вычисление отменено", reply_markup=get_advanced_menu())


# --- ЛОГИКА ВЫЧИСЛЕНИЯ КОРНЕЙ ---

@dp.message(F.text == "🌵 Корни")
async def category_roots(message: Message, state: FSMContext):
    await state.set_state(RootStates.waiting_for_degree)
    await message.answer(
        "Вы открыли раздел Корни 🌵\n"
        "Какая будет степень корня? Выберите вариант на кнопках или введите любое целое число больше 2:",
        reply_markup=get_degree_menu()
    )

@dp.message(RootStates.waiting_for_degree)
async def process_degree(message: Message, state: FSMContext):
    text = message.text
    if text == "Квадратный (2)": n = 2
    elif text == "Кубический (3)": n = 3
    else:
        try:
            n = int(text)
            if n < 2: raise ValueError
        except ValueError:
            await message.answer("❌ Введите корректное целое число больше или равное 2")
            return

    await state.update_data(chosen_degree=n)
    await state.set_state(RootStates.waiting_for_value)
    await message.answer(
        f"Отлично! Степень корня: {n}.\n"
        f"Теперь отправьте число или математическое выражение под корнем:",
        reply_markup=get_cancel_menu()
    )

@dp.message(RootStates.waiting_for_value)
async def process_root_value(message: Message, state: FSMContext):
    if not validate_input(message.text):
        await message.reply("❌ Ошибка! Принимаются только цифры, знаки операций и e, π, i")
        return

    try:
        val = parse_and_eval(message.text)
        user_data = await state.get_data()
        n = user_data['chosen_degree']
        
        z = complex(val)
        r, theta = cmath.polar(z)
        
        roots = []
        for k in range(n):
            r_root = r ** (1.0 / n)
            theta_root = (theta + 2 * math.pi * k) / n
            w = cmath.rect(r_root, theta_root)
            roots.append(w)
            
        response = f"📐 *Все корни {n}-й степени из выражения {message.text}:*\n\n"
        for i, root in enumerate(roots, 1):
            response += f"{i}) `{format_complex(root)}`\n"
            
        await message.answer(response, parse_mode="Markdown", reply_markup=get_advanced_menu())
        await state.clear()
        
    except ZeroDivisionError:
        await message.reply("Ошибочка: Деление на ноль под корнем невозможно! 😥")
    except Exception:
        await message.reply("Ошибочка в синтаксисе подкоренного выражения. Проверьте скобки или знаки 🧩")


# --- ЛОГИКА ВЫЧИСЛЕНИЯ ЛОГАРИФМОВ ---

@dp.message(F.text == "🪵 Логарифмы")
async def category_logarithms(message: Message, state: FSMContext):
    await state.set_state(LogStates.waiting_for_base)
    await message.answer(
        "Вы открыли раздел Логарифмы 🪵\n"
        "Введите основание логарифма (можно использовать π, e, i, отрицательные числа) или выберите стандартное:",
        reply_markup=get_log_base_menu()
    )

@dp.message(LogStates.waiting_for_base)
async def process_log_base(message: Message, state: FSMContext):
    text = message.text
    if text == "Натуральный (e)": base_expr = "e"
    elif text == "Десятичный (10)": base_expr = "10"
    elif text == "Двоичный (2)": base_expr = "2"
    else: base_expr = text

    if not validate_input(base_expr):
        await message.answer("❌ Ошибка! Математическое выражение содержит недопустимые символы")
        return

    try:
        base_val = complex(parse_and_eval(base_expr))
        if abs(base_val - complex(1, 0)) < 1e-9:
            await message.answer("❌ Ошибка! Основание логарифма не может быть равно 1")
            return
        if base_val == complex(0, 0):
            await message.answer("❌ Ошибка! Основание логарифма не может быть равно 0")
            return
    except Exception:
        await message.answer("❌ Ошибка в синтаксисе выражения основания. Проверьте знаки")
        return

    await state.update_data(base_real=base_val.real, base_imag=base_val.imag, base_str=text)
    await state.set_state(LogStates.waiting_for_argument)
    await message.answer(
        f"Основание принято: {text}\n"
        f"Теперь введите подлогарифмическое выражение:",
        reply_markup=get_cancel_menu()
    )

@dp.message(LogStates.waiting_for_argument)
async def process_log_argument(message: Message, state: FSMContext):
    if not validate_input(message.text):
        await message.reply("❌ Ошибка! Принимаются только цифры, знаки операций и e, π, i")
        return

    try:
        arg_val = complex(parse_and_eval(message.text))
        if arg_val == complex(0, 0):
            await message.reply("❌ Ошибка! Логарифм от нуля не существует")
            return

        data = await state.get_data()
        b = complex(data['base_real'], data['base_imag'])
        
        principal = cmath.log(arg_val) / cmath.log(b)
        
        if data['base_str'] == "Натуральный (e)" or abs(b - math.e) < 1e-9:
            period_str = "2πi"
        else:
            period = (2 * math.pi * 1j) / cmath.log(b)
            p_str = format_complex(period)
            period_str = f"({p_str})" if ("+" in p_str or "-" in p_str[1:]) else p_str

        response = f"🪵 *Вычисление логарифма:*\n"
        response += f"Основание: `{data['base_str']}`\n"
        response += f"Аргумент: `{message.text}`\n\n"
        response += f"🎯 *Главное значение:* `{format_complex(principal)}`\n\n"
        response += f"📚 *Все значения (Комплексный анализ):*\n"
        response += f"`{format_complex(principal)} + {period_str} * k`, где `k ∈ ℤ`"

        await message.answer(response, parse_mode="Markdown", reply_markup=get_advanced_menu())
        await state.clear()

    except ZeroDivisionError:
        await message.reply("Ошибочка: Деление на ноль при расчете логарифма... 🌝")
    except Exception:
        await message.reply("Ошибочка в синтаксисе аргумента логарифма. Проверьте знаки 🌚")


# --- ЛОГИКА ГИПЕРБОЛИЧЕСКОЙ ТРИГОНОМЕТРИИ ---

@dp.message(F.text == "📐 Тригонометрия")
async def category_trig(message: Message, state: FSMContext):
    await state.set_state(TrigStates.waiting_for_func)
    await message.answer(
        "Вы открыли раздел Тригонометрия 📐\n"
        "На данный момент доступен выбор гиперболических функций. Выберите нужную:",
        reply_markup=get_hyperbolic_menu()
    )

@dp.message(TrigStates.waiting_for_func)
async def process_trig_func(message: Message, state: FSMContext):
    text = message.text
    func_map = {
        "Шинус (sinh(x)) ♠️": ("sinh", "шинус (sinh)"),
        "Кошинус (cosh(x)) ♥️": ("cosh", "кошинус (cosh)"),
        "Танх (tanh(x)) ♦️": ("tanh", "танх (tanh)"),
        "Котанх (ctanh(x)) ♣️": ("ctanh", "котанх (ctanh)")
    }
    
    if text not in func_map:
        await message.answer("❌ Пожалуйста, выберите функцию из предложенных на кнопках")
        return
        
    func_key, func_name = func_map[text]
    await state.update_data(chosen_func=func_key, func_name=func_name)
    await state.set_state(TrigStates.waiting_for_argument)
    await message.answer(
        f"Выбрана функция: {func_name}\n"
        f"Теперь введите аргумент x (можно использовать числа, π, e, i):",
        reply_markup=get_cancel_menu()
    )

@dp.message(TrigStates.waiting_for_argument)
async def process_trig_argument(message: Message, state: FSMContext):
    if not validate_input(message.text):
        await message.reply("❌ Ошибка! Принимаются только цифры, знаки операций и e, π, i")
        return
        
    try:
        x = complex(parse_and_eval(message.text))
        data = await state.get_data()
        func = data['chosen_func']
        func_name = data['func_name']
        
        if func == "sinh":
            res = cmath.sinh(x)
        elif func == "cosh":
            res = cmath.cosh(x)
        elif func == "tanh":
            res = cmath.tanh(x)
        elif func == "ctanh":
            sh_val = cmath.sinh(x)
            if abs(sh_val) < 1e-9:
                await message.reply("❌ Ошибка! Значение sinh(x) равно нулю. Гиперболический котангенс не существует")
                return
            res = cmath.cosh(x) / sh_val
            
        output = format_complex(res)
        
        response = f"📐 *Вычисление гиперболической функции:*\n"
        response += f"Функция: `{func_name}`\n"
        response += f"Аргумент x: `{message.text}`\n\n"
        response += f"🎯 *Результат:* `{output}`"
        
        await message.answer(response, parse_mode="Markdown", reply_markup=get_advanced_menu())
        await state.clear()
        
    except ZeroDivisionError:
        await message.reply("Ошибочка: Деление на ноль при расчете функции! 🤕")
    except Exception:
        await message.reply("Ошибочка в синтаксисе аргумента. Проверьте знаки 🙀")


# --- ЛОГИКА ПОСТРОЕНИЯ ГРАФИКОВ ---

@dp.message(F.text == "🃏 Графики")
async def category_plots(message: Message, state: FSMContext):
    await state.set_state(PlotStates.waiting_for_formula)
    await message.answer(
        "Вы открыли раздел Графики 🃏\n"
        "Введите функцию от одной переменной *x*\n\n"
        "✨ **Доступная математика на графике:**\n"
        "🎓 Классика: `sin(x)`, `cos(x)`, `tg(x)`, `ctg(x)`\n"
        "🎰 Шинусы для счастья: `sh(x)` / `sinh(x)`, `ch(x)`, `th(x)`, `cth(x)`\n"
        "🌸 Корень: `sqrt(x)`\n"
        "🧮 Логарифмы: `ln(x)` (натуральный), `lg(x)` или `log(x)` (десятичный)\n\n"
        "Сетка строго ограничена квадратом **от -20 до 20** по осям X и Y",
        parse_mode="Markdown",
        reply_markup=get_cancel_menu()
    )

@dp.message(PlotStates.waiting_for_formula)
async def process_plot_formula(message: Message, state: FSMContext):
    formula = message.text
    
    # Проверяем строку на безопасность расширенным валидатором
    if not validate_plot_input(formula):
        await message.reply(
            "❌ Ошибка! Обнаружены недопустимые символы\n"
            "Используйте переменную x, константы e, π и поддерживаемые математические функции"
        )
        return

    try:
        # Приводим к нижнему регистру для обработки любых вариантов (Tg, ctg, SIN)
        s = formula.replace(" ", "").lower()
        s = s.replace("π", "(pi)")
        s = s.replace("e", "(e)")

        # Генерируем сетку из 1000 точек
        x_vals = np.linspace(-20, 20, 1000)

        # Создаем мощное вычислительное NumPy-окружение для обработки массивов на лету
        env = {
            "x": x_vals,
            "pi": math.pi,
            "e": math.e,
            # Тригонометрия (поддерживает и русские, и международные форматы)
            "sin": np.sin,
            "cos": np.cos,
            "tan": np.tan,
            "tg": np.tan,
            "ctg": lambda x: 1.0 / np.tan(x),
            # Гиперболические функции ("Шинусы")
            "sinh": np.sinh,
            "sh": np.sinh,
            "cosh": np.cosh,
            "ch": np.cosh,
            "tanh": np.tanh,
            "th": np.tanh,
            "ctanh": lambda x: 1.0 / np.tanh(x),
            "cth": lambda x: 1.0 / np.tanh(x),
            # Корни и логарифмы
            "sqrt": np.sqrt,
            "ln": np.log,
            "lg": np.log10,
            "log": np.log10,
            "__builtins__": {}  # Защита от опасных встроенных команд Python
        }

        # Вычисляем векторные значения. np.errstate красиво глушит ошибки деления на 0 (например, у ctg(0)),
        # превращая их в inf/nan, которые Matplotlib просто пропускает при отрисовке.
        with np.errstate(divide='ignore', invalid='ignore'):
            y_vals = eval(s, env)

        # Если введена чистая константа (например, y = 5), создаем для нее ровную прямую линию
        if isinstance(y_vals, (int, float)):
            y_vals = np.full_like(x_vals, y_vals)

        # Создаем полотно графика
        fig, ax = plt.subplots(figsize=(6, 6))
        ax.plot(x_vals, y_vals, label=f"y = {formula}", color="#e54bf3", linewidth=2)

        # Применяем железное квадратное ограничение от -20 до 20
        ax.set_xlim(-20, 20)
        ax.set_ylim(-20, 20)

        # Прорисовываем жирные центральные оси координат
        ax.axhline(0, color='black', linewidth=1.2)
        ax.axvline(0, color='black', linewidth=1.2)
        
        # Добавляем координатную сетку
        ax.grid(True, linestyle='--', alpha=0.5)
        
        # Подписи и заголовок
        ax.set_title(f"График функции y = {formula}", fontsize=12, fontweight='bold')
        ax.set_xlabel("Ось X")
        ax.set_ylabel("Ось Y")
        ax.legend(loc="upper right")

        # Сохраняем изображение в буфер оперативной памяти
        buffer = io.BytesIO()
        plt.savefig(buffer, format='png', dpi=150, bbox_inches='tight')
        buffer.seek(0)
        plt.close(fig)  # Очищаем память

        # Конвертируем буфер байтов и отправляем в Телеграм
        photo = BufferedInputFile(buffer.getvalue(), filename="plot.png")
        await message.answer_photo(
            photo=photo, 
            caption=f"📈 График функции `{formula}` успешно построен в рамках [-20; 20]!", 
            parse_mode="Markdown",
            reply_markup=get_advanced_menu()
        )
        await state.clear()

    except Exception:
        await message.reply(
            "❌ Ошибочка в синтаксисе формулы!\n"
            "Убедитесь, что поставили все знаки умножения и правильно закрыли скобки 👺"
        )


# --- ХЭНДЛЕР СТАНДАРТНОГО КАЛЬКУЛЯТОРА (Улавливает обычный текст) ---

@dp.message(F.text)
async def calculate_text(message: Message):
    if not validate_input(message.text):
        await message.reply(
            "❌❌❌ Ошибочка! ❌❌❌\n"
            "Я принимаю цифры, знаки (+, -, *, /, **), скобки и константы: e, π, i\n"
            "Попробуйте снова!"
        )
        return

    try:
        result = parse_and_eval(message.text)
        output = format_complex(complex(result)) if isinstance(result, (complex, float, int)) else result
        await message.reply(f"Результат:  `{output}`", parse_mode="Markdown")
    except ZeroDivisionError:
        await message.reply("Ошибочка: Деление на ноль невозможно! 🤯 Или возможно...")
    except Exception:
        await message.reply("Ошибочка в синтаксисе примера. Проверьте скобки или знаки 🧐")


async def main():
    logging.basicConfig(level=logging.INFO)
    print("Бот запущен и готов строить графики...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
