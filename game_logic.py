import random
from sqlalchemy.orm import Session
from fastapi import HTTPException
from models import User, Item, Inventory, Location

enemy_list = {
    "bandits": {
        "name": "Разбойник",
        "health": 60,
        "damage": 10,
        "exp": 100,
        "drops": [
            {"item_id": 1, "chance": 0.9, "count": 1},
            {"item_id": 2, "chance": 0.15, "count": 1},
        ],
    },
    "wolf": {
        "name": "Волк",
        "health": 50,
        "damage": 15,
        "exp": 90,
        "drops": [{"item_id": 1, "chance": 0.9, "count": 1}],
    },
    "dark knight": {
        "name": "Темный рыцарь",
        "health": 60,
        "damage": 20,
        "exp": 120,
        "drops": [
            {"item_id": 1, "chance": 0.9, "count": 1},
            {"item_id": 3, "chance": 0.9, "count": 1},
        ],
    },
}

boss_enemy = {
    "skeleton": {
        "name": "Скелет",
        "health": 200,
        "damage": 90,
        "exp": 300,
        "drops": [
            {"item_id": 2, "chance": 0.9, "count": 2},
            {"item_id": 3, "chance": 0.9, "count": 1},
        ]
    }
}

LEVEL_BASE_EXP = 100
BASE_PLAYER_DAMAGE = 10
BASE_PLAYER_HEALTH = 100
DAMAGE_PER_LEVEL = 5


def exp_to_next(level: int) -> int:
    return LEVEL_BASE_EXP + (level - 1) * 100


def get_player_damage(level: int) -> int:
    return BASE_PLAYER_DAMAGE + (max(1, level) - 1) * DAMAGE_PER_LEVEL


def get_player_plus_hp(level: int) -> int:
    return BASE_PLAYER_HEALTH + 20 * (level - 1)


def player_move(user: User, location_id: int, db: Session):
    location = db.query(Location).filter(Location.location_id == location_id).first()
    if not location:
        raise HTTPException(status_code=404, detail="Локация не найдена")

    user.location_id = location.location_id
    db.commit()

    enemy = None
    if random.random() < 0.35:
        char = user.character

        if char is not None and char.character_level >= 5 and random.random() < 0.10:
            enemy_key = random.choice(list(boss_enemy.keys()))
            enemy_data = boss_enemy[enemy_key]
        else:
            enemy_key = random.choice(list(enemy_list.keys()))
            enemy_data = enemy_list[enemy_key]

        enemy = {
            "key": enemy_key,
            "name": enemy_data["name"],
            "hp": enemy_data["health"],
            "damage": enemy_data["damage"],
            "exp": enemy_data["exp"],
            "is_boss": enemy_key in boss_enemy,
        }

    return {
        "message": f"Вы находитесь в локации {location.location_name}",
        "enemy": enemy,
    }


def player_health(user: User, amount: int, db: Session):
    char = user.character
    if char is None:
        raise HTTPException(status_code=404, detail="Персонаж не найден")
    max_hp = get_player_plus_hp(char.character_level)
    char.character_health = min(max_hp, char.character_health + amount)
    db.commit()
    return char.character_health


