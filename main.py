import asyncio
import logging
from datetime import datetime, timedelta

from aiogram import Bot, Dispatcher, Router, F
from aiogram.filters import CommandStart
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from aiogram.types import ChatJoinRequest
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties

# ────────────────────────────────────────────────
# НАСТРОЙКИ — ИЗМЕНИ ТОЛЬКО ЗДЕСЬ
BOT_TOKEN = "8679498761:AAEx6lr4q9S4uKUlzp_LpHdu_dvFlvizGSQ"               # ← токен нового бота
CHANNEL_ID = -1002896422295                     # ← числовой ID приватного канала Белгорода
INVITE_LINK = "https://t.me/+A0LjTW27mjszMmQy"  # ← ссылка-приглашение в канал
# ────────────────────────────────────────────────

# Время жизни заявки — 7 дней
PENDING_EXPIRE_DAYS = 7

# Хранилище заявок (user_id → время подачи)
pending_requests = {}

# Полезные ссылки — адаптировал под Белгород
LINKS = {
    "📹 Камера Свято-Троицкий бульвар": "https://webcam-live.ru/russia/belgorodskaya_oblast/belgorod/svyato-troitskiy_bulvar",
    "🚗 Пробки Белгород (Яндекс)": "https://yandex.ru/maps/10645/belgorod/?l=trf",
    "Все камеры города": "https://belgorod.webcam-online.ru/",
    "🚌 Расписание автобусов": "https://bus62.ru/belgorod",
    "Новости / ДПС": "https://t.me/+A0LjTW27mjszMmQy",  # замени на свой источник
}

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML)
)

dp = Dispatcher()
router = Router()
dp.include_router(router)


async def is_member(user_id: int) -> bool:
    """Проверяет, состоит ли уже в канале"""
    try:
        member = await bot.get_chat_member(chat_id=CHANNEL_ID, user_id=user_id)
        return member.status in {"member", "administrator", "creator"}
    except Exception:
        return False


def has_pending_request(user_id: int) -> bool:
    """Есть ли активная (не просроченная) заявка"""
    if user_id not in pending_requests:
        return False
    
    submit_time = pending_requests[user_id]
    if datetime.now() - submit_time > timedelta(days=PENDING_EXPIRE_DAYS):
        del pending_requests[user_id]
        return False
    
    return True


async def has_access(user_id: int) -> bool:
    """Доступ есть, если уже в канале ИЛИ подал заявку"""
    return await is_member(user_id) or has_pending_request(user_id)


# Ловим подачу заявки на вступление
@router.chat_join_request(F.chat.id == CHANNEL_ID)
async def handle_join_request(request: ChatJoinRequest):
    user_id = request.from_user.id
    pending_requests[user_id] = datetime.now()
    logger.info(f"Заявка подана от {user_id} ({request.from_user.username or 'без ника'})")

    try:
        await bot.send_message(
            user_id,
            "✅ Заявка на вступление получена!\n"
            "Как только одобрят — получишь полный доступ навсегда.\n"
            "А пока уже можешь пользоваться ботом (меню откроется автоматически)."
        )
    except:
        pass


@router.message(CommandStart())
async def cmd_start(message: Message):
    user_id = message.from_user.id

    if await has_access(user_id):
        await show_main_menu(message)
        return

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Подать заявку в канал", url=INVITE_LINK)],
        [InlineKeyboardButton(text="Я уже подал заявку ✓", callback_data="check_access")]
    ])

    await message.answer(
        "👋 Чтобы смотреть камеры Белгорода онлайн, пробки, новости и отключения света — "
        "нужно подать заявку на вступление в закрытый канал.\n\n"
        "<b>Нажми ниже</b>, подай заявку и дождись одобрения.\n"
        "После подачи заявки бот сразу откроет тебе меню — даже если ещё не одобрили!",
        reply_markup=keyboard,
        disable_web_page_preview=True
    )


@router.callback_query(F.data == "check_access")
async def check_access_callback(callback):
    user_id = callback.from_user.id

    if await has_access(user_id):
        await callback.message.edit_text("Доступ открыт! Добро пожаловать 🔥")
        await show_main_menu(callback.message)
    else:
        await callback.answer(
            "Заявка пока не найдена 😕\n"
            "Подай заявку в канал и подожди 10–30 секунд, потом нажми снова.",
            show_alert=True
        )


async def show_main_menu(message: Message):
    kb = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Камеры онлайн")],
            [KeyboardButton(text="Пробки")],
            [KeyboardButton(text="Транспорт")],
            [KeyboardButton(text="Все ссылки")],
        ],
        resize_keyboard=True,
        input_field_placeholder="Выбери раздел..."
    )

    await message.answer(
        "Главное меню Белгород 24/7:\nВыбери, что посмотреть 👇",
        reply_markup=kb
    )


@router.message(F.text.in_({"Камеры онлайн", "Пробки", "Транспорт", "Все ссылки"}))
async def send_links(message: Message):
    if not await has_access(message.from_user.id):
        await message.answer("Доступ закрыт. Подай заявку в канал и вернись /start")
        return

    text = ""

    if message.text == "Все ссылки":
        text = "Полезные ссылки Белгорода:\n\n"
        for name, url in LINKS.items():
            text += f"🔗 <a href='{url}'>{name}</a>\n"
    elif message.text == "Камеры онлайн":
        text = "Доступные камеры онлайн:\n\n"
        for name, url in LINKS.items():
            if any(word in name.lower() for word in ["камер", "свято-троицкий", "webcam"]):
                text += f"📹 <a href='{url}'>{name}</a>\n"
        if len(text) < 40:
            text += "Пока основная — Свято-Троицкий бульвар. Новые добавим скоро!"
    elif message.text == "Пробки":
        url = LINKS.get("🚗 Пробки Белгород (Яндекс)", "")
        text = f"Пробки в Белгороде прямо сейчас:\n<a href='{url}'>Открыть Яндекс Карты</a>"
    elif message.text == "Транспорт":
        url = LINKS.get("🚌 Расписание транспорта", "")
        text = f"Расписание транспорта Белгорода:\n<a href='{url}'>Смотреть онлайн</a>"

    await message.answer(text, disable_web_page_preview=True)


async def main():
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


if __name__ == "__main__":
    asyncio.run(main())