import tkinter as tk
from tkinter import messagebox
import requests

BASE_URL = "http://127.0.0.1:8000"
token = None


root = tk.Tk()
root.title("Король Артур и священный кубок")
root.geometry("620x660")


def clear_screen():
    for widget in root.winfo_children():
        widget.destroy()


def login_screen():
    clear_screen()

    tk.Label(root, text="Логин:").pack(pady=5)
    user_entry = tk.Entry(root)
    user_entry.pack()

    tk.Label(root, text="Пароль:").pack(pady=5)
    pass_entry = tk.Entry(root, show="*")
    pass_entry.pack()

    def do_login():
        global token
        try:
            resp = requests.post(
                f"{BASE_URL}/login",
                json={"username": user_entry.get(), "password": pass_entry.get()},
                timeout=3,
            )
            if resp.status_code == 200:
                token = resp.json()["token"]
                game_screen()
            else:
                messagebox.showerror(
                    "Ошибка", resp.json().get("detail", "Ошибка входа")
                )
        except Exception as e:
            messagebox.showerror("Ошибка соединения", f"Сервер недоступен:\n{e}")

    def do_register():
        try:
            resp = requests.post(
                f"{BASE_URL}/register",
                json={"username": user_entry.get(), "password": pass_entry.get()},
                timeout=3,
            )
            if resp.status_code == 200:
                messagebox.showinfo("Успех", resp.json()["message"])
            else:
                messagebox.showerror(
                    "Ошибка", resp.json().get("detail", "Ошибка регистрации")
                )
        except Exception as e:
            messagebox.showerror("Ошибка соединения", f"Сервер недоступен:\n{e}")

    tk.Button(root, text="Войти", command=do_login, width=15).pack(pady=10)
    tk.Button(root, text="Регистрация", command=do_register, width=15).pack()


