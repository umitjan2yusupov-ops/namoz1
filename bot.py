"""
Telegram-бот: время намаза, кибла, следующий намаз, дата по хиджре,
напоминания. Языки: русский, английский, узбекский (латиница).

Установка:   pip install python-telegram-bot httpx
Запуск:      set BOT_TOKEN=123:ABC      (Windows)
             python namaz_bot_v2.py

Необязательно:
  METHOD - метод расчёта Aladhan (по умолчанию 3)
  SCHOOL - 1 = ханафитский аср (по умолчанию), 0 = шафиитский
"""
import asyncio
import json
import math
import os
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
from telegram import KeyboardButton, ReplyKeyboardMarkup, Update
from telegram.ext import (ApplicationBuilder, CommandHandler, ContextTypes,
                          MessageHandler, filters)

TOKEN = os.environ["BOT_TOKEN"]
METHOD = os.getenv("METHOD", "3")
SCHOOL = os.getenv("SCHOOL", "1")
FAJR_ANGLE = os.getenv("FAJR_ANGLE")  # например 15
ISHA_ANGLE = os.getenv("ISHA_ANGLE", "17")
DB = Path("users.json")
KAABA = (21.422487, 39.826206)
PRAYER_KEYS = ["Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha"]

LANG_BUTTONS = {"🇷🇺 Русский": "ru", "🇬🇧 English": "en", "🇺🇿 O'zbekcha": "uz"}