def player_attack(user: User, enemy_key: str, amount: int, enemy_hp: int, db: Session):
    if enemy_hp <= 0:
        char = user.character
        logs = ["Враг уже повержен!"]
        return {
            "player_hp": char.character_health,
            "level": char.character_level,
            "damage": get_player_damage(char.character_level),
            "enemy_hp": enemy_hp,
            "exp": char.character_exp,
            "exp_to_next": exp_to_next(char.character_level),
            "logs": logs,
        }

    if enemy_key in boss_enemy:
        char = user.character
        if char is None or char.character_level < 5:
            raise HTTPException(
                status_code=403,
                detail="Босс доступен только с 5 уровня. Поднимите уровень."
            )

    if enemy_key not in enemy_list and enemy_key not in boss_enemy:
        raise HTTPException(status_code=404, detail="Нет такого врага")

    enemy_data = boss_enemy.get(enemy_key) or enemy_list[enemy_key]
    char = user.character
    if char is None:
        raise HTTPException(status_code=404, detail="Персонаж не найден")

    if enemy_hp == 0:
        enemy_hp = enemy_data["health"]

    logs = []
    bonus_damage = amount if amount >= 40 else 0
    if getattr(char, "character_buffed", False):
        bonus_damage += getattr(char, "character_bonus_damage", 0)
        char.character_buffed = False
        char.character_bonus_damage = 0
        db.commit()

    base_damage = get_player_damage(char.character_level) + bonus_damage
    player_dmg = random.randint(base_damage, base_damage + 4)

    enemy_hp -= player_dmg
    logs.append(
        f"{char.character_name} (Ур. {char.character_level}) наносит {player_dmg} урона. "
        f"У врага осталось {max(0, enemy_hp)} HP"
    )

    if enemy_hp <= 0:
        char.character_exp = (char.character_exp or 0) + enemy_data["exp"]
        logs.append(f"Вы получили {enemy_data['exp']} EXP.")
        while char.character_exp >= exp_to_next(char.character_level):
            char.character_exp -= exp_to_next(char.character_level)
            char.character_level += 1
            new_dmg = get_player_damage(char.character_level)
            new_health = get_player_plus_hp(char.character_level)
            char.character_health = min(new_health, char.character_health)

            logs.append(
                f"Уровень повышен! Теперь {char.character_level}. "
                f"Базовый урон вырос до {new_dmg}–{new_dmg + 4}!"
            )
        for drop in enemy_data.get("drops", []):
            if random.random() < drop["chance"]:
                add_item(user, drop["item_id"], drop["count"], db)
                item = db.query(Item).filter(Item.item_id == drop["item_id"]).first()
                name = item.item_name if item else "предмет"
                logs.append(f"Получен предмет: {name} (x{drop['count']})")
        logs.append(f"Победа! {enemy_data['name']} повержен.")
        db.commit()
        return {
            "player_hp": char.character_health,
            "level": char.character_level,
            "damage": get_player_damage(char.character_level),
            "enemy_hp": enemy_hp,
            "exp": char.character_exp,
            "exp_to_next": exp_to_next(char.character_level),
            "logs": logs,
        }

    enemy_dmg = random.randint(max(1, enemy_data["damage"] - 2), enemy_data["damage"] + 2)
    char.character_health = max(0, char.character_health - enemy_dmg)
    logs.append(
        f"{enemy_data['name']} бьет в ответ на {enemy_dmg} урона. "
        f"Ваше HP: {char.character_health}"
    )
    if char.character_health == 0:
        max_hp = get_player_plus_hp(char.character_level)
        char.character_health = max_hp
        logs.append("Вы погибли и возродились с полным здоровьем")

    db.commit()
    return {
        "player_hp": char.character_health,
        "level": char.character_level,
        "damage": get_player_damage(char.character_level),
        "enemy_hp": enemy_hp,
        "exp": char.character_exp or 0,
        "exp_to_next": exp_to_next(char.character_level),
        "logs": logs,
    }


def player_inventory(user: User):
    char = user.character
    if char is None or not char.inventory_items:
        return []
    return [
        {"id": inv.item.item_id, "name": inv.item.item_name, "count": inv.quantity}
        for inv in char.inventory_items if inv.item
    ]


def add_item(user: User, item_id: int, count: int, db: Session):
    char = user.character
    if char is None:
        raise HTTPException(status_code=404, detail="Персонаж не найден")

    item = db.query(Item).filter(Item.item_id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Предмет не найден")

    inv_record = db.query(Inventory).filter(
        Inventory.character_id == char.character_id,
        Inventory.item_id == item_id,
    ).first()

    if inv_record:
        inv_record.quantity += count
    else:
        db.add(Inventory(character_id=char.character_id, item_id=item_id, quantity=count))

    db.commit()
    return f"Получен предмет: {item.item_name} (x{count})"


def use_item(user: User, db: Session, item_id: int, enemy_key: str = None, enemy_hp: int = 0):
    char = user.character
    if char is None:
        raise HTTPException(status_code=404, detail="Персонаж не найден")

    inv_record = db.query(Inventory).filter(
        Inventory.character_id == char.character_id,
        Inventory.item_id == item_id,
    ).first()

    if not inv_record or inv_record.quantity <= 0:
        raise HTTPException(status_code=404, detail="Такого предмета нет в инвентаре")

    item_name = inv_record.item.item_name

    if "зелье" in item_name.lower():
        max_hp = get_player_plus_hp(char.character_level)
        if char.character_health >= max_hp:
            raise HTTPException(status_code=400, detail="Здоровье уже на максимуме — зелье не потрачено")

    if "граната" in item_name.lower() and not enemy_key:
        raise HTTPException(status_code=400, detail="Нет активного врага для гранаты")

    inv_record.quantity -= 1
    if inv_record.quantity == 0:
        db.delete(inv_record)

    effect_msg = f"Вы использовали {item_name}."
    new_enemy_hp = enemy_hp

    if "зелье" in item_name.lower():
        new_hp = player_health(user, 60, db)
        effect_msg += f" Здоровье восстановлено до {new_hp}."
    elif "граната" in item_name.lower():
        if enemy_key and enemy_hp > 0:
            new_enemy_hp = enemy_hp - 40
            effect_msg += f" Священная граната наносит 40 урона. У врага осталось {max(0, new_enemy_hp)} HP."
            if new_enemy_hp <= 0:
                effect_msg += " Враг повержен!"
        else:
            effect_msg += " Нет активного врага для гранаты."
    elif "эликсир" in item_name.lower():
        new_hp = player_health(user, 70, db)
        char.character_bonus_damage = 15
        char.character_buffed = True
        db.commit()
        effect_msg += f" Прилив сил! Урон +15 на следующий бой. Здоровье: {new_hp}."

    db.commit()
    return {"result": effect_msg, "enemy_hp": new_enemy_hp}