def game_screen():
    clear_screen()
    shown_logs = []
    current_state = {}
    combat_state = {"enemy_key": None, "enemy_hp": 0}

    def append_log(text, tag=None):
        log_text.config(state=tk.NORMAL)
        log_text.insert(tk.END, text + "\n", tag)
        log_text.see(tk.END)
        log_text.config(state=tk.DISABLED)

    def append_log2(text, tag=None):
        log_text2.config(state=tk.NORMAL)
        log_text2.insert(tk.END, text + "\n", tag)
        log_text2.see(tk.END)
        log_text2.config(state=tk.DISABLED)

    stats_label = tk.Label(root, text="Загрузка...", font=("Arial", 10, "bold"))
    stats_label.pack(pady=5)

    inv_label = tk.Label(root, text="Инвентарь: пусто", wraplength=580)
    inv_label.pack(pady=2)

    action_frame = tk.Frame(root)
    action_frame.pack(pady=4)

    btn_frame = tk.Frame(root)
    btn_frame.pack(pady=4)

    tk.Label(root, text="События мира:", font=("Arial", 9, "bold")).pack(
        anchor="w", padx=25
    )
    log_text = tk.Text(root, height=10, width=68, state=tk.DISABLED)
    log_text.pack(pady=3)
    log_text.tag_config("error", foreground="red")
    log_text.tag_config("info", foreground="blue")
    log_text.tag_config("combat", foreground="darkgreen")

    tk.Label(root, text="Чат игроков:", font=("Arial", 9, "bold")).pack(
        anchor="w", padx=25
    )
    log_text2 = tk.Text(root, height=9, width=68, state=tk.DISABLED)
    log_text2.pack(pady=3)
    log_text2.tag_config("error", foreground="red")
    log_text2.tag_config("info", foreground="blue")

    chat_frame = tk.Frame(root)
    chat_frame.pack(pady=6)

    chat_entry = tk.Entry(chat_frame, width=50)
    chat_entry.pack(side=tk.LEFT, padx=4)

    def do_inventory_dialog(on_use=None):
        if not token:
            return
        player = current_state.get("player", {})
        items = player.get("inventory", [])

        win = tk.Toplevel(root)
        win.title("Инвентарь")
        win.geometry("340x300")
        win.transient(root)
        win.grab_set()

        tk.Label(win, text="Ваши предметы:", font=("Arial", 10, "bold")).pack(pady=8)

        if not items:
            tk.Label(win, text="В инвентаре пусто.", fg="gray").pack(pady=20)
            tk.Button(win, text="Закрыть", command=win.destroy, width=15).pack()
            return

        def use_selected_item(item_id, item_name):
            try:
                payload = {
                    "token": token,
                    "item_id": item_id,
                    "enemy_key": combat_state.get("enemy_key"),
                    "enemy_hp": combat_state.get("enemy_hp", 0),
                }
                resp = requests.post(
                    f"{BASE_URL}/user/use_item",
                    json=payload,
                    timeout=3,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    result = data.get("result", "")
                    if isinstance(result, dict):
                        result = result.get("result", "")
                    if "enemy_hp" in data:
                        combat_state["enemy_hp"] = data["enemy_hp"]
                    append_log(f"[Предмет]: {result}", "info")
                    for line in result.split("\n"):
                        if line.strip():
                            append_log(f"[Бой]: {line}", "combat")
                    update_state()
                    if on_use:
                        on_use(item_id, item_name)
                    win.destroy()
                else:
                    messagebox.showerror(
                        "Ошибка", resp.json().get("detail", "Не удалось использовать")
                    )
            except Exception as e:
                messagebox.showerror("Ошибка сети", str(e))

        for item in items:
            row = tk.Frame(win)
            row.pack(fill="x", padx=15, pady=3)
            tk.Label(row, text=f"{item['name']} (x{item['count']})").pack(side=tk.LEFT)
            tk.Button(
                row,
                text="Использовать",
                command=lambda iid=item["id"], iname=item["name"]: use_selected_item(iid, iname),
            ).pack(side=tk.RIGHT)

    def open_combat(enemy):
        if not token:
            return
        win = tk.Toplevel(root)
        win.title(f"Бой: {enemy.get('name', 'Враг')}")
        win.geometry("360x360")
        win.transient(root)
        win.grab_set()
        win.protocol("WM_DELETE_WINDOW", lambda: None)

        combat_state["enemy_key"] = enemy.get("key", "bandits")
        combat_state["enemy_hp"] = enemy.get("hp", 60)
        enemy_damage = enemy.get("damage", 10)

        hp_label = tk.Label(
            win, text=f"Враг: {enemy.get('name', 'Враг')} — HP: {combat_state['enemy_hp']}"
        )
        hp_label.pack(pady=5)

        exp_label = tk.Label(win, text="")
        exp_label.pack(pady=2)

        status_label = tk.Label(win, text="Бой идёт. Отступить нельзя.", fg="red")
        status_label.pack(pady=2)

        log_box = tk.Text(win, height=7, width=42, state=tk.DISABLED)
        log_box.pack(pady=4)

        def combat_log(text):
            log_box.config(state=tk.NORMAL)
            log_box.insert(tk.END, text + "\n")
            log_box.see(tk.END)
            log_box.config(state=tk.DISABLED)

        def enable_close():
            win.protocol("WM_DELETE_WINDOW", win.destroy)
            status_label.config(text="Бой окончен. Можно закрыть.")
            retreat_btn.config(state=tk.NORMAL)

        def finish_combat(reason):
            combat_log(reason)
            append_log(f"[Бой]: {reason}", "combat")
            update_state() 
            enable_close()
            win.after(1000, win.destroy)

        def do_hit():
            if not token:
                return
            try:
                resp = requests.post(
                    f"{BASE_URL}/user/attack",
                    json={
                        "token": token,
                        "enemy_key": combat_state["enemy_key"],
                        "damage": enemy_damage,
                        "enemy_hp": combat_state["enemy_hp"],
                    },
                    timeout=3,
                )
                if resp.status_code == 200:
                    data = resp.json()

                    logs = data.get("logs", [])
                    if isinstance(logs, str):
                        logs = logs.split("\n")
                    for line in logs:
                        if line.strip():
                            combat_log(line)
                            append_log(f"[Бой]: {line}", "combat")

                    new_enemy_hp = data.get("enemy_hp")
                    if new_enemy_hp is not None:
                        combat_state["enemy_hp"] = new_enemy_hp

                    hp_label.config(
                        text=f"Враг: {enemy.get('name', 'Враг')} — HP: {combat_state['enemy_hp']}"
                    )

                    exp = data.get("exp")
                    exp_next = data.get("exp_to_next")
                    if exp is not None and exp_next is not None:
                        exp_label.config(text=f"EXP: {exp} / {exp_next}")

                    # Обновляем золото игрока сразу из ответа боя
                    gold = data.get("gold")
                    if gold is not None:
                        current_state.setdefault("player", {})["gold"] = gold

                    player_hp = data.get("player_hp")
                    if combat_state["enemy_hp"] <= 0:
                        finish_combat("Враг повержен!")
                    elif player_hp is not None and player_hp <= 0:
                        finish_combat("Вы погибли. Бой окончен.")
                else:
                    detail = ""
                    try:
                        detail = resp.json().get("detail", "атака не удалась")
                    except Exception:
                        detail = "атака не удалась"
                    combat_log(f"Ошибка: {detail}")
            except Exception as e:
                combat_log(f"Ошибка сети: {e}")

        def open_inventory_from_combat():
            do_inventory_dialog(on_use=on_item_used_in_combat)

        def on_item_used_in_combat(item_id, item_name):
            hp_label.config(
                text=f"Враг: {enemy.get('name', 'Враг')} — HP: {combat_state['enemy_hp']}"
            )
            if combat_state.get("enemy_hp", 0) <= 0:
                finish_combat("Враг повержен гранатой!")

        tk.Button(win, text="Атаковать", command=do_hit, width=14).pack(pady=3)
        tk.Button(win, text="Инвентарь", command=open_inventory_from_combat, width=14).pack(pady=3)
        retreat_btn = tk.Button(win, text="Отступить", command=win.destroy, width=14, state=tk.DISABLED)
        retreat_btn.pack(pady=3)

    def do_move_dialog():
        if not token:
            return
        locations = current_state.get("locations", [])
        if not locations:
            messagebox.showinfo("Перемещение", "Список локаций пока не загружен.")
            return

        win = tk.Toplevel(root)
        win.title("Выбор локации")
        win.geometry("280x260")
        win.transient(root)
        win.grab_set()

        tk.Label(win, text="Куда отправиться?", font=("Arial", 10, "bold")).pack(pady=8)

        def send_move(loc_id):
            try:
                resp = requests.post(
                    f"{BASE_URL}/user/move",
                    json={"token": token, "location_id": loc_id},
                    timeout=3,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    append_log(f"[Перемещение]: {data.get('message')}", "info")
                    enemy = data.get("enemy")
                    if enemy:
                        if enemy.get("is_boss"):
                            append_log(f"[Мир]: Здесь БОСС — {enemy.get('name', 'враг')}!", "error")
                        else:
                            append_log(f"[Мир]: Здесь {enemy.get('name', 'враг')}!", "combat")
                        open_combat(enemy)
                    else:
                        append_log("[Мир]: Вокруг спокойно.", "info")
                    update_state()
                    win.destroy()
                else:
                    messagebox.showerror(
                        "Ошибка", resp.json().get("detail", "Не удалось перейти")
                    )
            except Exception as e:
                messagebox.showerror("Ошибка сети", str(e))

        for loc in locations:
            tk.Button(
                win,
                text=loc["name"],
                width=24,
                command=lambda lid=loc["id"]: send_move(lid),
            ).pack(pady=3)

    def do_show_users():
        if not token:
            return
        try:
            resp = requests.get(f"{BASE_URL}/online/{token}", timeout=2)
            if resp.status_code == 200:
                data = resp.json()
                users = data.get("online_players", [])
                if users:
                    users_str = ", ".join(users)
                    append_log(f"[Онлайн ({len(users)})]: {users_str}", "info")
                    messagebox.showinfo(
                        "Игроки в сети",
                        f"Всего в сети: {len(users)}\n\n"
                        + "\n".join(f"• {u}" for u in users),
                    )
                else:
                    append_log("[Онлайн]: Никого нет в сети.", "info")
                    messagebox.showinfo("Игроки в сети", "Никого нет в сети.")
            else:
                append_log("[Ошибка]: Не удалось получить список игроков.", "error")
        except Exception as e:
            append_log(f"[Ошибка сети]: {e}", "error")

    def do_show_leaders():
        if not token:
            return
        try:
            resp = requests.get(f"{BASE_URL}/state/{token}", timeout=2)
            if resp.status_code == 200:
                leaders = resp.json().get("leaderboard", [])
                if leaders:
                    leaders_text = "\n".join(
                        f"{i}. {item['username']} — {item['score']}"
                        for i, item in enumerate(leaders, 1)
                    )
                    append_log(f"[Топ-5 лидеров]:\n{leaders_text}", "info")
                    messagebox.showinfo("Таблица лидеров", leaders_text)
                else:
                    messagebox.showinfo("Список лидеров пока пуст.")
            else:
                append_log(
                    f"[Ошибка {resp.status_code}]: Не удалось загрузить лидеров.",
                    "error",
                )
        except Exception as e:
            append_log(f"[Ошибка сети]: {e}", "error")

    def user_chat_message(event=None):
        if not token:
            return
        msg = chat_entry.get().strip()
        if not msg:
            return
        try:
            resp = requests.post(
                f"{BASE_URL}/chat/send",
                json={"token": token, "comment": msg},
                timeout=2,
            )
            if resp.status_code == 200:
                chat_entry.delete(0, tk.END)
                update_state()
            else:
                append_log2(
                    f"[Ошибка чата {resp.status_code}]: Не удалось отправить.", "error"
                )
        except Exception as e:
            append_log2(f"[Ошибка сети]: {e}", "error")

    chat_entry.bind("<Return>", user_chat_message)
    tk.Button(
        chat_frame, text="Отправить", command=user_chat_message, width=12
    ).pack(side=tk.LEFT)

    def do_logout():
        global token
        if token:
            try:
                requests.post(
                    f"{BASE_URL}/user/logout", json={"token": token}, timeout=1
                )
            except Exception:
                pass
        token = None
        login_screen()

    def open_shop():
        if not token:
            return

        win = tk.Toplevel(root)
        win.title("Магазин")
        win.geometry("420x420")
        win.transient(root)
        win.grab_set()

        tk.Label(win, text="Товары торговца", font=("Arial", 11, "bold")).pack(pady=8)

        shop_list = tk.Frame(win)
        shop_list.pack(fill="both", expand=True, padx=12)

        def render_shop(items):
            for w in shop_list.winfo_children():
                w.destroy()
            if not items:
                tk.Label(shop_list, text="Пусто. Обновите список.", fg="gray").pack(pady=20)
                return
            for it in items:
                row = tk.Frame(shop_list)
                row.pack(fill="x", pady=3)
                tk.Label(
                    row,
                    text=f"{it['name']} — {it['price']} золота (x{it['count']})",
                ).pack(side=tk.LEFT)
                tk.Button(
                    row,
                    text="Купить",
                    command=lambda iid=it["item_id"], pr=it["price"]: buy_one(iid, pr),
                ).pack(side=tk.RIGHT)

        def buy_one(item_id, price):
            try:
                resp = requests.post(
                    f"{BASE_URL}/shop/buy",
                    json={
                        "token": token,
                        "item_id": item_id,
                    },
                    timeout=3,
                    )
                if resp.status_code == 200:
                    append_log(f"[Магазин]: Куплено (id {item_id})", "info")
                    update_state()
                    refresh_shop()
                else:
                    detail = ""
                try:
                    detail = resp.json().get("detail", "")
                except Exception:
                    pass
                messagebox.showerror("Ошибка", detail or resp.text or "Не удалось купить")
            except Exception as e:
                messagebox.showerror("Ошибка сети", str(e))

        def refresh_shop():
            try:
                resp = requests.get(f"{BASE_URL}/shop/{token}", timeout=3)
                if resp.status_code == 200:
                    render_shop(resp.json().get("items", []))
                else:
                    messagebox.showerror("Ошибка", "Не удалось загрузить магазин")
            except Exception as e:
                messagebox.showerror("Ошибка сети", str(e))

        tk.Button(win, text="Обновить", command=refresh_shop, width=14).pack(pady=6)
        refresh_shop()

    tk.Button(action_frame, text="Идти", command=do_move_dialog, width=12).pack(
        side=tk.LEFT, padx=4
    )
    tk.Button(action_frame, text="Инвентарь", command=lambda: do_inventory_dialog(), width=12).pack(
        side=tk.LEFT, padx=4
    )
    tk.Button(action_frame, text="Магазин", command=open_shop, width=12).pack(
        side=tk.LEFT, padx=4
    )

    tk.Button(btn_frame, text="Онлайн", command=do_show_users, width=12).pack(
        side=tk.LEFT, padx=4
    )
    tk.Button(btn_frame, text="Лидеры", command=do_show_leaders, width=12).pack(
        side=tk.LEFT, padx=4
    )
    tk.Button(btn_frame, text="Выйти", command=do_logout, width=12).pack(
        side=tk.LEFT, padx=4
    )

    def update_state():
        nonlocal shown_logs, current_state
        global token
        if not token:
            return
        try:
            resp = requests.get(f"{BASE_URL}/state/{token}", timeout=1)
            if resp.status_code != 200:
                token = None
                messagebox.showwarning("Сессия", "Сессия истекла")
                login_screen()
                return

            state = resp.json()
            current_state = state
            p = state["player"]

            inv_list = []
            for item in p.get("inventory", []):
                prefix = f"[{item['id']}] " if "id" in item else ""
                inv_list.append(f"{prefix}{item['name']} (x{item['count']})")
            inv_text = ", ".join(inv_list) if inv_list else "пусто"

            inv_label.config(text=f"Инвентарь: {inv_text}")
            exp = p.get("exp", 0)
            exp_next = p.get("exp_to_next", 100)
            gold = p.get("gold", 0)
            stats_label.config(
                text=(
                    f"{p['username']} | Ур: {p['level']} | HP: {p['hp']} | "
                    f"EXP: {exp}/{exp_next} | Золото: {gold} | Локация: {p['location']} | "
                    f"Онлайн: {len(state['online_players'])}"
                )
            )

            server_logs = state.get("logs", [])
            if server_logs != shown_logs:
                for line in server_logs:
                    if line not in shown_logs:
                        if line.startswith("[СИСТЕМА]:") or line.startswith("[МИР]:"):
                            append_log(line, "info")
                        else:
                            append_log2(line)
                shown_logs = list(server_logs)
        except Exception as e:
            append_log(f"[Ошибка сети]: {e}", "error")

    def poll():
        if token:
            update_state()
        root.after(1000, poll)

    poll()


def on_closing():
    global token
    if token:
        try:
            requests.post(f"{BASE_URL}/user/logout", json={"token": token}, timeout=2)
        except Exception:
            pass
    root.destroy()


root.protocol("WM_DELETE_WINDOW", on_closing)
login_screen()
root.mainloop()