T = {
    "ru": {
        "btn_times": "🕌 Время намаза", "btn_next": "⏰ Следующий намаз",
        "btn_qibla": "🧭 Кибла", "btn_hijri": "🌙 Дата по хиджре",
        "btn_loc": "📍 Обновить локацию", "btn_lang": "🌐 Язык",
        "btn_remind_on": "🔔 Напоминания: вкл", "btn_remind_off": "🔕 Напоминания: выкл",
        "ask_loc_btn": "📍 Отправить мою локацию",
        "welcome": "Ассаламу алейкум! 🌙\nОтправьте свою локацию, чтобы я показал время намаза и направление киблы.",
        "need_loc": "Сначала отправьте локацию 📍",
        "loc_saved": "Локация сохранена ✅",
        "times_title": "🕌 *Время намаза*  ({date})",
        "next": "⏰ Следующий намаз: *{name}* в {time}\nОсталось: {h} ч {m} мин",
        "qibla": "🧭 *Кибла*: {deg}° от севера по часовой стрелке ({dir})\nДо Каабы ≈ {dist} км\n\nОткройте компас на телефоне и повернитесь на этот азимут. Ниже — Кааба на карте.",
        "kaaba": "Кааба",
        "hijri": "🌙 Сегодня {d} {m} {y} г. хиджры",
        "remind_on": "Напоминания включены 🔔\nЯ напишу, когда наступит время намаза. Бот при этом должен быть запущен.",
        "remind_off": "Напоминания выключены 🔕",
        "remind_msg": "🔔 Время намаза *{name}* ({time})",
        "lang_set": "Язык: Русский ✅",
        "prayers": ["Фаджр", "Восход", "Зухр", "Аср", "Магриб", "Иша"],
        "compass": ["север", "северо-восток", "восток", "юго-восток",
                    "юг", "юго-запад", "запад", "северо-запад"],
    },
    "en": {
        "btn_times": "🕌 Prayer times", "btn_next": "⏰ Next prayer",
        "btn_qibla": "🧭 Qibla", "btn_hijri": "🌙 Hijri date",
        "btn_loc": "📍 Update location", "btn_lang": "🌐 Language",
        "btn_remind_on": "🔔 Reminders: on", "btn_remind_off": "🔕 Reminders: off",
        "ask_loc_btn": "📍 Send my location",
        "welcome": "Assalamu alaikum! 🌙\nSend your location so I can show prayer times and the Qibla direction.",
        "need_loc": "Please send your location first 📍",
        "loc_saved": "Location saved ✅",
        "times_title": "🕌 *Prayer times*  ({date})",
        "next": "⏰ Next prayer: *{name}* at {time}\nTime left: {h} h {m} min",
        "qibla": "🧭 *Qibla*: {deg}° clockwise from north ({dir})\nDistance to the Kaaba ≈ {dist} km\n\nOpen the compass on your phone and face this bearing. The Kaaba is on the map below.",
        "kaaba": "Kaaba",
        "hijri": "🌙 Today: {d} {m} {y} AH",
        "remind_on": "Reminders are on 🔔\nI'll message you when each prayer time begins. The bot must be running.",
        "remind_off": "Reminders are off 🔕",
        "remind_msg": "🔔 It's time for *{name}* prayer ({time})",
        "lang_set": "Language: English ✅",
        "prayers": ["Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha"],
        "compass": ["north", "northeast", "east", "southeast",
                    "south", "southwest", "west", "northwest"],
    },
    "uz": {
        "btn_times": "🕌 Namoz vaqtlari", "btn_next": "⏰ Keyingi namoz",
        "btn_qibla": "🧭 Qibla", "btn_hijri": "🌙 Hijriy sana",
        "btn_loc": "📍 Joylashuvni yangilash", "btn_lang": "🌐 Til",
        "btn_remind_on": "🔔 Eslatma: yoqilgan", "btn_remind_off": "🔕 Eslatma: o'chirilgan",
        "ask_loc_btn": "📍 Joylashuvimni yuborish",
        "welcome": "Assalomu alaykum! 🌙\nNamoz vaqtlari va qibla yo'nalishini ko'rsatishim uchun joylashuvingizni yuboring.",
        "need_loc": "Avval joylashuvingizni yuboring 📍",
        "loc_saved": "Joylashuv saqlandi ✅",
        "times_title": "🕌 *Namoz vaqtlari*  ({date})",
        "next": "⏰ Keyingi namoz: *{name}* — {time}\nQoldi: {h} soat {m} daqiqa",
        "qibla": "🧭 *Qibla*: shimoldan soat mili bo'ylab {deg}° ({dir})\nKa'bagacha ≈ {dist} km\n\nTelefondagi kompasni oching va shu azimutga qarab turing. Quyida Ka'ba xaritada.",
        "kaaba": "Ka'ba",
        "hijri": "🌙 Bugun hijriy {y}-yil, {d}-{m}",
        "remind_on": "Eslatma yoqildi 🔔\nNamoz vaqti kirganda yozaman. Bot ishlab turishi kerak.",
        "remind_off": "Eslatma o'chirildi 🔕",
        "remind_msg": "🔔 *{name}* namozi vaqti bo'ldi ({time})",
        "lang_set": "Til: O'zbekcha ✅",
        "prayers": ["Bomdod", "Quyosh", "Peshin", "Asr", "Shom", "Xufton"],
        "compass": ["shimol", "shimoli-sharq", "sharq", "janubi-sharq",
                    "janub", "janubi-g'arb", "g'arb", "shimoli-g'arb"],
    },
}

# текст кнопки -> действие (для всех языков сразу)
ACTIONS = {}
for _l, _t in T.items():
    ACTIONS[_t["btn_times"]] = "times"
    ACTIONS[_t["btn_next"]] = "next"
    ACTIONS[_t["btn_qibla"]] = "qibla"
    ACTIONS[_t["btn_hijri"]] = "hijri"
    ACTIONS[_t["btn_lang"]] = "lang"
    ACTIONS[_t["btn_remind_on"]] = "remind"
    ACTIONS[_t["btn_remind_off"]] = "remind"


# ---------- хранилище ----------
def load_users() -> dict:
    return json.loads(DB.read_text()) if DB.exists() else {}


def set_user(uid, **fields) -> dict:
    users = load_users()
    u = users.setdefault(str(uid), {})
    u.update(fields)
    DB.write_text(json.dumps(users))
    return u


def get_user(uid) -> dict:
    return load_users().get(str(uid), {})


def tr(uid) -> dict:
    return T[get_user(uid).get("lang", "ru")]


