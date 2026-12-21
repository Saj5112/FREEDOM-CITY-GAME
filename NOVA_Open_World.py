"""NOVA: THE FREEDOM WORLD — 2D Ultimate Edition

A lightweight offline open-world driving/walking game made with Python's
built-in Tkinter library. No Pygame, Ursina, external assets, or downloads
are required. Save data is stored next to this file in nova_save.json.

Controls
--------
WASD / Arrow keys : Walk / drive
SHIFT             : Run
E                 : Enter / exit a car
F                 : Talk to NPCs / get missions from Ravi
C                 : Open dealership (when nearby)
R                 : Refuel (at a fuel station)
G                 : Repair (at a garage)
H                 : Buy / use your house (when nearby)
O                 : Change outfit (at clothing shop)
1-4               : Buy a vehicle in the dealership
P / ESC           : Pause / resume
CTRL+S            : Save game
F11               : Toggle fullscreen
"""

import json
import math
import os
import random
import time
import tkinter as tk
from pathlib import Path

SCREEN_W, SCREEN_H = 1100, 720
WORLD_W, WORLD_H = 4800, 4800
ROAD_GAP, ROAD_W = 600, 108
FRAME_MS = 16
SAVE_PATH = Path(__file__).resolve().with_name("nova_save.json")

GRASS = "#588b55"
ROAD = "#484e55"
SIDEWALK = "#92958a"
ROAD_LINE = "#d9c77b"

VEHICLE_CATALOG = [
    {"name": "NOVA Compact", "price": 0, "color": "#287ab2", "max_speed": 320, "handling": 1.0},
    {"name": "City Sedan", "price": 850, "color": "#cf5b4b", "max_speed": 360, "handling": 1.05},
    {"name": "Sunset Coupe", "price": 1450, "color": "#e1a735", "max_speed": 420, "handling": 0.95},
    {"name": "Ranger SUV", "price": 1900, "color": "#4f8b65", "max_speed": 345, "handling": 1.25},
    {"name": "Bluebird Sport", "price": 2800, "color": "#8666b5", "max_speed": 480, "handling": 0.9},
]
OUTFITS = [
    {"name": "Blue Jacket", "shirt": "#354f83", "pants": "#29384a"},
    {"name": "Red Hoodie", "shirt": "#bf554c", "pants": "#343c56"},
    {"name": "Green Casual", "shirt": "#4c8d58", "pants": "#51463a"},
    {"name": "Sunset Outfit", "shirt": "#d18a36", "pants": "#51405c"},
]


def clamp(value, low, high):
    return max(low, min(high, value))


def distance(x1, y1, x2, y2):
    return math.hypot(x2 - x1, y2 - y1)


def circle_hits_rect(cx, cy, radius, rect):
    x, y, w, h = rect
    nx = clamp(cx, x, x + w)
    ny = clamp(cy, y, y + h)
    return (cx - nx) ** 2 + (cy - ny) ** 2 < radius ** 2


