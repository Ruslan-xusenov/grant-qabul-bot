import asyncio
import logging
import re
import gspread
import json
import os
from aiogram import Bot, Dispatcher, F, Router
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardRemove
from aiogram.filters import StateFilter, Command
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramRetryAfter, TelegramForbiddenError

BOT_TOKEN = "7790635144:AAHjqweYt3Nuw7M2-J1yR_sFteNNgKq9fz8"
ADMINS = [7528411248, 6204272431, 5723901295]
CHANNELS = ["@coder_babuin"]

ADVERTISEMENT = "📢 *Chet elda o‘qish imkoniyati!* 🌍\n\nGrant asosida o‘qish imkoniyatini qo‘ldan boy bermang!"

USERS_FILE = "users.json"

router = Router()

class Form(StatesGroup):
    ism_familiya = State()
    tel1 = State()
    tel2 = State()
    viloyat = State()
    yonalish = State()
    davlat = State()

class AdminStates(StatesGroup):
    broadcast = State()
    add_channel = State()
    remove_channel = State()
    add_admin = State()
    remove_admin = State()

gc = gspread.service_account(filename="client_secret.json")
sh = gc.open("GrantQabulBot")
full_sheet = sh.worksheet("FullData")
partial_sheet = sh.worksheet("PartialData")

def save_full_data(user_id: int, full_name: str, tel1: str, tel2: str, viloyat: str, yonalish: str, davlat: str):
    row = [
        str(user_id),
        full_name,
        tel1,
        tel2,
        viloyat,
        yonalish,
        davlat
    ]
    full_sheet.append_row(row)

def save_partial_data(user_id: int, data: dict):
    row = [
        str(user_id),
        data.get("ism_familiya", ""),
        data.get("tel1", ""),
        data.get("tel2", ""),
        data.get("viloyat", ""),
        data.get("yonalish", ""),
        data.get("davlat", "")
    ]
    partial_sheet.append_row(row)

def save_user(user_id: int, full_name: str, username: str, subscribed: bool):
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            users = json.load(f)
    else:
        users = {}

    users[str(user_id)] = {
        "full_name": full_name,
        "username": username,
        "subscribed": subscribed
    }

    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, indent=4, ensure_ascii=False)

def load_users():
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

async def check_subscriptions(bot, user_id: int) -> bool:
    for channel in CHANNELS:
        try:
            member = await bot.get_chat_member(channel, user_id)
            if member.status in [
                ChatMemberStatus.MEMBER,
                ChatMemberStatus.ADMINISTRATOR,
                ChatMemberStatus.CREATOR
            ]:
                continue
            else:
                return False
        except Exception as e:
            print(f"[ERROR] Kanal {channel} uchun xato: {e}")
            return False
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            users = json.load(f)
    else:
        users = {}

    if str(user_id) in users:
        users[str(user_id)]["subscribed"] = True
        with open(USERS_FILE, "w", encoding="utf-8") as f:
            json.dump(users, f, indent=4, ensure_ascii=False)
    return True

def sub_keyboard() -> InlineKeyboardMarkup:
    buttons = []
    for ch in CHANNELS:
        buttons.append([InlineKeyboardButton(text=f"📢 Kanalga obuna bo'lish: {ch}", url=f"https://t.me/{ch.lstrip('@')}")])
    buttons.append([InlineKeyboardButton(text="✅ Obunani tekshirish", callback_data="check_sub")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def yonalish_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="💻 IT", callback_data="yon_IT"),
            InlineKeyboardButton(text="🩺 Tibbiyot", callback_data="yon_Tibbiyot")
        ],
        [
            InlineKeyboardButton(text="⚙️ Muhandislik", callback_data="yon_Muhandislik"),
            InlineKeyboardButton(text="📊 Iqtisod", callback_data="yon_Iqtisod")
        ]
    ])

def davlat_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🇯🇵 Yaponiya", callback_data="dav_Yaponiya"),
            InlineKeyboardButton(text="🇨🇿 Chexiya", callback_data="dav_Chexiya")
        ],
        [
            InlineKeyboardButton(text="🇷🇺 Rossiya", callback_data="dav_Rossiya"),
            InlineKeyboardButton(text="🇺🇸 AQSh", callback_data="dav_AQSh")
        ]
    ])