# ---------- клавиатуры ----------
def menu(uid) -> ReplyKeyboardMarkup:
    u = get_user(uid)
    t = T[u.get("lang", "ru")]
    remind_btn = t["btn_remind_on"] if u.get("remind") else t["btn_remind_off"]
    return ReplyKeyboardMarkup(
        [[t["btn_times"], t["btn_next"]],
         [t["btn_qibla"], t["btn_hijri"]],
         [KeyboardButton(t["btn_loc"], request_location=True), remind_btn],
         [t["btn_lang"]]],
        resize_keyboard=True)


def lang_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup([list(LANG_BUTTONS)], resize_keyboard=True,
                               one_time_keyboard=True)


def loc_keyboard(uid) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [[KeyboardButton(tr(uid)["ask_loc_btn"], request_location=True)]],
        resize_keyboard=True, one_time_keyboard=True)


# ---------- расчёты ----------
async def fetch_timings(lat, lon, date=None) -> dict:
    async def _get(d):
        params = {"latitude": lat, "longitude": lon, "method": METHOD, "school": SCHOOL}
        if FAJR_ANGLE:
            params["method"] = "99"
            params["methodSettings"] = f"{FAJR_ANGLE},null,{ISHA_ANGLE}"
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.get(
                f"https://api.aladhan.com/v1/timings/{d.strftime('%d-%m-%Y')}", params=params)
            r.raise_for_status()
            return r.json()["data"]

    data = await _get(date or datetime.utcnow())
    if date is None:  # дата должна быть по местному времени пользователя
        local = datetime.now(ZoneInfo(data["meta"]["timezone"]))
        if local.strftime("%d-%m-%Y") != data["date"]["gregorian"]["date"]:
            data = await _get(local)
    return data


def qibla(lat, lon):
    p1, p2 = math.radians(lat), math.radians(KAABA[0])
    dl = math.radians(KAABA[1] - lon)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    bearing = (math.degrees(math.atan2(y, x)) + 360) % 360
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return bearing, 2 * 6371 * math.asin(math.sqrt(a))


def to_dt(day: datetime, hhmm: str) -> datetime:
    h, m = map(int, hhmm.split()[0].split(":"))
    return day.replace(hour=h, minute=m, second=0, microsecond=0)


# ---------- действия ----------
async def need_location(update: Update):
    uid = update.effective_user.id
    u = get_user(uid)
    if "lat" not in u:
        await update.message.reply_text(tr(uid)["need_loc"], reply_markup=loc_keyboard(uid))
        return None
    return u


async def do_times(update: Update):
    uid = update.effective_user.id
    u = await need_location(update)
    if not u:
        return
    t = tr(uid)
    data = await fetch_timings(u["lat"], u["lon"])
    tm = data["timings"]
    lines = [t["times_title"].format(date=data["date"]["gregorian"]["date"]),
             f"_{data['meta']['timezone']}_\n"]
    for key, name in zip(PRAYER_KEYS, t["prayers"]):
        lines.append(f"{name}: *{tm[key].split()[0]}*")
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown",
                                    reply_markup=menu(uid))


