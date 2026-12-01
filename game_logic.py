import random
from sqlalchemy.orm import Session
from fastapi import HTTPException
from models import User, Item, Inventory, Location

enemy_list = {
    "bandits": {
        "name": "Разбойник",
        "health": 60,
        "damage": 10,
        "exp": 50,
        "drops": [
            {"item_id": 1, "chance": 0.4, "count": 1},
            {"item_id": 2, "chance": 0.15, "count": 1},
        ],
    },
    "wolf": {
        "name": "Волк",
        "health": 70,
        "damage": 15,
        "exp": 60,
        "drops": [{"item_id": 1, "chance": 0.5, "count": 1}],
    },
    "dark knight": {
        "name": "Темный рыцарь",
        "health": 80,
        "damage": 20,
        "exp": 90,
        "drops": [
            {"item_id": 2, "chance": 0.35, "count": 1},
            {"item_id": 3, "chance": 0.1, "count": 1},
        ],
    },
}

LEVEL_BASE_EXP = 100
BASE_PLAYER_DAMAGE = 10
DAMAGE_PER_LEVEL = 5


def exp_to_next(level: int) -> int:
    return LEVEL_BASE_EXP * (2 ** (level - 1))


def get_player_damage(level: int) -> int:
    return BASE_PLAYER_DAMAGE + (max(1, level) - 1) * DAMAGE_PER_LEVEL


def player_move(user: User, location_id: int, db: Session):
    location = db.query(Location).filter(Location.location_id == location_id).first()
    if not location:
        raise HTTPException(status_code=404, detail="Локация не найдена")

    user.location_id = location.location_id
    db.commit()

    enemy = None
    if random.random() < 0.35:
        enemy_key = random.choice(list(enemy_list.keys()))
        enemy_data = enemy_list[enemy_key]
        enemy = {
            "key": enemy_key,
            "name": enemy_data["name"],
            "hp": enemy_data["health"],
            "damage": enemy_data["damage"],
            "exp": enemy_data["exp"],
        }

    return {
        "message": f"Вы находитесь в локации {location.location_name}",
        "enemy": enemy,
    }


def player_health(user: User, amount: int, db: Session):
    char = user.character
    if char is None:
        raise HTTPException(status_code=404, detail="Персонаж не найден")
    char.character_health = min(100, char.character_health + amount)
    db.commit()
    return char.character_health


def player_attack(user: User, enemy_key: str, amount: int, enemy_hp: int, db: Session):
    if enemy_key not in enemy_list:
        raise HTTPException(status_code=404, detail="Нет такого врага")

    enemy_data = enemy_list[enemy_key]
    char = user.character
    if char is None:
        raise HTTPException(status_code=404, detail="Персонаж не найден")

    if enemy_hp <= 0:
        enemy_hp = enemy_data["health"]

    logs = []
    bonus_damage = amount if amount >= 40 else 0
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
        char.character_health = 100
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

    if "граната" in item_name.lower() and not enemy_key:
        raise HTTPException(status_code=400, detail="Нет активного врага для гранаты")

    inv_record.quantity -= 1
    if inv_record.quantity == 0:
        db.delete(inv_record)

    effect_msg = f"Вы использовали {item_name}."
    if "зелье" in item_name.lower():
        new_hp = player_health(user, 40, db)
        effect_msg += f" Здоровье восстановлено до {new_hp}."
    elif "граната" in item_name.lower():
        attack_result = player_attack(user, enemy_key, 40, enemy_hp, db)
        effect_msg += " Священная граната наносит 40 дополнительного урона врагу."
        effect_msg += "\n" + "\n".join(attack_result.get("logs", []))
    elif "эликсир" in item_name.lower():
        new_hp = player_health(user, 50, db)
        effect_msg += f" Вы чувствуете прилив сил! Здоровье: {new_hp}."

    db.commit()
    return effect_msg
