from __future__ import annotations
import os

BATTLE_URL      = os.environ.get("BATTLE_URL",  "http://localhost:8003")
PARTY_URL       = os.environ.get("PARTY_URL",   "http://localhost:8002")
MAX_ROOMS       = 30
MAX_PARTY_SIZE  = 5
MAX_SAVED_PARTIES = 5
INN_MAX_ROOM    = 10          # heroes for hire only in rooms 1-10
INN_HERO_CLASSES = ["order", "chaos", "warrior", "mage"]