async def do_next(update: Update):
    uid = update.effective_user.id
    u = await need_location(update)
    if not u:
        return
    t = tr(uid)
    data = await fetch_timings(u["lat"], u["lon"])
    tz = ZoneInfo(data["meta"]["timezone"])
    now = datetime.now(tz)
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    cands = [(name, to_dt(today, data["timings"][key]))
             for key, name in zip(PRAYER_KEYS, t["prayers"]) if key != "Sunrise"]
    upcoming = [(n, d) for n, d in cands if d > now]
    if not upcoming:
        tomorrow = await fetch_timings(u["lat"], u["lon"], now + timedelta(days=1))
        upcoming = [(t["prayers"][0],
                     to_dt(today + timedelta(days=1), tomorrow["timings"]["Fajr"]))]
    name, when = upcoming[0]
    h, m = divmod(int((when - now).total_seconds()) // 60, 60)
    await update.message.reply_text(
        t["next"].format(name=name, time=f"{when:%H:%M}", h=h, m=m),
        parse_mode="Markdown", reply_markup=menu(uid))


async def do_qibla(update: Update):
    uid = update.effective_user.id
    u = await need_location(update)
    if not u:
        return
    t = tr(uid)
    bearing, dist = qibla(u["lat"], u["lon"])
    direction = t["compass"][round(bearing / 45) % 8]
    await update.message.reply_text(
        t["qibla"].format(deg=f"{bearing:.0f}", dir=direction,
                          dist=f"{dist:,.0f}".replace(",", " ")),
        parse_mode="Markdown", reply_markup=menu(uid))
    await update.message.reply_venue(KAABA[0], KAABA[1], t["kaaba"], "Makkah")


async def do_hijri(update: Update):
    uid = update.effective_user.id
    u = await need_location(update)
    if not u:
        return
    h = (await fetch_timings(u["lat"], u["lon"]))["date"]["hijri"]
    await update.message.reply_text(
        tr(uid)["hijri"].format(d=h["day"], m=h["month"]["en"], y=h["year"]),
        reply_markup=menu(uid))


async def do_remind(update: Update):
    uid = update.effective_user.id
    u = await need_location(update)
    if not u:
        return
    new = not u.get("remind", False)
    set_user(uid, remind=new)
    t = tr(uid)
    await update.message.reply_text(t["remind_on"] if new else t["remind_off"],
                                    reply_markup=menu(uid))


# ---------- обработчики ----------
async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("🌐 Выберите язык / Choose language / Tilni tanlang",
                                    reply_markup=lang_keyboard())


async def on_location(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    loc = update.message.location
    set_user(uid, lat=loc.latitude, lon=loc.longitude)
    await update.message.reply_text(tr(uid)["loc_saved"], reply_markup=menu(uid))
    await do_times(update)


async def on_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    text = update.message.text

    if text in LANG_BUTTONS:
        set_user(uid, lang=LANG_BUTTONS[text])
        await update.message.reply_text(tr(uid)["lang_set"])
        if "lat" in get_user(uid):
            await update.message.reply_text("👇", reply_markup=menu(uid))
        else:
            await update.message.reply_text(tr(uid)["welcome"],
                                            reply_markup=loc_keyboard(uid))
        return

    action = ACTIONS.get(text)
    if action == "lang":
        await update.message.reply_text("🌐", reply_markup=lang_keyboard())
    elif action == "times":
        await do_times(update)
    elif action == "next":
        await do_next(update)
    elif action == "qibla":
        await do_qibla(update)
    elif action == "hijri":
        await do_hijri(update)
    elif action == "remind":
        await do_remind(update)


# ---------- напоминания ----------
async def reminder_loop(app):
    cache = {}  # uid -> (дата, timings, tz)
    while True:
        await asyncio.sleep(30)
        for uid, u in load_users().items():
            if not u.get("remind") or "lat" not in u:
                continue
            try:
                tz_name = cache.get(uid, (None, None, None))[2]
                now = datetime.now(ZoneInfo(tz_name)) if tz_name else datetime.utcnow()
                today = now.strftime("%Y-%m-%d")
                if uid not in cache or cache[uid][0] != today:
                    data = await fetch_timings(u["lat"], u["lon"], now)
                    tz = data["meta"]["timezone"]
                    now = datetime.now(ZoneInfo(tz))
                    cache[uid] = (now.strftime("%Y-%m-%d"), data["timings"], tz)
                day, timings, tz = cache[uid]
                now = datetime.now(ZoneInfo(tz))
                for i, key in enumerate(PRAYER_KEYS):
                    if key == "Sunrise":
                        continue
                    hhmm = timings[key].split()[0]
                    mark = f"{day}-{key}"
                    if now.strftime("%H:%M") == hhmm and u.get("last") != mark:
                        t = T[u.get("lang", "ru")]
                        await app.bot.send_message(
                            int(uid),
                            t["remind_msg"].format(name=t["prayers"][i], time=hhmm),
                            parse_mode="Markdown")
                        set_user(uid, last=mark)
            except Exception as e:  # один сбой не должен останавливать остальных
                print("reminder error:", uid, e)


async def post_init(app):
    app.bot_data["reminder_task"] = asyncio.create_task(reminder_loop(app))


def main():
    app = ApplicationBuilder().token(TOKEN).post_init(post_init).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.LOCATION, on_location))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    app.run_polling()


if __name__ == "__main__":
    main()