def make_world():
    """Create a deterministic city layout with reserved landmark districts."""
    rng = random.Random(5112)
    buildings, trees, rocks = [], [], []
    wall_colors = ["#c8b69a", "#b8c4b3", "#d0c6a9", "#b9b9c1", "#c9a995",
                   "#d4b2a2", "#b2c9ce", "#d2c18e"]
    roof_colors = ["#80584d", "#666b70", "#88765f", "#706b62", "#8b6e63",
                   "#695b75", "#77604d"]
    tree_colors = ["#347b43", "#3f8849", "#4c9250", "#39733e"]
    kinds = ["HOME", "SHOP", "CAFE", "OFFICE", "HOME", "APARTMENT", "MARKET"]

    # One dedicated city block for each important service/landmark.
    special_cells = {
        (3, 3): ("DEALER", "#3e8ea8"),
        (1, 4): ("FUEL", "#c78b36"),
        (5, 3): ("GARAGE", "#657d8d"),
        (4, 5): ("CLOTHES", "#ae6c96"),
        (5, 5): ("HOME", "#7d584c"),
        (6, 4): ("HOME", "#7d584c"),
        (2, 5): ("HOME", "#7d584c"),
    }
    reserved = set(special_cells)
    # Airport and beach are drawn as open areas, not cluttered with buildings.
    airport_cells = {(0, 0), (1, 0), (0, 1), (1, 1)}
    beach_cells = {(6, 5), (6, 6), (7, 6), (6, 7), (7, 7)}
    park_cells = {(4, 4)}
    reserved.update(park_cells)

    for gx in range(WORLD_W // ROAD_GAP):
        for gy in range(WORLD_H // ROAD_GAP):
            if (gx, gy) in reserved or (gx, gy) in airport_cells or (gx, gy) in beach_cells:
                continue
            left = gx * ROAD_GAP + ROAD_W // 2 + 24
            top = gy * ROAD_GAP + ROAD_W // 2 + 24
            right = (gx + 1) * ROAD_GAP - ROAD_W // 2 - 24
            bottom = (gy + 1) * ROAD_GAP - ROAD_W // 2 - 24
            cell_buildings = []
            for _ in range(rng.randint(2, 3)):
                for _attempt in range(24):
                    bw, bh = rng.randint(72, 132), rng.randint(68, 122)
                    bx = rng.randint(left, max(left, right - bw))
                    by = rng.randint(top, max(top, bottom - bh))
                    candidate = (bx, by, bw, bh)
                    if not any(not (bx + bw + 35 < ox or ox + ow + 35 < bx or
                                    by + bh + 35 < oy or oy + oh + 35 < by)
                               for ox, oy, ow, oh in cell_buildings):
                        cell_buildings.append(candidate)
                        kind = rng.choice(kinds)
                        buildings.append({"rect": candidate, "wall": rng.choice(wall_colors),
                                          "roof": rng.choice(roof_colors), "kind": kind,
                                          "sign_color": "#c28a36"})
                        break
            for _ in range(rng.randint(4, 7)):
                tx = rng.randint(left + 10, right - 10)
                ty = rng.randint(top + 10, bottom - 10)
                if any(x - 25 <= tx <= x + w + 25 and y - 25 <= ty <= y + h + 25
                       for x, y, w, h in cell_buildings):
                    continue
                trees.append((tx, ty, rng.randint(13, 21), rng.choice(tree_colors)))
            for _ in range(rng.randint(1, 3)):
                rocks.append((rng.randint(left, right), rng.randint(top, bottom), rng.randint(3, 7)))

    facility_points = {}
    for (gx, gy), (kind, sign_color) in special_cells.items():
        x = gx * ROAD_GAP + ROAD_GAP / 2 - 78
        y = gy * ROAD_GAP + ROAD_GAP / 2 - 58
        rect = (int(x), int(y), 156, 116)
        buildings.append({"rect": rect, "wall": "#d0c4ac", "roof": "#655d5a",
                          "kind": kind, "sign_color": sign_color})
        facility_points[kind] = (x + 78, y + 58)

    homes = [(3300, 3300), (3900, 2700), (1500, 3300)]
    for i, (hx, hy) in enumerate(homes):
        facility_points[f"HOME_{i}"] = (hx, hy)

    facility_points["AIRPORT"] = (850, 720)
    facility_points["BEACH"] = (3800, 4210)
    facility_points["FOUNTAIN"] = (2700, 2700)
    facility_points["PARK"] = (2700, 2700)
    return buildings, trees, rocks, facility_points


class NovaOpenWorld:
    def __init__(self, root):
        self.root = root
        root.title("NOVA: The Freedom World — 2D Ultimate")
        root.geometry(f"{SCREEN_W}x{SCREEN_H}")
        root.minsize(820, 580)
        root.configure(bg="#101b29")
        self.canvas = tk.Canvas(root, bg=GRASS, highlightthickness=0, cursor="arrow")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.focus_set()
        self.canvas.bind("<KeyPress>", self.key_down)
        self.canvas.bind("<KeyRelease>", self.key_up)
        self.canvas.bind("<Button-1>", self.handle_click)
        self.canvas.bind("<Motion>", self.handle_motion)
        self.canvas.bind("<FocusOut>", lambda _e: self.keys.clear())
        root.bind("<Escape>", self.handle_escape)
        root.bind("<F11>", self.toggle_fullscreen)
        root.protocol("WM_DELETE_WINDOW", self.on_close)

        self.keys = set()
        self.mode = "menu"  # menu/settings/game/pause/dealership
        self.previous_mode = "menu"
        self.ui_buttons = []
        self.hovered_button = None
        self.fullscreen = False
        self.show_hud = True
        self.show_minimap = True

        self.buildings, self.trees, self.rocks, self.facilities = make_world()
        self.obstacles = [b["rect"] for b in self.buildings if b["kind"] != "PARK"]
        self.obstacles.extend((x-r*.7, y-r*.7, r*1.4, r*1.4) for x, y, r, _ in self.trees)
        self.npcs = self.create_npcs()
        self.traffic = self.create_traffic()
        self.mission_definitions = self.create_missions()
        self.side_job_templates = self.create_side_jobs()
        self.active_mission = None
        self.mission_stage = 0
        self.missions_completed = 0
        self.side_jobs_completed = 0

        self.player_x, self.player_y = WORLD_W / 2, WORLD_H / 2 + 42
        self.player_angle = 0.0
        self.walk_phase = 0.0
        self.outfit_index = 0
        self.in_car = False
        self.exit_anim = 0.0
        self.entry_anim = 0.0
        self.vehicles = [self.new_vehicle(0, self.player_x + 70, self.player_y - 42)]
        self.next_vehicle_uid = 2
        self.current_vehicle_uid = None
        self.money = 500
        self.owned_house = False
        self.house_position = self.facilities["HOME_0"]
        self.health = 100
        self.player_hit_cooldown = 0.0

        self.game_minutes = 8 * 60
        self.weather = "Clear"
        self.weather_timer = 170.0
        self.rain_drops = []
        self.world_time = 0.0
        self.camera_x = self.camera_y = 0.0
        self.message = "Welcome to NOVA! Find Ravi for your first mission."
        self.message_until = time.monotonic() + 5
        self.last_time = time.monotonic()
        self.last_autosave = time.monotonic()
        self.running = True
        self.load_status = "No saved game found yet."
        self.tick()

    # ---------------------------- World data ----------------------------
    def new_vehicle(self, catalog_index, x, y):
        model = VEHICLE_CATALOG[catalog_index]
        vehicle = {"uid": getattr(self, "next_vehicle_uid", 1), "model": model["name"],
                   "catalog": catalog_index, "x": float(x), "y": float(y), "angle": math.pi/2,
                   "speed": 0.0, "color": model["color"], "max_speed": model["max_speed"],
                   "handling": model["handling"], "fuel": 100.0, "damage": 0.0, "collision_cooldown": 0.0, "obstacle_collision_cooldown": 0.0}
        return vehicle

    def create_npcs(self):
        rng = random.Random(7331)
        people = []
        names = ["Maya", "Kavin", "Nila", "Arun", "Rohan", "Asha", "Dilan", "Leah",
                 "Imran", "Savi", "Noah", "Tara", "Milan", "Zara", "Ishan", "Amaya"]
        clothes = ["#e2a34a", "#b86d66", "#4e91a6", "#806db0", "#6e9b65", "#d27f9a"]
        gx, gy = WORLD_W/2, WORLD_H/2 - 175
        people.append({"x": gx, "y": gy, "home_x": gx, "home_y": gy, "target_x": gx,
                       "target_y": gy, "name": "RAVI", "role": "guide", "color": "#f0c34e",
                       "speed": 0, "angle": math.pi, "phase": 0})
        # Place residents outside landmark blocks and away from the starter vehicle.
        for i in range(42):
            pos = None
            for _ in range(220):
                x, y = rng.randint(170, WORLD_W-170), rng.randint(170, WORLD_H-170)
                if distance(x, y, gx, gy) < 250 or distance(x, y, WORLD_W/2, WORLD_H/2) < 190:
                    continue
                if any(circle_hits_rect(x, y, 12, ob) for ob in self.obstacles):
                    continue
                if any(distance(x, y, n["x"], n["y"]) < 55 for n in people):
                    continue
                pos = x, y
                break
            if pos:
                x, y = pos
                people.append({"x": x, "y": y, "home_x": x, "home_y": y,
                               "target_x": x, "target_y": y, "name": names[i % len(names)],
                               "role": "resident", "color": clothes[i % len(clothes)],
                               "speed": rng.randint(22, 42), "angle": rng.random()*math.tau,
                               "wait": rng.uniform(.3, 2.8), "phase": rng.random()*math.tau})
        return people

    def create_traffic(self):
        rng = random.Random(9202)
        cars = []
        colors = ["#d75a4e", "#e0b44c", "#e8e8e0", "#6b8da9", "#454c58", "#74a17a"]
        for i in range(26):
            horizontal = bool(rng.getrandbits(1))
            lane = rng.choice([-23, 23])
            if horizontal:
                y = rng.randint(1, WORLD_H//ROAD_GAP-1)*ROAD_GAP + lane
                x = rng.randint(80, WORLD_W-80)
                dx, dy = rng.choice([-1, 1]), 0
                angle = math.pi/2 if dx > 0 else -math.pi/2
            else:
                x = rng.randint(1, WORLD_W//ROAD_GAP-1)*ROAD_GAP + lane
                y = rng.randint(80, WORLD_H-80)
                dx, dy = 0, rng.choice([-1, 1])
                angle = 0 if dy > 0 else math.pi
            cars.append({"x": float(x), "y": float(y), "dx": dx, "dy": dy,
                         "speed": rng.randint(65, 110), "angle": angle,
                         "color": rng.choice(colors), "wait": 0.0})
        return cars

    def create_missions(self):
        return [
            {"name": "COURIER RUN", "description": "Collect a parcel and deliver it across town.",
             "reward": 250, "stages": [
                 {"x": 3000, "y": 2400, "label": "PARCEL PICKUP", "text": "Collect the parcel at the east crossroads."},
                 {"x": 3000, "y": 3000, "label": "DELIVERY POINT", "text": "Deliver the parcel to the south district."}]},
            {"name": "TAXI DRIVER", "description": "Pick up a passenger and drive to the north district.",
             "reward": 400, "stages": [
                 {"x": 3600, "y": 2400, "label": "PASSENGER", "text": "Drive to the passenger in your car.", "car": True},
                 {"x": 3600, "y": 1800, "label": "TAXI DESTINATION", "text": "Take the passenger to the destination.", "car": True}]},
            {"name": "AIRPORT PICKUP", "description": "Drive to the airport and collect a visitor.",
             "reward": 500, "stages": [
                 {"x": 850, "y": 720, "label": "AIRPORT ARRIVALS", "text": "Visit the airport arrivals area."},
                 {"x": 1500, "y": 1200, "label": "CITY DROP-OFF", "text": "Bring the visitor back towards the city.", "car": True}]},
            {"name": "BEACH DAY", "description": "Visit NOVA beach and the seaside fountain.",
             "reward": 300, "stages": [
                 {"x": 3800, "y": 4210, "label": "NOVA BEACH", "text": "Enjoy the beach on the east coast."},
                 {"x": 2700, "y": 2700, "label": "CITY FOUNTAIN", "text": "Return to the central fountain."}]},
            {"name": "FUEL CHECK", "description": "Drive to a fuel station and refuel your car.",
             "reward": 220, "stages": [
                 {"x": 1050, "y": 2700, "label": "FUEL STATION", "text": "Park beside the fuel pumps and press R.", "car": True}]},
            {"name": "CITY EXPLORER", "description": "Explore the old town and green district.",
             "reward": 350, "stages": [
                 {"x": 1800, "y": 1800, "label": "OLD TOWN", "text": "Explore the old town crossroads."},
                 {"x": 1200, "y": 3000, "label": "GREEN DISTRICT", "text": "Visit the green district crossroads."}]},
        ]

    def create_side_jobs(self):
        return [
            {"name": "SIDE JOB: MARKET DELIVERY", "description": "Deliver goods to the market district.",
             "reward": 180, "side_job": True, "stages": [
                 {"x": 3600, "y": 3000, "label": "MARKET DROP", "text": "Deliver the market package."}]},
            {"name": "SIDE JOB: AIRPORT TAXI", "description": "Take a traveller to the airport.",
             "reward": 260, "side_job": True, "stages": [
                 {"x": 850, "y": 720, "label": "AIRPORT DROP", "text": "Drive your taxi to the airport.", "car": True}]},
            {"name": "SIDE JOB: BEACH VISIT", "description": "Guide a visitor to the coast.",
             "reward": 210, "side_job": True, "stages": [
                 {"x": 3800, "y": 4210, "label": "BEACH TOUR", "text": "Visit NOVA Beach with your guest."}]},
            {"name": "SIDE JOB: CITY TOUR", "description": "Show a visitor the central fountain.",
             "reward": 190, "side_job": True, "stages": [
                 {"x": 2700, "y": 2700, "label": "FOUNTAIN TOUR", "text": "Meet your visitor at the city fountain."}]},
        ]

    def current_vehicle(self):
        for car in self.vehicles:
            if car["uid"] == self.current_vehicle_uid:
                return car
        return None

    def active_position(self):
        car = self.current_vehicle() if self.in_car else None
        return (car["x"], car["y"]) if car else (self.player_x, self.player_y)

    # ------------------------------- Input ------------------------------
    def key_down(self, event):
        key = event.keysym.lower()
        ctrl = bool(event.state & 0x4)
        if ctrl and key == "s":
            self.save_game()
            return "break"
        if self.mode == "game":
            if key not in self.keys:
                if key == "e": self.toggle_car()
                elif key == "f": self.interact()
                elif key == "c": self.open_dealership()
                elif key == "r": self.refuel()
                elif key == "g": self.repair_car()
                elif key == "h": self.house_action()
                elif key == "o": self.change_outfit()
                elif key == "p": self.mode = "pause"
                elif key == "f5": self.save_game()
            self.keys.add(key)
        elif self.mode == "dealership":
            if key in ("1", "2", "3", "4"):
                self.buy_vehicle(int(key)-1)
            elif key == "escape":
                self.mode = "game"
        elif key in ("return", "space"):
            if self.mode == "menu":
                self.mode = "game"
                self.show_message("Welcome back to NOVA. Explore the city!")
            elif self.mode == "pause": self.mode = "game"
            elif self.mode == "settings": self.mode = self.previous_mode
        self.keys.add(key)

    def key_up(self, event):
        self.keys.discard(event.keysym.lower())

    def handle_escape(self, _event=None):
        self.keys.clear()
        if self.mode == "game": self.mode = "pause"
        elif self.mode == "dealership": self.mode = "game"
        elif self.mode == "settings": self.mode = self.previous_mode
        elif self.mode == "pause": self.mode = "game"
        else: self.on_close()
        return "break"

    def toggle_fullscreen(self, _event=None):
        self.fullscreen = not self.fullscreen
        self.root.attributes("-fullscreen", self.fullscreen)
        return "break"

    def register_button(self, label, action, x1, y1, x2, y2):
        self.ui_buttons.append((label, action, x1, y1, x2, y2))
        active = self.hovered_button == action
        fill = "#2198bd" if active else "#17617f"
        outline = "#a2efff" if active else "#3c9cba"
        self.canvas.create_rectangle(x1, y1, x2, y2, fill=fill, outline=outline, width=2)
        self.canvas.create_text((x1+x2)/2, (y1+y2)/2, text=label,
                                fill="#ffffff", font=("Arial", 12, "bold"))

    def handle_motion(self, event):
        old = self.hovered_button
        self.hovered_button = None
        for _label, action, x1, y1, x2, y2 in self.ui_buttons:
            if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                self.hovered_button = action
                break
        if old != self.hovered_button:
            self.draw()

    def handle_click(self, event):
        self.canvas.focus_set()
        for _label, action, x1, y1, x2, y2 in reversed(self.ui_buttons):
            if x1 <= event.x <= x2 and y1 <= event.y <= y2:
                self.activate_button(action)
                return

    def activate_button(self, action):
        self.keys.clear()
        if action == "play":
            self.start_new_game()
            self.mode = "game"
            self.show_message("Welcome to NOVA. Find Ravi for missions!")
        elif action == "load": self.load_game()
        elif action == "settings":
            self.previous_mode = self.mode
            self.mode = "settings"
        elif action == "resume": self.mode = "game"
        elif action == "save": self.save_game()
        elif action == "main_menu": self.mode = "menu"
        elif action == "fullscreen": self.toggle_fullscreen()
        elif action == "hud": self.show_hud = not self.show_hud
        elif action == "minimap": self.show_minimap = not self.show_minimap
        elif action == "back": self.mode = self.previous_mode
        elif action.startswith("buy_"):
            self.buy_vehicle(int(action.split("_")[1]))
        elif action == "dealer_back": self.mode = "game"
        elif action == "quit": self.on_close()

    # -------------------------- Interactions ----------------------------
    def show_message(self, text, seconds=3.0):
        self.message = text
        self.message_until = time.monotonic() + seconds

    def nearest_npc(self, max_distance=95):
        px, py = self.active_position()
        best, nearest = max_distance, None
        for npc in self.npcs:
            d = distance(px, py, npc["x"], npc["y"])
            if d < best:
                best, nearest = d, npc
        return nearest

    def nearest_facility(self, kinds=None, max_distance=155):
        px, py = self.active_position()
        options = []
        for kind, (x, y) in self.facilities.items():
            if kinds and kind not in kinds:
                continue
            d = distance(px, py, x, y)
            if d < max_distance:
                options.append((d, kind, x, y))
        return min(options) if options else None

    def interact(self):
        npc = self.nearest_npc(100)
        if npc:
            if npc["role"] == "guide":
                self.start_next_mission()
            else:
                lines = ["Welcome to NOVA!", "The beach is beautiful at sunset.",
                         "You can buy cars at the dealership.", "Remember to keep your fuel tank full.",
                         "The airport is in the north-west district.", "The central fountain is a nice place to rest."]
                self.show_message(f"{npc['name']}: {random.choice(lines)}")
            return
        facility = self.nearest_facility(max_distance=150)
        if facility:
            kind = facility[1]
            hints = {"DEALER": "Press C to browse and buy vehicles.",
                     "FUEL": "Press R to refill your fuel tank.",
                     "GARAGE": "Press G to repair your vehicle.",
                     "CLOTHES": "Press O to change your outfit.",
                     "HOME": "Press H to buy or visit this home.",
                     "HOME_0": "Press H to buy or visit this home.",
                     "HOME_1": "Press H to buy or visit this home.",
                     "HOME_2": "Press H to buy or visit this home.",
                     "AIRPORT": "Welcome to NOVA International Airport!",
                     "BEACH": "Enjoy NOVA beach!", "FOUNTAIN": "The city fountain is sparkling."}
            self.show_message(hints.get(kind, "Enjoy exploring NOVA!"))
        else:
            self.show_message("Find a person or a service building to interact.")

    def start_next_mission(self):
        if self.active_mission is not None:
            self.show_message("Finish your active mission first. Follow the gold marker.")
            return
        if self.missions_completed < len(self.mission_definitions):
            self.active_mission = dict(self.mission_definitions[self.missions_completed])
            self.active_mission["side_job"] = False
        else:
            template = random.choice(self.side_job_templates)
            self.active_mission = {**template, "stages": [dict(stage) for stage in template["stages"]]}
        self.mission_stage = 0
        self.show_message(f"NEW JOB: {self.active_mission['name']} — follow the gold marker!", 4)

    def update_mission(self):
        if not self.active_mission:
            return
        stage = self.active_mission["stages"][self.mission_stage]
        if stage.get("car") and not self.in_car:
            return
        px, py = self.active_position()
        if distance(px, py, stage["x"], stage["y"]) <= 78:
            # The fuel-check objective requires an actual refuel rather than just visiting.
            if self.active_mission["name"] == "FUEL CHECK" and self.current_vehicle() and self.current_vehicle()["fuel"] < 99:
                self.show_message("Press R at the fuel station to complete this objective.")
                return
            self.mission_stage += 1
            if self.mission_stage >= len(self.active_mission["stages"]):
                mission = self.active_mission
                self.money += mission["reward"]
                if mission.get("side_job"):
                    self.side_jobs_completed += 1
                else:
                    self.missions_completed += 1
                self.active_mission = None
                self.mission_stage = 0
                self.show_message(f"JOB COMPLETE: {mission['name']}  +${mission['reward']}", 4)
            else:
                self.show_message("Objective updated: " + self.active_mission["stages"][self.mission_stage]["text"], 3)

    def toggle_car(self):
        if not self.in_car:
            nearest = min(self.vehicles, key=lambda v: distance(self.player_x, self.player_y, v["x"], v["y"]))
            if distance(self.player_x, self.player_y, nearest["x"], nearest["y"]) > 95:
                self.show_message("Walk close to one of your parked cars, then press E.")
                return
            self.in_car = True
            self.current_vehicle_uid = nearest["uid"]
            nearest["speed"] = 0
            self.entry_anim = .45
            self.show_message(f"Entered {nearest['model']}. W/S drive, A/D steer.")
        else:
            car = self.current_vehicle()
            if not car:
                self.in_car = False
                return
            side_x, side_y = math.cos(car["angle"]), math.sin(car["angle"])
            candidates = [(car["x"]+side_x*58, car["y"]+side_y*58),
                          (car["x"]-side_x*58, car["y"]-side_y*58)]
            for ex, ey in candidates:
                if not any(circle_hits_rect(ex, ey, 13, ob) for ob in self.obstacles):
                    self.player_x, self.player_y = ex, ey
                    self.player_angle = car["angle"]
                    self.in_car = False
                    car["speed"] = 0
                    self.current_vehicle_uid = None
                    self.exit_anim = .7
                    self.show_message("You left the car. Hold SHIFT to run!")
                    return
            self.show_message("There is no safe space to exit here.")

    def open_dealership(self):
        point = self.nearest_facility({"DEALER"}, 190)
        if not point:
            self.show_message("Visit the car dealership and press C to buy a new vehicle.")
            return
        self.mode = "dealership"

    def buy_vehicle(self, catalog_index):
        if catalog_index < 1 or catalog_index >= len(VEHICLE_CATALOG):
            self.show_message("This vehicle is not available.")
            return
        model = VEHICLE_CATALOG[catalog_index]
        if self.money < model["price"]:
            self.show_message(f"Not enough money. {model['name']} costs ${model['price']}.")
            return
        self.money -= model["price"]
        x, y = self.facilities["DEALER"]
        car = self.new_vehicle(catalog_index, x+110+(catalog_index%2)*52, y+95+(catalog_index//2)*48)
        car["uid"] = self.next_vehicle_uid
        self.next_vehicle_uid += 1
        self.vehicles.append(car)
        self.show_message(f"Purchased {model['name']}! It is parked outside the dealership.", 4)
        self.mode = "game"

    def refuel(self):
        point = self.nearest_facility({"FUEL"}, 175)
        if not point:
            self.show_message("Drive to a fuel station to refuel. Look for the FUEL sign.")
            return
        car = self.current_vehicle() if self.in_car else min(self.vehicles, key=lambda v: distance(self.player_x, self.player_y, v["x"], v["y"]))
        if distance(car["x"], car["y"], point[2], point[3]) > 190:
            self.show_message("Park your car closer to the fuel pumps.")
            return
        missing = 100 - car["fuel"]
        cost = int(math.ceil(missing * 1.2))
        if missing < 1:
            self.show_message("Your tank is already full.")
        elif self.money < cost:
            affordable = self.money / 1.2
            car["fuel"] = min(100, car["fuel"] + affordable)
            self.money = 0
            self.show_message("Partial refuel: you spent all your cash.")
        else:
            car["fuel"] = 100
            self.money -= cost
            self.show_message(f"Fuel tank full! Paid ${cost}.")

    def repair_car(self):
        point = self.nearest_facility({"GARAGE"}, 180)
        if not point:
            self.show_message("Visit the garage and press G to repair a vehicle.")
            return
        car = self.current_vehicle() if self.in_car else min(self.vehicles, key=lambda v: distance(self.player_x, self.player_y, v["x"], v["y"]))
        if distance(car["x"], car["y"], point[2], point[3]) > 205:
            self.show_message("Park your vehicle closer to the garage door.")
            return
        cost = int(math.ceil(car["damage"] * 2.2))
        if car["damage"] < 1:
            self.show_message("Your vehicle is already in excellent condition.")
        elif self.money < cost:
            self.show_message(f"Repair costs ${cost}. You need more money.")
        else:
            self.money -= cost
            car["damage"] = 0
            self.show_message(f"Vehicle repaired! Paid ${cost}.")

    def house_action(self):
        point = self.nearest_facility({"HOME", "HOME_0", "HOME_1", "HOME_2"}, 180)
        if not point:
            self.show_message("Visit a house with a HOME sign and press H.")
            return
        if not self.owned_house:
            price = 1200
            if self.money < price:
                self.show_message(f"This home costs ${price}. Keep earning money from missions.")
                return
            self.money -= price
            self.owned_house = True
            self.house_position = (point[2], point[3])
            self.show_message("Congratulations! You own a NOVA home. Press H here to rest.", 4)
        elif distance(point[2], point[3], self.house_position[0], self.house_position[1]) < 80:
            self.health = 100
            self.game_minutes = 8*60
            self.show_message("Good morning! You rested at home. Health restored.")
        else:
            self.show_message("You already own a home. Visit your own house to rest.")

    def change_outfit(self):
        point = self.nearest_facility({"CLOTHES"}, 180)
        if not point:
            self.show_message("Visit the clothing shop and press O to change outfits.")
            return
        self.outfit_index = (self.outfit_index + 1) % len(OUTFITS)
        self.show_message(f"New outfit: {OUTFITS[self.outfit_index]['name']}!")

    def start_new_game(self):
        self.keys.clear()
        self.player_x, self.player_y = WORLD_W/2, WORLD_H/2+42
        self.player_angle = 0.0
        self.walk_phase = 0.0
        self.in_car = False
        self.current_vehicle_uid = None
        self.next_vehicle_uid = 1
        self.vehicles = [self.new_vehicle(0, self.player_x+70, self.player_y-42)]
        self.vehicles[0]["uid"] = 1
        self.next_vehicle_uid = 2
        self.npcs = self.create_npcs()
        self.traffic = self.create_traffic()
        self.money = 500
        self.missions_completed = 0
        self.side_jobs_completed = 0
        self.active_mission = None
        self.mission_stage = 0
        self.owned_house = False
        self.house_position = self.facilities["HOME_0"]
        self.health = 100
        self.player_hit_cooldown = 0.0
        self.exit_anim = self.entry_anim = 0.0
        self.world_time = 0.0
        self.game_minutes = 8*60
        self.weather = "Clear"
        self.weather_timer = 170.0
        self.outfit_index = 0
        self.camera_x = self.camera_y = 0.0
        self.last_autosave = time.monotonic()

    # ------------------------------ Saving ------------------------------
    def save_game(self):
        data = {
            "version": 2, "player": [self.player_x, self.player_y], "money": self.money,
            "vehicles": self.vehicles, "next_vehicle_uid": self.next_vehicle_uid,
            "current_vehicle_uid": self.current_vehicle_uid, "in_car": self.in_car,
            "missions_completed": self.missions_completed,
            "side_jobs_completed": self.side_jobs_completed,
            "active_mission_name": self.active_mission["name"] if self.active_mission else None,
            "active_mission_side_job": bool(self.active_mission and self.active_mission.get("side_job")),
            "mission_stage": self.mission_stage, "owned_house": self.owned_house,
            "house_position": list(self.house_position), "health": self.health,
            "game_minutes": self.game_minutes, "weather": self.weather,
            "outfit_index": self.outfit_index,
        }
        temp_path = SAVE_PATH.with_suffix(".tmp")
        try:
            temp_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
            temp_path.replace(SAVE_PATH)
            self.load_status = f"Saved at {time.strftime('%H:%M:%S')}"
            self.show_message("Game saved successfully.")
        except (OSError, TypeError, ValueError) as exc:
            self.show_message(f"Could not save game: {exc}", 5)

    def load_game(self):
        if not SAVE_PATH.exists():
            self.show_message("No save file found yet. Start playing and press CTRL+S to save.", 5)
            return
        try:
            data = json.loads(SAVE_PATH.read_text(encoding="utf-8"))
            player = data.get("player", [WORLD_W/2, WORLD_H/2+42])
            self.player_x = clamp(float(player[0]), 20, WORLD_W-20)
            self.player_y = clamp(float(player[1]), 20, WORLD_H-20)
            self.money = max(0, int(data.get("money", 500)))
            loaded_vehicles = data.get("vehicles", [])
            safe_vehicles = []
            for raw in loaded_vehicles:
                idx = int(raw.get("catalog", 0))
                if not 0 <= idx < len(VEHICLE_CATALOG):
                    continue
                model = VEHICLE_CATALOG[idx]
                safe_vehicles.append({
                    "uid": int(raw.get("uid", len(safe_vehicles)+1)), "model": model["name"],
                    "catalog": idx, "x": clamp(float(raw.get("x", self.player_x)), 10, WORLD_W-10),
                    "y": clamp(float(raw.get("y", self.player_y)), 10, WORLD_H-10),
                    "angle": float(raw.get("angle", 0)), "speed": 0.0,
                    "color": model["color"], "max_speed": model["max_speed"],
                    "handling": model["handling"], "fuel": clamp(float(raw.get("fuel", 100)), 0, 100),
                    "damage": clamp(float(raw.get("damage", 0)), 0, 100), "collision_cooldown": 0.0, "obstacle_collision_cooldown": 0.0})
            self.vehicles = safe_vehicles or [self.new_vehicle(0, self.player_x+70, self.player_y)]
            self.next_vehicle_uid = max(int(data.get("next_vehicle_uid", 1)), max(v["uid"] for v in self.vehicles)+1)
            self.current_vehicle_uid = data.get("current_vehicle_uid")
            self.in_car = bool(data.get("in_car", False)) and self.current_vehicle() is not None
            if self.in_car:
                car = self.current_vehicle()
                self.player_x, self.player_y = car["x"], car["y"]
            else:
                self.current_vehicle_uid = None
            self.missions_completed = clamp(int(data.get("missions_completed", 0)), 0, len(self.mission_definitions))
            self.side_jobs_completed = max(0, int(data.get("side_jobs_completed", 0)))
            active_name = data.get("active_mission_name")
            active_is_side = bool(data.get("active_mission_side_job", False))
            candidates = self.side_job_templates if active_is_side else self.mission_definitions
            self.active_mission = next((dict(m) for m in candidates if m["name"] == active_name), None)
            if self.active_mission:
                self.active_mission["stages"] = [dict(stage) for stage in self.active_mission["stages"]]
                self.active_mission["side_job"] = active_is_side
                self.mission_stage = clamp(int(data.get("mission_stage", 0)), 0,
                                           len(self.active_mission["stages"])-1)
            else:
                self.mission_stage = 0
            self.owned_house = bool(data.get("owned_house", False))
            hp = data.get("house_position", self.facilities["HOME_0"])
            self.house_position = (float(hp[0]), float(hp[1]))
            self.health = clamp(int(data.get("health", 100)), 0, 100)
            self.game_minutes = float(data.get("game_minutes", 8*60)) % (24*60)
            self.weather = data.get("weather", "Clear") if data.get("weather") in ("Clear", "Rain", "Storm") else "Clear"
            self.outfit_index = clamp(int(data.get("outfit_index", 0)), 0, len(OUTFITS)-1)
            self.mode = "game"
            self.show_message("Saved game loaded. Welcome back!", 4)
        except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
            self.show_message(f"Save file could not be loaded: {exc}", 6)

    def on_close(self):
        try:
            self.save_game_silent()
        finally:
            self.running = False
            try:
                self.root.destroy()
            except tk.TclError:
                pass

    def save_game_silent(self):
        # Same information as save_game, but don't replace the user's final message.
        data = {"version": 2, "player": [self.player_x, self.player_y], "money": self.money,
                "vehicles": self.vehicles, "next_vehicle_uid": self.next_vehicle_uid,
                "current_vehicle_uid": self.current_vehicle_uid, "in_car": self.in_car,
                "missions_completed": self.missions_completed,
                "side_jobs_completed": self.side_jobs_completed,
                "active_mission_name": self.active_mission["name"] if self.active_mission else None,
                "active_mission_side_job": bool(self.active_mission and self.active_mission.get("side_job")),
                "mission_stage": self.mission_stage, "owned_house": self.owned_house,
                "house_position": list(self.house_position), "health": self.health,
                "game_minutes": self.game_minutes, "weather": self.weather,
                "outfit_index": self.outfit_index}
        try:
            temp_path = SAVE_PATH.with_suffix(".tmp")
            temp_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
            temp_path.replace(SAVE_PATH)
        except (OSError, TypeError, ValueError):
            pass

    # ------------------------------ Updates -----------------------------
    def pressed(self, *names):
        return any(name in self.keys for name in names)

    def choose_npc_destination(self, npc):
        for _ in range(45):
            tx = clamp(npc["home_x"] + random.uniform(-145, 145), 25, WORLD_W-25)
            ty = clamp(npc["home_y"] + random.uniform(-145, 145), 25, WORLD_H-25)
            if not any(circle_hits_rect(tx, ty, 10, ob) for ob in self.obstacles):
                npc["target_x"], npc["target_y"] = tx, ty
                return
        npc["target_x"], npc["target_y"] = npc["x"], npc["y"]

    def update_npcs(self, dt):
        for npc in self.npcs:
            if npc["role"] == "guide":
                continue
            npc["wait"] = max(0, npc.get("wait", 0)-dt)
            dx, dy = npc["target_x"]-npc["x"], npc["target_y"]-npc["y"]
            gap = math.hypot(dx, dy)
            if gap < 7:
                npc["wait"] = random.uniform(.6, 2.3)
                self.choose_npc_destination(npc)
            elif npc["wait"] <= 0 and gap > 0:
                step = min(gap, npc["speed"]*dt)
                nx, ny = npc["x"]+dx/gap*step, npc["y"]+dy/gap*step
                if not any(circle_hits_rect(nx, ny, 9, ob) for ob in self.obstacles):
                    npc["x"], npc["y"] = nx, ny
                    npc["angle"] = math.atan2(dx, -dy)
                    npc["phase"] += dt*8
                else:
                    npc["wait"] = 0
                    self.choose_npc_destination(npc)

    def traffic_light_is_red(self, x, y, dx, dy):
        # Each junction alternates priority directions in a simple timed cycle.
        phase = self.world_time % 12.0
        vertical_green = phase < 6.0
        return vertical_green if dx != 0 else not vertical_green

    def update_traffic(self, dt):
        for car in self.traffic:
            car["wait"] = max(0, car["wait"]-dt)
            # Stop briefly when the signal ahead is red.
            if car["wait"] <= 0:
                if car["dx"]:
                    next_junction = (math.floor(car["x"]/ROAD_GAP)+1 if car["dx"] > 0 else math.ceil(car["x"]/ROAD_GAP)-1)*ROAD_GAP
                    gap = (next_junction-car["x"])*car["dx"]
                    if 0 < gap < 62 and self.traffic_light_is_red(next_junction, car["y"], car["dx"], car["dy"]):
                        car["wait"] = .45
                        continue
                else:
                    next_junction = (math.floor(car["y"]/ROAD_GAP)+1 if car["dy"] > 0 else math.ceil(car["y"]/ROAD_GAP)-1)*ROAD_GAP
                    gap = (next_junction-car["y"])*car["dy"]
                    if 0 < gap < 62 and self.traffic_light_is_red(car["x"], next_junction, car["dx"], car["dy"]):
                        car["wait"] = .45
                        continue
                car["x"] += car["dx"]*car["speed"]*dt
                car["y"] += car["dy"]*car["speed"]*dt
                if car["x"] < 20: car["x"] = WORLD_W-20
                if car["x"] > WORLD_W-20: car["x"] = 20
                if car["y"] < 20: car["y"] = WORLD_H-20
                if car["y"] > WORLD_H-20: car["y"] = 20

        player_car = self.current_vehicle() if self.in_car else None
        if player_car:
            player_car["collision_cooldown"] = max(0.0, player_car.get("collision_cooldown", 0.0)-dt)
            for traffic in self.traffic:
                if distance(player_car["x"], player_car["y"], traffic["x"], traffic["y"]) < 34 and player_car["collision_cooldown"] <= 0:
                    player_car["damage"] = clamp(player_car["damage"]+18, 0, 100)
                    player_car["speed"] *= -.28
                    player_car["collision_cooldown"] = 1.0
                    self.show_message("Traffic collision! Your car is damaged. Visit the garage.", 2)
        else:
            self.player_hit_cooldown = max(0.0, self.player_hit_cooldown-dt)
            if self.player_hit_cooldown <= 0:
                for traffic in self.traffic:
                    if distance(self.player_x, self.player_y, traffic["x"], traffic["y"]) < 24:
                        self.health = max(0, self.health-10)
                        self.player_hit_cooldown = 1.5
                        self.show_message("Watch the traffic! You were bumped by a car.", 2)
                        if self.health <= 0:
                            self.player_x, self.player_y = (self.house_position if self.owned_house else (WORLD_W/2, WORLD_H/2+42))
                            self.health = 100
                            self.show_message("You recovered at home. Be careful near traffic!", 3)
                        break

    def update(self, dt):
        self.world_time += dt
        self.game_minutes = (self.game_minutes + dt*0.5) % (24*60)
        self.weather_timer -= dt
        if self.weather_timer <= 0:
            self.weather = random.choices(["Clear", "Rain", "Storm"], [6, 3, 1])[0]
            self.weather_timer = random.uniform(150, 260)
            if self.weather != "Clear":
                self.show_message(f"Weather update: {self.weather.lower()} weather in NOVA.", 3)
        if self.exit_anim > 0: self.exit_anim = max(0, self.exit_anim-dt)
        if self.entry_anim > 0: self.entry_anim = max(0, self.entry_anim-dt)
        self.update_npcs(dt)
        self.update_traffic(dt)

        if self.in_car:
            car = self.current_vehicle()
            if not car:
                self.in_car = False
            else:
                model = VEHICLE_CATALOG[car["catalog"]]
                max_speed = car["max_speed"]*(1.0-car["damage"]*.004)
                if car["fuel"] <= 0.2:
                    # Emergency limp mode lets an empty car crawl to a fuel station.
                    max_speed = min(max_speed, 60)
                if self.pressed("w", "up"):
                    car["speed"] += 360*dt
                elif self.pressed("s", "down"):
                    car["speed"] -= 270*dt
                else:
                    car["speed"] *= max(0, 1-1.5*dt)
                if self.pressed("space"):
                    car["speed"] *= max(0, 1-8*dt)
                car["speed"] = clamp(car["speed"], -max_speed*.42, max_speed)
                steer = int(self.pressed("d", "right"))-int(self.pressed("a", "left"))
                if steer and abs(car["speed"]) > 4:
                    reverse = 1 if car["speed"] >= 0 else -1
                    car["angle"] += steer*math.radians(112)*dt*reverse*model["handling"]*min(1, abs(car["speed"])/90)
                forward_x, forward_y = math.sin(car["angle"]), -math.cos(car["angle"])
                nx = clamp(car["x"]+forward_x*car["speed"]*dt, 28, WORLD_W-28)
                ny = clamp(car["y"]+forward_y*car["speed"]*dt, 28, WORLD_H-28)
                car["obstacle_collision_cooldown"] = max(0.0, car.get("obstacle_collision_cooldown", 0.0)-dt)
                if any(circle_hits_rect(nx, ny, 24, ob) for ob in self.obstacles):
                    if car["obstacle_collision_cooldown"] <= 0:
                        car["damage"] = clamp(car["damage"]+min(16, abs(car["speed"])*.035), 0, 100)
                        car["obstacle_collision_cooldown"] = .65
                        self.show_message("Crash! Vehicle damage increased. Use G at the garage to repair.", 2)
                    car["speed"] *= -.18
                else:
                    car["x"], car["y"] = nx, ny
                if abs(car["speed"]) > 5:
                    car["fuel"] = max(0, car["fuel"]-dt*(.18+abs(car["speed"])/max(1, car["max_speed"])*.3))
                self.player_x, self.player_y = car["x"], car["y"]
        else:
            dx = int(self.pressed("d", "right"))-int(self.pressed("a", "left"))
            dy = int(self.pressed("s", "down"))-int(self.pressed("w", "up"))
            if dx or dy:
                length = math.hypot(dx, dy)
                dx, dy = dx/length, dy/length
                speed = 310 if self.pressed("shift_l", "shift_r") else 185
                self.player_angle = math.atan2(dx, -dy)
                nx = clamp(self.player_x+dx*speed*dt, 14, WORLD_W-14)
                if not any(circle_hits_rect(nx, self.player_y, 10, ob) for ob in self.obstacles):
                    self.player_x = nx
                ny = clamp(self.player_y+dy*speed*dt, 14, WORLD_H-14)
                if not any(circle_hits_rect(self.player_x, ny, 10, ob) for ob in self.obstacles):
                    self.player_y = ny
                self.walk_phase += dt*(13 if self.pressed("shift_l", "shift_r") else 9)

        self.update_mission()
        focus_x, focus_y = self.active_position()
        view_w, view_h = max(1, self.canvas.winfo_width()), max(1, self.canvas.winfo_height())
        tx = clamp(focus_x-view_w/2, 0, WORLD_W-view_w)
        ty = clamp(focus_y-view_h/2, 0, WORLD_H-view_h)
        blend = min(1, dt*7.5)
        self.camera_x += (tx-self.camera_x)*blend
        self.camera_y += (ty-self.camera_y)*blend
        if time.monotonic()-self.last_autosave > 120:
            self.save_game_silent()
            self.last_autosave = time.monotonic()

    # ------------------------------- Drawing ----------------------------
    def screen(self, x, y):
        return x-self.camera_x, y-self.camera_y

    def draw_roads(self, w, h):
        c = self.canvas
        half = ROAD_W/2
        first_x = max(0, int((self.camera_x-ROAD_GAP)//ROAD_GAP))
        last_x = min(WORLD_W//ROAD_GAP, int((self.camera_x+w+ROAD_GAP)//ROAD_GAP)+1)
        first_y = max(0, int((self.camera_y-ROAD_GAP)//ROAD_GAP))
        last_y = min(WORLD_H//ROAD_GAP, int((self.camera_y+h+ROAD_GAP)//ROAD_GAP)+1)
        for i in range(first_x, last_x+1):
            sx = i*ROAD_GAP-self.camera_x
            c.create_rectangle(sx-half-8, 0, sx+half+8, h, fill=SIDEWALK, outline="")
            c.create_rectangle(sx-half, 0, sx+half, h, fill=ROAD, outline="")
            c.create_line(sx, 0, sx, h, fill=ROAD_LINE, width=2, dash=(18, 20))
        for i in range(first_y, last_y+1):
            sy = i*ROAD_GAP-self.camera_y
            c.create_rectangle(0, sy-half-8, w, sy+half+8, fill=SIDEWALK, outline="")
            c.create_rectangle(0, sy-half, w, sy+half, fill=ROAD, outline="")
            c.create_line(0, sy, w, sy, fill=ROAD_LINE, width=2, dash=(18, 20))

    def draw_landmarks(self, w, h):
        c = self.canvas
        # Airport: terminal, apron, runway, taxiway and a parked aircraft.
        ax, ay = self.screen(180, 180)
        c.create_rectangle(ax, ay, ax+1120, ay+900, fill="#78916a", outline="")
        c.create_rectangle(ax+150, ay+190, ax+1040, ay+390, fill="#353d45", outline="#d0d0bd", width=3)
        c.create_line(ax+170, ay+290, ax+1020, ay+290, fill="#eeeece", width=3, dash=(26, 22))
        c.create_rectangle(ax+460, ay+500, ax+830, ay+690, fill="#b6b8b4", outline="#545f64", width=3)
        c.create_rectangle(ax+500, ay+535, ax+790, ay+570, fill="#568b9c", outline="")
        c.create_text(ax+645, ay+515, text="NOVA AIRPORT", fill="#18313d", font=("Arial", 15, "bold"))
        c.create_polygon(ax+300, ay+260, ax+390, ay+245, ax+500, ay+270, ax+390, ay+285,
                         fill="#e7e8e1", outline="#354b58", width=2)
        c.create_line(ax+392, ay+250, ax+392, ay+280, fill="#354b58", width=3)

        # Beach along the south-east coast: sand, blue sea, foam and palms.
        bx, by = self.screen(3650, 3540)
        c.create_rectangle(bx, by, bx+1150, by+1260, fill="#d8c184", outline="")
        c.create_rectangle(bx+250, by+150, bx+1150, by+1260, fill="#398cb7", outline="")
        for i in range(10):
            yy = by+190+i*100
            c.create_line(bx+265, yy, bx+1135, yy+12, fill="#a9d9dc", width=3, dash=(18, 22))
        c.create_text(bx+170, by+240, text="NOVA BEACH", fill="#554834", font=("Arial", 17, "bold"))
        for px, py in ((bx+90, by+420), (bx+130, by+760), (bx+180, by+980)):
            c.create_line(px, py+25, px+15, py-25, fill="#725337", width=7)
            for a in (-1.2, -.4, .5, 1.3):
                c.create_line(px+15, py-25, px+15+math.cos(a)*45, py-25+math.sin(a)*25,
                              fill="#3b7847", width=6, capstyle=tk.ROUND)

        # Central public garden with a circular fountain.
        fx, fy = self.screen(2480, 2480)
        c.create_rectangle(fx, fy, fx+440, fy+440, fill="#78a76a", outline="#477a50", width=3)
        c.create_rectangle(fx+30, fy+30, fx+410, fy+410, outline="#b8d19b", width=3)
        c.create_oval(fx+145, fy+145, fx+295, fy+295, fill="#7b9d9b", outline="#e1e6d1", width=4)
        c.create_oval(fx+175, fy+175, fx+265, fy+265, fill="#4ba4c4", outline="#d7e8e5", width=3)
        c.create_line(fx+220, fy+210, fx+220, fy+140, fill="#b9edff", width=5)
        c.create_text(fx+220, fy+330, text="CITY FOUNTAIN", fill="#f7f5df", font=("Arial", 11, "bold"))
        for tx, ty in ((fx+65, fy+80), (fx+365, fy+80), (fx+65, fy+360), (fx+365, fy+360)):
            c.create_oval(tx-20, ty-20, tx+20, ty+20, fill="#347b43", outline="#285c35")

    def draw_buildings(self, w, h):
        c = self.canvas
        left, top = self.camera_x-80, self.camera_y-80
        right, bottom = self.camera_x+w+80, self.camera_y+h+80
        for b in self.buildings:
            x, y, bw, bh = b["rect"]
            if x+bw < left or x > right or y+bh < top or y > bottom:
                continue
            sx, sy = self.screen(x, y)
            c.create_rectangle(sx+7, sy+8, sx+bw+7, sy+bh+8, fill="#354c39", outline="")
            c.create_rectangle(sx, sy, sx+bw, sy+bh, fill=b["wall"], outline="#554f48", width=2)
            c.create_rectangle(sx+7, sy+7, sx+bw-7, sy+bh-7, fill=b["roof"], outline="#51483f", width=2)
            c.create_rectangle(sx+16, sy+17, sx+31, sy+34, fill="#91cbd2", outline="#4e6263")
            c.create_rectangle(sx+bw-31, sy+17, sx+bw-16, sy+34, fill="#91cbd2", outline="#4e6263")
            c.create_rectangle(sx+bw/2-8, sy+bh-26, sx+bw/2+8, sy+bh-7, fill="#584538", outline="#302f2b")
            kind = b["kind"]
            if kind not in ("HOME", "PARK"):
                c.create_rectangle(sx+bw*.12, sy+bh*.54, sx+bw*.88, sy+bh*.54+17,
                                   fill=b.get("sign_color", "#c28a36"), outline="#3c4142")
                c.create_text(sx+bw/2, sy+bh*.54+8, text=kind, fill="#ffffff", font=("Arial", 7, "bold"))
            elif kind == "HOME":
                c.create_text(sx+bw/2, sy+12, text="HOME", fill="#fff5df", font=("Arial", 7, "bold"))

        for x, y, r, color in self.trees:
            if left < x < right and top < y < bottom:
                sx, sy = self.screen(x, y)
                c.create_oval(sx-r+3, sy-r+7, sx+r+3, sy+r+7, fill="#3d5939", outline="")
                c.create_oval(sx-r, sy-r, sx+r, sy+r, fill=color, outline="#285c35", width=2)
                c.create_oval(sx-r*.45, sy-r*.55, sx+r*.15, sy+r*.05, fill="#6ba568", outline="")

        # Service and destination labels.
        label_data = [("DEALERSHIP", "DEALER"), ("FUEL", "FUEL"), ("GARAGE", "GARAGE"),
                      ("CLOTHING", "CLOTHES")]
        for label, key in label_data:
            x, y = self.facilities[key]
            sx, sy = self.screen(x, y)
            c.create_text(sx, sy-75, text=label, fill="#fff2a0", font=("Arial", 9, "bold"))
        for i in range(3):
            hx, hy = self.facilities[f"HOME_{i}"]
            sx, sy = self.screen(hx, hy)
            label = "YOUR HOME" if self.owned_house and distance(hx, hy, self.house_position[0], self.house_position[1]) < 80 else "HOUSE FOR SALE"
            if -50 < sx < w+50 and -50 < sy < h+50:
                c.create_text(sx, sy-34, text=label, fill="#a9f0c2" if label == "YOUR HOME" else "#fff0ae",
                              font=("Arial", 8, "bold"))

    def draw_traffic_lights(self, w, h):
        c = self.canvas
        first_x = max(0, int((self.camera_x-ROAD_GAP)//ROAD_GAP))
        last_x = min(WORLD_W//ROAD_GAP, int((self.camera_x+w+ROAD_GAP)//ROAD_GAP)+1)
        first_y = max(0, int((self.camera_y-ROAD_GAP)//ROAD_GAP))
        last_y = min(WORLD_H//ROAD_GAP, int((self.camera_y+h+ROAD_GAP)//ROAD_GAP)+1)
        vertical_green = (self.world_time % 12) < 6
        for ix in range(first_x, last_x+1):
            for iy in range(first_y, last_y+1):
                sx, sy = self.screen(ix*ROAD_GAP-70, iy*ROAD_GAP-70)
                if -20 < sx < w+20 and -20 < sy < h+20:
                    c.create_rectangle(sx-5, sy-17, sx+5, sy+17, fill="#26353b", outline="#111c22")
                    c.create_oval(sx-3, sy-14, sx+3, sy-8,
                                  fill="#e35d4f" if vertical_green else "#52625e", outline="")
                    c.create_oval(sx-3, sy+7, sx+3, sy+13,
                                  fill="#59ca70" if vertical_green else "#e35d4f", outline="")

    def car_points(self, cx, cy, angle, length=36, width=18):
        fx, fy = math.sin(angle), -math.cos(angle)
        rx, ry = math.cos(angle), math.sin(angle)
        pts = []
        for along, across in ((length, -width), (length, width), (-length, width), (-length, -width)):
            pts.extend((cx+fx*along+rx*across, cy+fy*along+ry*across))
        return pts

    def draw_vehicle(self, car, traffic=False):
        sx, sy = self.screen(car["x"], car["y"])
        if sx < -65 or sy < -65 or sx > self.canvas.winfo_width()+65 or sy > self.canvas.winfo_height()+65:
            return
        length = 29 if traffic else 36
        width = 13 if traffic else 18
        pts = self.car_points(sx, sy, car["angle"], length, width)
        color = car["color"]
        self.canvas.create_polygon(pts, fill=color, outline="#18323e", width=2)
        fx, fy = math.sin(car["angle"]), -math.cos(car["angle"])
        rx, ry = math.cos(car["angle"]), math.sin(car["angle"])
        cabin = []
        for along, across in ((length*.45, -width*.65), (length*.45, width*.65),
                              (-length*.35, width*.65), (-length*.35, -width*.65)):
            cabin.extend((sx+fx*along+rx*across, sy+fy*along+ry*across))
        self.canvas.create_polygon(cabin, fill="#9dcbd4", outline="#315260", width=1)
        if not traffic:
            if car["damage"] > 40:
                self.canvas.create_line(sx-7, sy-6, sx+7, sy+7, fill="#333333", width=2)
            if car["fuel"] < 20:
                self.canvas.create_oval(sx-5, sy-5, sx+5, sy+5, outline="#ffc15e", width=2)
            if self.in_car and car["uid"] == self.current_vehicle_uid and self.entry_anim > 0:
                radius = 14 + (0.45-self.entry_anim)*24
                self.canvas.create_oval(sx-radius, sy-radius, sx+radius, sy+radius,
                                        outline="#bceeff", width=2)

    def draw_npcs(self):
        c = self.canvas
        for npc in self.npcs:
            sx, sy = self.screen(npc["x"], npc["y"])
            if sx < -35 or sy < -35 or sx > c.winfo_width()+35 or sy > c.winfo_height()+35:
                continue
            phase = math.sin(npc.get("phase", 0))*4
            c.create_oval(sx-9, sy+6, sx+10, sy+13, fill="#354d38", outline="")
            c.create_line(sx-3, sy+7, sx-5-phase, sy+15, fill="#343e55", width=3)
            c.create_line(sx+3, sy+7, sx+5+phase, sy+15, fill="#343e55", width=3)
            c.create_oval(sx-7, sy-3, sx+7, sy+11, fill=npc["color"], outline="#263d48")
            c.create_line(sx-5, sy+1, sx-10+phase, sy+7, fill=npc["color"], width=3)
            c.create_line(sx+5, sy+1, sx+10-phase, sy+7, fill=npc["color"], width=3)
            c.create_oval(sx-5, sy-14, sx+5, sy-4, fill="#e7b88e", outline="#805c48")
            if npc["role"] == "guide":
                c.create_oval(sx-15, sy-23, sx+15, sy+17, outline="#f5d35e", width=2, dash=(3, 3))
                c.create_text(sx, sy-29, text="RAVI  !", fill="#ffe58a", font=("Arial", 9, "bold"))
            elif distance(self.player_x, self.player_y, npc["x"], npc["y"]) < 120:
                c.create_text(sx, sy-22, text=npc["name"], fill="#ffffff", font=("Arial", 8, "bold"))

    def draw_person(self):
        sx, sy = self.screen(self.player_x, self.player_y)
        c = self.canvas
        outfit = OUTFITS[self.outfit_index]
        phase = math.sin(self.walk_phase)*5 if any(k in self.keys for k in ("w", "a", "s", "d", "up", "down", "left", "right")) else 0
        scale = 1.0 + (self.exit_anim/.7)*.12
        c.create_oval(sx-10, sy+5, sx+11, sy+14, fill="#354d38", outline="")
        c.create_line(sx-3, sy+8, sx-5-phase, sy+19, fill=outfit["pants"], width=4)
        c.create_line(sx+3, sy+8, sx+5+phase, sy+19, fill=outfit["pants"], width=4)
        c.create_oval(sx-8, sy-4, sx+8, sy+12, fill=outfit["shirt"], outline="#1d2d4c")
        fx, fy = math.sin(self.player_angle), -math.cos(self.player_angle)
        c.create_line(sx, sy+2, sx+fx*13, sy+2+fy*13, fill="#fff0c7", width=3)
        c.create_oval(sx-6*scale, sy-16*scale, sx+6*scale, sy-4*scale, fill="#e7b88e", outline="#805c48")
        if self.exit_anim > 0:
            radius = 12 + (0.7-self.exit_anim)*25
            c.create_oval(sx-radius, sy-radius, sx+radius, sy+radius, outline="#c9efff", width=2)

    def draw_mission_marker(self):
        if not self.active_mission: return
        stage = self.active_mission["stages"][self.mission_stage]
        sx, sy = self.screen(stage["x"], stage["y"])
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        if -40 <= sx <= w+40 and -40 <= sy <= h+40:
            pulse = 15+4*math.sin(time.monotonic()*5)
            self.canvas.create_oval(sx-pulse, sy-pulse, sx+pulse, sy+pulse, outline="#ffdf68", width=3)
            self.canvas.create_oval(sx-6, sy-6, sx+6, sy+6, fill="#ffdf68", outline="#fff4b8", width=2)
            self.canvas.create_text(sx, sy-28, text=stage["label"], fill="#fff1a5", font=("Arial", 10, "bold"))

    def clock_text(self):
        total = int(self.game_minutes) % (24*60)
        return f"{total//60:02d}:{total%60:02d}"

    def draw_weather_overlay(self, w, h):
        hour = self.game_minutes/60
        # Darkness rises after sunset and fades after sunrise.
        if hour >= 19 or hour < 5.5:
            strength = .52 if hour >= 20 or hour < 4.5 else .32
            self.canvas.create_rectangle(0, 0, w, h, fill="#102037", stipple="gray50", outline="")
        elif hour >= 17.5 or hour < 7:
            self.canvas.create_rectangle(0, 0, w, h, fill="#7d5c4a", stipple="gray75", outline="")
        if self.weather in ("Rain", "Storm"):
            count = 55 if self.weather == "Rain" else 90
            rng = random.Random(int(self.world_time*8))
            for _ in range(count):
                x, y = rng.randint(0, w), rng.randint(0, h)
                c = "#a6c8da" if self.weather == "Rain" else "#83a9bd"
                self.canvas.create_line(x, y, x-5, y+15, fill=c, width=1)
            if self.weather == "Storm" and int(self.world_time*2) % 23 == 0:
                self.canvas.create_rectangle(0, 0, w, h, fill="#e0e8f0", stipple="gray75", outline="")

    def draw_hud(self, w, h):
        if not self.show_hud: return
        c = self.canvas
        c.create_rectangle(14, 14, 400, 151, fill="#142126", outline="#344950", width=2)
        c.create_text(30, 31, anchor="w", text="NOVA  |  THE FREEDOM WORLD", fill="#91d9ff", font=("Arial", 15, "bold"))
        if self.in_car and self.current_vehicle():
            car = self.current_vehicle()
            info = f"{car['model']}   |   {int(abs(car['speed'])/4)} km/h"
            controls = "W/S drive   A/D steer   E exit   R fuel   G repair"
            status = f"FUEL {int(car['fuel'])}%     CONDITION {int(100-car['damage'])}%"
        else:
            info = "Exploring on foot"
            controls = "WASD move   SHIFT run   E car   F talk / mission"
            car = min(self.vehicles, key=lambda v: distance(self.player_x, self.player_y, v["x"], v["y"]))
            status = f"NEAREST CAR: {car['model']}  |  FUEL {int(car['fuel'])}%"
        c.create_text(30, 57, anchor="w", text=info, fill="#ffffff", font=("Arial", 11, "bold"))
        c.create_text(30, 81, anchor="w", text=controls, fill="#d9e6df", font=("Arial", 9))
        c.create_text(30, 104, anchor="w", text=status, fill="#bde8d5", font=("Arial", 9, "bold"))
        c.create_text(30, 128, anchor="w", text=f"CASH ${self.money}    MAIN {self.missions_completed}/{len(self.mission_definitions)}    SIDE {self.side_jobs_completed}    HEALTH {self.health}%",
                      fill="#f4d779", font=("Arial", 9, "bold"))
        area_x, area_y = self.active_position()
        if area_x < 1500 and area_y < 1300:
            area_name = "AIRPORT DISTRICT"
        elif area_x > 3600 and area_y > 3500:
            area_name = "BEACHFRONT"
        elif 1950 < area_x < 3250 and 1950 < area_y < 3250:
            area_name = "DOWNTOWN"
        elif area_x < 1800 or area_y < 1800:
            area_name = "OLD TOWN"
        elif area_x > 3000 and area_y > 2600:
            area_name = "RESIDENTIAL DISTRICT"
        else:
            area_name = "GREEN DISTRICT"
        c.create_text(18, h-18, anchor="sw", text=f"{area_name}  |  {self.clock_text()}  |  {self.weather.upper()}  |  CTRL+S SAVE",
                      fill="#ffffff", font=("Arial", 9, "bold"))
        if self.owned_house:
            c.create_text(18, h-38, anchor="sw", text="HOUSE OWNED", fill="#a9f0c2", font=("Arial", 9, "bold"))
        if self.active_mission:
            stage = self.active_mission["stages"][self.mission_stage]
            c.create_rectangle(14, 160, 400, 252, fill="#17272a", outline="#b18c39", width=2)
            c.create_text(28, 178, anchor="w", text="MISSION  |  "+self.active_mission["name"],
                          fill="#ffdf78", font=("Arial", 10, "bold"))
            c.create_text(28, 204, anchor="w", width=340, text=stage["text"], fill="#ffffff", font=("Arial", 9))
            c.create_text(28, 233, anchor="w", text=f"Reward ${self.active_mission['reward']}  |  Step {self.mission_stage+1}/{len(self.active_mission['stages'])}",
                          fill="#b9d8d3", font=("Arial", 9, "bold"))
        c.create_text(w-18, h-18, anchor="se", text="P / ESC  PAUSE", fill="#ffffff", font=("Arial", 9, "bold"))
        if self.show_minimap:
            mx, my, size = w-174, 16, 150
            c.create_rectangle(mx, my, mx+size, my+size, fill="#152328", outline="#d0d8d1", width=2)
            inner = size-12
            for i in range(WORLD_W//ROAD_GAP+1):
                px = mx+6+i*inner/(WORLD_W/ROAD_GAP)
                c.create_line(px, my+6, px, my+6+inner, fill="#4d555b", width=3)
            for i in range(WORLD_H//ROAD_GAP+1):
                py = my+6+i*inner/(WORLD_H/ROAD_GAP)
                c.create_line(mx+6, py, mx+6+inner, py, fill="#4d555b", width=3)
            px, py = self.active_position()
            dotx, doty = mx+6+px/WORLD_W*inner, my+6+py/WORLD_H*inner
            c.create_oval(dotx-4, doty-4, dotx+4, doty+4, fill="#5bd5ff", outline="")
            for kind in ("AIRPORT", "BEACH", "DEALER", "FUEL", "GARAGE"):
                x, y = self.facilities[kind]
                dx, dy = mx+6+x/WORLD_W*inner, my+6+y/WORLD_H*inner
                c.create_oval(dx-2, dy-2, dx+2, dy+2, fill="#f5d56f", outline="")
            if self.active_mission:
                stage = self.active_mission["stages"][self.mission_stage]
                tx, ty = mx+6+stage["x"]/WORLD_W*inner, my+6+stage["y"]/WORLD_H*inner
                c.create_oval(tx-4, ty-4, tx+4, ty+4, fill="#ffdf68", outline="#ffffff")
        # Action prompt near the player.
        prompt = None
        if not self.in_car and any(distance(self.player_x, self.player_y, v["x"], v["y"]) < 110 for v in self.vehicles):
            prompt = "E  ENTER CAR"
        near = self.nearest_facility({"DEALER", "FUEL", "GARAGE", "CLOTHES", "HOME", "HOME_0", "HOME_1", "HOME_2"}, 175)
        if near:
            actions = {"DEALER": "C  DEALERSHIP", "FUEL": "R  REFUEL", "GARAGE": "G  REPAIR",
                       "CLOTHES": "O  CHANGE OUTFIT", "HOME": "H  HOME", "HOME_0": "H  HOME",
                       "HOME_1": "H  HOME", "HOME_2": "H  HOME"}
            prompt = actions.get(near[1], prompt)
        npc = self.nearest_npc(100)
        if npc:
            prompt = "F  TALK TO RAVI / MISSIONS" if npc["role"] == "guide" else f"F  TALK TO {npc['name']}"
        if prompt:
            c.create_text(w/2, h-78, text=prompt, fill="#ffe58a", font=("Arial", 12, "bold"))
        if time.monotonic() < self.message_until:
            c.create_rectangle(w/2-260, h-62, w/2+260, h-30,
                               fill="#172329", outline="#52666c")
            c.create_text(w/2, h-46, text=self.message, fill="#ffffff", font=("Arial", 10, "bold"))

    def draw_menu_background(self, w, h):
        c = self.canvas
        for i in range(44):
            y1, y2 = int(i*h/44), int((i+1)*h/44)+1
            t = i/43
            r, g, b = int(12+7*t), int(25+24*t), int(43+30*t)
            c.create_rectangle(0, y1, w, y2, fill=f"#{r:02x}{g:02x}{b:02x}", outline="")
        horizon = int(h*.73)
        rng = random.Random(42)
        x = 0
        while x < w:
            bw, bh = rng.randint(34, 82), rng.randint(45, 150)
            c.create_rectangle(x, horizon-bh, x+bw, horizon, fill="#172c3b", outline="#24465a")
            for wy in range(horizon-bh+14, horizon-12, 22):
                for wx in range(x+9, x+bw-5, 17):
                    c.create_rectangle(wx, wy, wx+4, wy+7, fill="#3d7180", outline="")
            x += bw+rng.randint(4, 13)
        c.create_polygon(w*.39, horizon, w*.61, horizon, w*.84, h, w*.16, h, fill="#263746", outline="")
        c.create_line(w*.5, horizon+12, w*.5, h, fill="#e0c77b", width=3, dash=(18, 20))
        c.create_text(w-24, h-18, anchor="se", text="OFFLINE  •  SINGLE PLAYER", fill="#91aebd", font=("Arial", 9, "bold"))

    def draw_menu(self, w, h):
        c = self.canvas
        self.ui_buttons = []
        self.draw_menu_background(w, h)
        c.create_text(w/2, h*.14, text="NOVA", fill="#e9f8ff", font=("Arial", 48, "bold"))
        c.create_text(w/2, h*.22, text="THE FREEDOM WORLD — 2D ULTIMATE", fill="#63d8ff", font=("Arial", 15, "bold"))
        c.create_text(w/2, h*.28, text="A little world. Your own adventure.", fill="#c1d5df", font=("Arial", 12))
        c.create_text(w/2, h*.33, text="CARS  •  NPCs  •  MISSIONS  •  CITY LIFE  •  DAY / NIGHT / RAIN",
                      fill="#f0d37b", font=("Arial", 9, "bold"))
        bw, bh = 290, 46
        x1, x2 = w/2-bw/2, w/2+bw/2
        y = h*.38
        self.register_button("PLAY NEW GAME", "play", x1, y, x2, y+bh)
        y += bh+9
        self.register_button("LOAD SAVED GAME", "load", x1, y, x2, y+bh)
        y += bh+9
        self.register_button("SETTINGS", "settings", x1, y, x2, y+bh)
        y += bh+9
        self.register_button("QUIT GAME", "quit", x1, y, x2, y+bh)
        c.create_text(w/2, h*.91, text="WASD MOVE  •  SHIFT RUN  •  E CAR  •  F TALK / MISSIONS  •  CTRL+S SAVE",
                      fill="#a9c4d1", font=("Arial", 9, "bold"))
        c.create_text(w/2, h*.95, text="Save data: nova_save.json  |  " + ("SAVE FOUND" if SAVE_PATH.exists() else "NO SAVE YET"),
                      fill="#91aebd", font=("Arial", 8))

    def draw_settings(self, w, h):
        c = self.canvas
        self.ui_buttons = []
        self.draw_menu_background(w, h)
        pw, ph = min(600, w-60), min(500, h-50)
        x1, y1 = (w-pw)/2, (h-ph)/2
        c.create_rectangle(x1, y1, x1+pw, y1+ph, fill="#101f2c", outline="#39738c", width=2)
        c.create_text(w/2, y1+42, text="SETTINGS", fill="#e9f8ff", font=("Arial", 26, "bold"))
        c.create_text(w/2, y1+76, text="CUSTOMISE YOUR GAME", fill="#63d8ff", font=("Arial", 10, "bold"))
        bw, bh = 310, 42
        bx1, bx2 = w/2-bw/2, w/2+bw/2
        y = y1+108
        self.register_button("FULLSCREEN: "+("ON" if self.fullscreen else "OFF"), "fullscreen", bx1, y, bx2, y+bh)
        y += 52
        self.register_button("MINI-MAP: "+("ON" if self.show_minimap else "OFF"), "minimap", bx1, y, bx2, y+bh)
        y += 52
        self.register_button("GAME HUD: "+("ON" if self.show_hud else "OFF"), "hud", bx1, y, bx2, y+bh)
        y += 59
        c.create_text(w/2, y, text="CONTROLS", fill="#63d8ff", font=("Arial", 11, "bold"))
        c.create_text(w/2, y+25, text="WASD move / drive   SHIFT run   E enter / exit car   F talk", fill="#d8e5eb", font=("Arial", 9))
        c.create_text(w/2, y+47, text="C buy car   R refuel   G repair   H home   O outfit   CTRL+S save", fill="#d8e5eb", font=("Arial", 9))
        self.register_button("BACK", "back", bx1, y1+ph-52, bx2, y1+ph-10)

    def draw_pause(self, w, h):
        c = self.canvas
        c.create_rectangle(0, 0, w, h, fill="#07111b", stipple="gray50", outline="")
        self.ui_buttons = []
        c.create_text(w/2, h*.22, text="PAUSED", fill="#f0f9ff", font=("Arial", 34, "bold"))
        c.create_text(w/2, h*.29, text="TAKE A BREAK, THEN KEEP EXPLORING", fill="#89cfe3", font=("Arial", 10, "bold"))
        bw, bh = 280, 45
        x1, x2 = w/2-bw/2, w/2+bw/2
        y = h*.35
        for label, action in (("RESUME", "resume"), ("SAVE GAME", "save"), ("SETTINGS", "settings"),
                              ("MAIN MENU", "main_menu"), ("QUIT GAME", "quit")):
            self.register_button(label, action, x1, y, x2, y+bh)
            y += bh+9

    def draw_dealership(self, w, h):
        c = self.canvas
        self.ui_buttons = []
        c.create_rectangle(0, 0, w, h, fill="#101b29", outline="")
        c.create_text(w/2, 68, text="NOVA MOTOR SHOWROOM", fill="#e9f8ff", font=("Arial", 28, "bold"))
        c.create_text(w/2, 105, text=f"AVAILABLE CASH: ${self.money}   |   PRESS 1–4 OR CLICK BUY", fill="#f4d779", font=("Arial", 12, "bold"))
        top = 155
        card_w = min(205, (w-60)/5)
        gap = 10
        total = 5*card_w+4*gap
        start = (w-total)/2
        for idx, model in enumerate(VEHICLE_CATALOG):
            x = start+idx*(card_w+gap)
            c.create_rectangle(x, top, x+card_w, top+300, fill="#1b303d", outline="#55717e", width=2)
            c.create_polygon(x+card_w*.2, top+90, x+card_w*.8, top+90, x+card_w*.9, top+135,
                             x+card_w*.1, top+135, fill=model["color"], outline="#dcebf0", width=2)
            c.create_rectangle(x+card_w*.31, top+98, x+card_w*.69, top+125, fill="#9dcbd4", outline="#315260")
            c.create_text(x+card_w/2, top+165, text=model["name"], fill="#ffffff", font=("Arial", 10, "bold"))
            c.create_text(x+card_w/2, top+196, text=f"TOP SPEED {model['max_speed']//4} km/h", fill="#bdd4dc", font=("Arial", 8))
            price = "OWNED STARTER" if idx == 0 else f"PRICE ${model['price']}"
            c.create_text(x+card_w/2, top+222, text=price, fill="#f3d37b", font=("Arial", 9, "bold"))
            if idx == 0:
                c.create_text(x+card_w/2, top+260, text="Your first car", fill="#a9d9bc", font=("Arial", 9))
            else:
                self.register_button("BUY", f"buy_{idx}", x+20, top+250, x+card_w-20, top+288)
        self.register_button("BACK TO CITY", "dealer_back", w/2-120, h-88, w/2+120, h-42)
        c.create_text(w/2, h-20, text="Cars are delivered beside the dealership after purchase.", fill="#9eb9c4", font=("Arial", 9))

    def draw(self):
        c = self.canvas
        w, h = max(1, c.winfo_width()), max(1, c.winfo_height())
        c.delete("all")
        self.ui_buttons = []
        if self.mode in ("game", "pause"):
            c.create_rectangle(0, 0, w, h, fill=GRASS, outline="")
            # Subtle grass texture.
            sx0, sy0 = int(self.camera_x//90)*90, int(self.camera_y//90)*90
            for wx in range(sx0, int(self.camera_x+w+90), 90):
                for wy in range(sy0, int(self.camera_y+h+90), 90):
                    sx, sy = self.screen(wx, wy)
                    c.create_oval(sx, sy, sx+2, sy+2, fill="#6c9a63", outline="")
            self.draw_roads(w, h)
            self.draw_landmarks(w, h)
            self.draw_buildings(w, h)
            self.draw_traffic_lights(w, h)
            for traffic in self.traffic:
                self.draw_vehicle(traffic, True)
            self.draw_mission_marker()
            self.draw_npcs()
            for car in self.vehicles:
                self.draw_vehicle(car, False)
            if not self.in_car: self.draw_person()
            self.draw_weather_overlay(w, h)
            self.draw_hud(w, h)
            if self.mode == "pause": self.draw_pause(w, h)
        elif self.mode == "settings": self.draw_settings(w, h)
        elif self.mode == "dealership": self.draw_dealership(w, h)
        else: self.draw_menu(w, h)

    def tick(self):
        if not self.running:
            return
        try:
            if not self.root.winfo_exists():
                return
            now = time.monotonic()
            dt = min(max(0.0, now-self.last_time), .05)
            self.last_time = now
            if self.mode == "game": self.update(dt)
            self.draw()
            self.root.after(FRAME_MS, self.tick)
        except tk.TclError:
            self.running = False


def main():
    root = tk.Tk()
    NovaOpenWorld(root)
    root.mainloop()


if __name__ == "__main__":
    main()
