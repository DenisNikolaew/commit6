from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, String, DateTime, ForeignKey, text, event, inspect
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

DATABASE_URL = "sqlite:///./gameDB.db"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
)

@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class Location(Base):
    __tablename__ = "locations"
    location_id = Column(Integer, primary_key=True, index=True)
    location_name = Column(String(50), default="Таверна")

class Character(Base):
    __tablename__ = "characters"
    character_id = Column(Integer, primary_key=True, index=True)
    character_name = Column(String(50), unique=True, index=True)
    character_health = Column(Integer, default=100)
    character_level = Column(Integer, default=1)
    character_exp = Column(Integer, default=0)
    character_gold = Column(Integer, default=100)
    character_bonus_damage = Column(Integer, default=0)
    character_buffed = Column(Integer, default=0)

    inventory_items = relationship("Inventory", back_populates="character")

class User(Base):
    __tablename__ = "users"
    user_id = Column(Integer, primary_key=True, index=True)
    character_id = Column(Integer, ForeignKey("characters.character_id"))
    username = Column(String(50), unique=True, index=True)
    userpassword = Column(String(50))
    location_id = Column(Integer, ForeignKey("locations.location_id"))
    create_at = Column(DateTime, default=datetime.utcnow)

    character = relationship("Character")
    location = relationship("Location")

class Item(Base):
    __tablename__ = "items"
    item_id = Column(Integer, primary_key=True, index=True)
    item_name = Column(String(50))
    item_quantity = Column(Integer)
    max_stack = Column(Integer, default=10)

class Inventory(Base):
    __tablename__ = "inventory"
    inventory_id = Column(Integer, primary_key=True, index=True)
    item_id = Column(Integer, ForeignKey("items.item_id"))
    character_id = Column(Integer, ForeignKey("characters.character_id"))
    quantity = Column(Integer)
    slot_index = Column(Integer)

    character = relationship("Character", back_populates="inventory_items")
    item = relationship("Item")

class UserSession(Base):
    __tablename__ = "usersessions"
    session_token = Column(String(100), primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.user_id"))
    created_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime)

    user = relationship("User")

def init_db():
    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)
    columns = [col["name"] for col in inspector.get_columns("characters")]

    if "character_exp" not in columns:
        with engine.begin() as conn:
            conn.execute(text(
                "ALTER TABLE characters ADD COLUMN character_exp INTEGER NOT NULL DEFAULT 0"
            ))
    if "character_gold" not in columns:
        with engine.begin() as conn:
            conn.execute(text(
                "ALTER TABLE characters ADD COLUMN character_gold INTEGER NOT NULL DEFAULT 100"
            ))
    if "character_bonus_damage" not in columns:
        with engine.begin() as conn:
            conn.execute(text(
                "ALTER TABLE characters ADD COLUMN character_bonus_damage INTEGER NOT NULL DEFAULT 0"
            ))
    if "character_buffed" not in columns:
        with engine.begin() as conn:
            conn.execute(text(
                "ALTER TABLE characters ADD COLUMN character_buffed INTEGER NOT NULL DEFAULT 0"
            ))