def is_valid_phone(number: str) -> bool:
    pattern = r"^\+998\d{9}$"
    return re.match(pattern, number) is not None

@router.message(Command("admin"))
async def admin_panel(message: Message):
    if message.from_user.id not in ADMINS:
        await message.answer("❌ Siz admin emassiz!")
        return

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📤 Broadcast xabar", callback_data="admin_broadcast")],
        [InlineKeyboardButton(text="👥 Foydalanuvchilar ro‘yxati", callback_data="admin_users")],
        [InlineKeyboardButton(text="📊 Statistika", callback_data="admin_stats")],
        [InlineKeyboardButton(text="➕ Kanal qo‘shish", callback_data="add_channel")],
        [InlineKeyboardButton(text="➖ Kanal o‘chirish", callback_data="remove_channel")],
        [InlineKeyboardButton(text="📋 Kanal ro‘yxati", callback_data="list_channels")],
        [InlineKeyboardButton(text="👤 Admin qo‘shish", callback_data="add_admin")],
        [InlineKeyboardButton(text="❌ Admin o‘chirish", callback_data="remove_admin")],
        [InlineKeyboardButton(text="📋 Adminlar ro‘yxati", callback_data="list_admins")]
    ])
    await message.answer("🔧 Admin panel:", reply_markup=keyboard)

@router.callback_query(lambda c: c.data in ["add_channel", "remove_channel", "list_channels",
                                           "add_admin", "remove_admin", "list_admins"])
async def admin_panel_callbacks(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id not in ADMINS:
        await callback.answer("❌ Siz admin emassiz!", show_alert=True)
        return

    if callback.data == "add_channel":
        await callback.message.answer("📌 Qo‘shmoqchi bo‘lgan kanal username-ni yuboring (masalan: @mychannel):")
        await state.set_state(AdminStates.add_channel)

    elif callback.data == "remove_channel":
        await callback.message.answer("📌 O‘chirmoqchi bo‘lgan kanal username-ni yuboring:")
        await state.set_state(AdminStates.remove_channel)

    elif callback.data == "list_channels":
        if not CHANNELS:
            await callback.message.answer("Ro‘yxat bo‘sh 😔")
        else:
            await callback.message.answer("📌 Majburiy kanallar:\n" + "\n".join(CHANNELS))

    elif callback.data == "add_admin":
        await callback.message.answer("👤 Qo‘shmoqchi bo‘lgan adminning Telegram ID raqamini yuboring:")
        await state.set_state(AdminStates.add_admin)

    elif callback.data == "remove_admin":
        await callback.message.answer("❌ O‘chirmoqchi bo‘lgan adminning Telegram ID raqamini yuboring:")
        await state.set_state(AdminStates.remove_admin)

    elif callback.data == "list_admins":
        if not ADMINS:
            await callback.message.answer("Ro‘yxat bo‘sh 😔")
        else:
            await callback.message.answer("👑 Adminlar ro‘yxati:\n" + "\n".join(map(str, ADMINS)))

@router.message(AdminStates.add_admin)
async def add_admin_process(message: Message, state: FSMContext):
    try:
        new_admin_id = int(message.text.strip())
        if new_admin_id not in ADMINS:
            ADMINS.append(new_admin_id)
            await message.answer(f"✅ Admin {new_admin_id} qo‘shildi!")
        else:
            await message.answer("⚠️ Bu foydalanuvchi allaqachon admin!")
    except ValueError:
        await message.answer("❌ Iltimos, faqat raqamli Telegram ID kiriting!")
    await state.clear()

@router.message(AdminStates.remove_admin)
async def remove_admin_process(message: Message, state: FSMContext):
    try:
        admin_id = int(message.text.strip())
        if admin_id in ADMINS:
            ADMINS.remove(admin_id)
            await message.answer(f"✅ Admin {admin_id} o‘chirildi!")
        else:
            await message.answer("⚠️ Bu foydalanuvchi admin emas!")
    except ValueError:
        await message.answer("❌ Iltimos, faqat raqamli Telegram ID kiriting!")
    await state.clear()

@router.message(Command("add_channel"))
async def add_channel_start(message: Message, state: FSMContext):
    if message.from_user.id not in ADMINS:
        await message.answer("❌ Siz admin emassiz!")
        return
    
    await message.answer("📌 Qo‘shmoqchi bo‘lgan kanal username-ni yuboring (masalan: @mychannel):")
    await state.set_state(AdminStates.add_channel)

@router.message(AdminStates.add_channel)
async def add_channel_process(message: Message, state: FSMContext):
    channel = message.text.strip()
    if channel not in CHANNELS:
        CHANNELS.append(channel)
        await message.answer(f"✅ Kanal {channel} majburiylar ro‘yxatiga qo‘shildi!")
    else:
        await message.answer("⚠️ Bu kanal allaqachon ro‘yxatda mavjud!")
    await state.clear()

@router.message(Command("remove_channel"))
async def remove_channel_start(message: Message, state: FSMContext):
    if message.from_user.id not in ADMINS:
        await message.answer("❌ Siz admin emassiz!")
        return
    
    await message.answer("📌 O‘chirmoqchi bo‘lgan kanal username-ni yuboring:")
    await state.set_state(AdminStates.remove_channel)

@router.message(AdminStates.remove_channel)
async def remove_channel_process(message: Message, state: FSMContext):
    channel = message.text.strip()
    if channel in CHANNELS:
        CHANNELS.remove(channel)
        await message.answer(f"✅ Kanal {channel} majburiylar ro‘yxatidan o‘chirildi!")
    else:
        await message.answer("⚠️ Bu kanal ro‘yxatda mavjud emas!")
    await state.clear()

@router.message(Command("list_channels"))
async def list_channels(message: Message):
    if not CHANNELS:
        await message.answer("Ro‘yxat bo‘sh 😔")
    else:
        await message.answer("📌 Majburiy kanallar:\n" + "\n".join(CHANNELS))

def escape_markdown(text: str) -> str:
    if not text:
        text = "Noma’lum"
    escape_chars = r'\_*[]()~`>#+-=|{}.!'
    return re.sub(f'([{re.escape(escape_chars)}])', r'\\\1', str(text))

@router.callback_query(F.data == "admin_users")
async def show_users(callback: CallbackQuery):
    if callback.from_user.id not in ADMINS:
        await callback.message.answer("❌ Siz admin emassiz!")
        return

    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            users = json.load(f)
    else:
        await callback.message.answer("📂 Hali foydalanuvchilar yo‘q.")
        return

    if not users:
        await callback.message.answer("📂 Hali foydalanuvchilar yo‘q.")
        return

    msg = "👥 *Foydalanuvchilar ro‘yxati:*\n\n"
    for user_id, info in users.items():
        full_name = escape_markdown(info.get('full_name'))
        username = escape_markdown(info.get('username'))
        subscribed = "Ha" if info.get('subscribed') else "Yo‘q"
        msg += f"🆔 {user_id}\n👤 {full_name} \\(@{username}\\)\n✅ Obuna: {subscribed}\n\n"

    await callback.message.answer(msg, parse_mode="MarkdownV2")

@router.callback_query(F.data == "admin_broadcast")
async def admin_broadcast(callback: CallbackQuery, state: FSMContext):
    if callback.from_user.id not in ADMINS:
        await callback.message.answer("❌ Siz admin emassiz!")
        return

    await callback.message.answer("✏️ Iltimos, yubormoqchi bo‘lgan xabaringizni yozing:")
    await state.set_state(AdminStates.broadcast)

@router.callback_query(F.data == "admin_stats")
async def admin_stats(callback: CallbackQuery):
    if not os.path.exists(USERS_FILE):
        total_users = 0
    else:
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            users = json.load(f)
        total_users = len(users)

    subscribed_users = sum(1 for u in users.values() if u.get("subscribed"))
    unsubscribed_users = total_users - subscribed_users

    await callback.message.answer(
        f"📊 Bot statistika:\n\n"
        f"👥 Jami foydalanuvchilar: {total_users}\n"
        f"✅ Obuna bo‘lganlar: {subscribed_users}\n"
        f"❌ Obuna bo‘lmaganlar: {unsubscribed_users}"
    )

sem = asyncio.Semaphore(15)
global_sleep_time = 0.2
blocked_users = []

async def safe_copy(user_id: int, message: Message) -> str:
    global global_sleep_time, blocked_users

    async with sem:
        try:
            await asyncio.sleep(global_sleep_time)
            await message.bot.copy_message(
                chat_id=user_id,
                from_chat_id=message.chat.id,
                message_id=message.message_id
            )
            return "ok"

        except TelegramRetryAfter as e:
            wait_time = e.retry_after
            logging.warning(f"⏳ Flood control {user_id}: sleep {wait_time}s")
            global_sleep_time = min(global_sleep_time + 0.05, 1.0)
            await asyncio.sleep(wait_time)
            return await safe_copy(user_id, message)

        except TelegramForbiddenError:
            logging.info(f"🚫 User {user_id} blocked bot, removing...")
            try:
                with open("users.json", "r", encoding="utf-8") as f:
                    users = json.load(f)
                if users.pop(str(user_id), None) is not None:
                    with open("users.json", "w", encoding="utf-8") as f:
                        json.dump(users, f, ensure_ascii=False, indent=2)
                    logging.info(f"✅ User {user_id} removed from users.json")
                blocked_users.append(user_id)
            except Exception as e:
                logging.error(f"❌ Failed to update users.json for {user_id}: {e}")
            return "blocked"

        except Exception as ex:
            logging.error(f"❌ Broadcast error for {user_id}: {ex}", exc_info=True)
            return "error"

async def broadcast(user_ids: list[int], message: Message) -> dict:
    results = {"ok": 0, "blocked": 0, "error": 0}
    total = len(user_ids)
    tasks = [safe_copy(uid, message) for uid in user_ids]

    for i, f in enumerate(asyncio.as_completed(tasks), start=1):
        status = await f
        results[status] += 1

        if i % 200 == 0 or i == total:
            logging.info(f"Progress: {i}/{total} sent...")

    logging.info(
        f"Broadcast finished: "
        f"✅ {results['ok']} | 🚫 {results['blocked']} | ❌ {results['error']}"
    )
    return results

@router.message(StateFilter(AdminStates.broadcast))
async def process_broadcast_message(message: Message, state: FSMContext):
    global blocked_users
    blocked_users = []

    if not os.path.exists("users.json"):
        await message.answer("❌ Hech qanday foydalanuvchi yo‘q.")
        await state.clear()
        return

    with open("users.json", "r", encoding="utf-8") as f:
        users = json.load(f)
    user_ids = [int(uid) for uid in users.keys()]

    await message.answer(f"⏳ Yuborilmoqda... (Foydalanuvchilar soni: {len(user_ids)})")

    results = await broadcast(user_ids, message)

    blocked_text = "\n".join([str(uid) for uid in blocked_users]) if blocked_users else "Yo‘q"

    await message.answer(
        f"✅ Yuborildi: {results['ok']} ta\n"
        f"🚫 Bloklaganlar (o‘chirildi): {results['blocked']} ta\n"
        f"❌ Xato: {results['error']} ta\n\n"
        f"📋 Bloklagan foydalanuvchilar ID ro‘yxati:\n{blocked_text}",
        reply_markup=ReplyKeyboardRemove()
    )

    await state.clear()

@router.message(Command("start"))
async def start_handler(message: Message, state: FSMContext):
    old_data = await state.get_data()
    if old_data:
        save_partial_data(message.from_user.id, old_data)
        await state.clear()

    is_subscribed = await check_subscriptions(message.bot, message.from_user.id)

    save_user(
        user_id=message.from_user.id,
        full_name=message.from_user.full_name,
        username=message.from_user.username,
        subscribed=is_subscribed
    )

    if is_subscribed:
        await message.answer(
            "✅ Siz barcha kanallarga obuna bo'lgansiz!\n\n"
            "👤 Ism va familiyangizni kiriting (Masalan: *Ali Valiyev*):",
            parse_mode="Markdown"
        )
        await state.set_state(Form.ism_familiya)
    else:
        await message.answer(
            "🔔 Iltimos, quyidagi kanallarga obuna bo'ling:",
            reply_markup=sub_keyboard()
        )

@router.callback_query(F.data == "check_sub")
async def check_sub_handler(callback: CallbackQuery, state: FSMContext, bot: Bot):
    user_id = callback.from_user.id
    is_subscribed = await check_subscriptions(bot, user_id)

    save_user(
        user_id=user_id,
        full_name=callback.from_user.full_name,
        username=callback.from_user.username,
        subscribed=is_subscribed
    )

    if is_subscribed:
        await callback.message.answer(
            ADVERTISEMENT,
            parse_mode="Markdown"
        )
        await callback.message.answer(
            "👤 Ism va familiyangizni kiriting (Masalan: *Ali Valiyev*):",
            parse_mode="Markdown"
        )
        await state.set_state(Form.ism_familiya)
    else:
        await callback.message.answer(
            "❌ Hali barcha kanallarga obuna bo‘lmadingiz!",
            reply_markup=sub_keyboard()
        )

@router.message(StateFilter(Form.ism_familiya))
async def get_name(message: Message, state: FSMContext):
    await state.update_data(ism_familiya=message.text)

    # Har safar qisman yozib boramiz (partial)
    data = await state.get_data()
    save_partial_data(message.from_user.id, data)

    await message.answer("📞 1-telefon raqamingizni kiriting (Masalan: +998901234567):")
    await state.set_state(Form.tel1)

@router.message(StateFilter(Form.tel1))
async def get_tel1(message: Message, state: FSMContext):
    if not is_valid_phone(message.text):
        await message.answer("❌ Noto'g'ri format!\n📞 Telefon raqamingizni to'liq yozing. Masalan: +998901234567")
        return

    await state.update_data(tel1=message.text)

    data = await state.get_data()
    save_partial_data(message.from_user.id, data)

    await message.answer("📞 Endi 2-telefon raqamingizni kiriting (agar bo'lsa, bo'lmasa yana o'sha raqamni yozing):")
    await state.set_state(Form.tel2)

@router.message(StateFilter(Form.tel2))
async def get_tel2(message: Message, state: FSMContext):
    if not is_valid_phone(message.text):
        await message.answer("❌ Noto'g'ri format!\n📞 Telefon raqamingizni to'liq yozing. Masalan: +998901234567")
        return

    await state.update_data(tel2=message.text)

    data = await state.get_data()
    save_partial_data(message.from_user.id, data)

    await message.answer("🏠 Qayerda yashaysiz? (Viloyat, tuman)")
    await state.set_state(Form.viloyat)

@router.message(StateFilter(Form.viloyat))
async def get_viloyat(message: Message, state: FSMContext):
    await state.update_data(viloyat=message.text)

    data = await state.get_data()
    save_partial_data(message.from_user.id, data)

    await message.answer("📚 Qaysi yo'nalishda o'qimoqchisiz?", reply_markup=yonalish_keyboard())
    await state.set_state(Form.yonalish)

@router.callback_query(F.data.startswith("yon_"), StateFilter(Form.yonalish))
async def get_yonalish(callback: CallbackQuery, state: FSMContext):
    yonalish = callback.data.replace("yon_", "")   # ✅ tanlangan yo'nalishni olish
    await state.update_data(yonalish=yonalish)

    data = await state.get_data()
    user_id = callback.from_user.id
    save_partial_data(user_id, data)

    # 1️⃣ Yo'nalishni tasdiqlash
    await callback.message.edit_text(
        f"✅ Siz tanladingiz: <b>{yonalish}</b>\n\n"
        f"📌 Endi davlatni tanlang:",
        reply_markup=davlat_keyboard()
    )
    await state.set_state(Form.davlat)
    await callback.answer()

@router.callback_query(F.data.startswith("dav_"), StateFilter(Form.davlat))
async def get_davlat(callback: CallbackQuery, state: FSMContext):
    davlat = callback.data.replace("dav_", "")
    await state.update_data(davlat=davlat)

    data = await state.get_data()
    user_id = callback.from_user.id
    yonalish = data.get("yonalish", "Noma'lum yo'nalish")

    save_full_data(
        user_id,
        data.get("ism_familiya", ""),
        data.get("tel1", ""),
        data.get("tel2", ""),
        data.get("viloyat", ""),
        yonalish,
        davlat
    )

    await callback.message.edit_text(
        f"✅ Siz tanladingiz:\n\n"
        f"📘 Yo'nalish: <b>{yonalish}</b>\n"
        f"🌍 Davlat: <b>{davlat}</b>\n\n"
        "🎉 Tabriklaymiz! Siz muvaffaqiyatli ro'yxatdan o'tdingiz.\n\n"
        "📞 Tez orada siz bilan aloqaga chiqamiz."
    )

    await state.clear()
    await callback.answer()

async def main():
    bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
    dp = Dispatcher()
    dp.include_router(router)
    
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())