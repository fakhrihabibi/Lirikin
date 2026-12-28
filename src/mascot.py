import random
from functools import lru_cache
from typing import Dict, List

from PyQt6.QtCore import QRect, Qt
from PyQt6.QtGui import QColor, QPainter, QPixmap

MASCOT_OPTIONS = [
    ("Cat", "cat"),
    ("Fox", "fox"),
    ("Bunny", "bunny"),
    ("None", "none"),
]

MASCOT_MIN_X = 12
MASCOT_RIGHT_MARGIN = 36
MASCOT_SIZE = 24
JUMP_FRAMES = 14
JUMP_HEIGHT = 8
MAX_PARTICLES = 8

_PALETTES: Dict[str, Dict[str, QColor]] = {
    "cat": {
        "B": QColor("#F8FAFC"),
        "D": QColor("#94A3B8"),
        "E": QColor("#0F172A"),
        "P": QColor("#FDA4AF"),
        "Z": QColor("#38BDF8"),
    },
    "fox": {
        "B": QColor("#FB923C"),
        "W": QColor("#FFF7ED"),
        "D": QColor("#9A3412"),
        "E": QColor("#0F172A"),
        "Z": QColor("#38BDF8"),
    },
    "bunny": {
        "B": QColor("#F8FAFC"),
        "P": QColor("#F472B6"),
        "D": QColor("#CBD5E1"),
        "E": QColor("#0F172A"),
        "Z": QColor("#38BDF8"),
    },
}

_FRAMES: Dict[str, Dict[str, List[List[str]]]] = {
    "cat": {
        "walk": [
            [
                "..B....B....",
                ".BPB..BPB...",
                ".BBBBBBBB...",
                ".BBEBBBEBB..",
                ".BBBBPBBBB..",
                "..BBBBBBB...",
                "..BBBBBBB.D.",
                ".BBBBBBBBB.D",
                ".BBBBBBBBB.D",
                ".BBBBBBBBDD.",
                ".BB.....BB..",
                ".DD.....DD..",
            ],
            [
                "..B....B....",
                ".BPB..BPB...",
                ".BBBBBBBB...",
                ".BBEBBBEBB..",
                ".BBBBPBBBB..",
                "..BBBBBBB.D.",
                "..BBBBBBBD..",
                ".BBBBBBBB...",
                ".BBBBBBBB...",
                ".BBBBBBBB...",
                "..BB..BB....",
                "..DD..DD....",
            ],
            [
                "..B....B....",
                ".BPB..BPB...",
                ".BBBBBBBB...",
                ".BBEBBBEBB..",
                ".BBBBPBBBB..",
                "..BBBBBBB...",
                "..BBBBBBB.D.",
                ".BBBBBBBBB.D",
                ".BBBBBBBBB..",
                ".BBBBBBBB...",
                "...BB..BB...",
                "...DD..DD...",
            ],
        ],
        "idle": [
            [
                "..B....B....",
                ".BPB..BPB...",
                ".BBBBBBBB...",
                ".BBEBBBEBB..",
                ".BBBBPBBBB..",
                "..BBBBBBB...",
                "..BBBBBBB.D.",
                ".BBBBBBBBB.D",
                ".BBBBBBBBB.D",
                ".BBBBBBBBDD.",
                "..BB...BB...",
                "..DD...DD...",
            ],
            [
                "..B....B....",
                ".BPB..BPB...",
                ".BBBBBBBB...",
                ".BBEBBBEBB..",
                ".BBBBPBBBB..",
                "..BBBBBBB.D.",
                "..BBBBBBBD..",
                ".BBBBBBBB...",
                ".BBBBBBBB...",
                ".BBBBBBBB...",
                "..BB...BB...",
                "..DD...DD...",
            ],
        ],
        "jump": [
            [
                "..B....B....",
                ".BPB..BPB...",
                ".BBBBBBBB...",
                ".BBEBBBEBB..",
                ".BBBBPBBBB..",
                "..BBBBBBB...",
                ".BBBBBBBB.D.",
                "BBBBBBBBBB.D",
                ".BBBBBBBB...",
                "..BB...BB...",
                ".DD.....DD..",
                "............",
            ]
        ],
        "sleep": [
            [
                ".........ZZ.",
                "........Z...",
                "..B....B....",
                ".BPB..BPB...",
                ".BBBBBBBB...",
                ".BBEBBBEBB..",
                ".BBBBPBBBB..",
                ".BBBBBBBB...",
                "BBBBBBBBBB..",
                "BBBBBBBBDDD.",
                ".DDDDDDDDD..",
                "............",
            ],
            [
                "..........Z.",
                ".........Z..",
                "..B....B....",
                ".BPB..BPB...",
                ".BBBBBBBB...",
                ".BBEBBBEBB..",
                ".BBBBPBBBB..",
                ".BBBBBBBB...",
                "BBBBBBBBBB..",
                "BBBBBBBBDDD.",
                ".DDDDDDDDD..",
                "............",
            ],
        ],
    },
    "fox": {
        "walk": [
            [
                ".D......D...",
                ".DB....BD...",
                ".BBBBBBBB...",
                ".BBEBBBEBB..",
                ".BWWWWWWWB..",
                "..WWWEWWW...",
                "..BBBBBBB.B.",
                ".BBBBBBBBB.W",
                ".BBWWWWBBB.W",
                ".BBBBBBBBBB.",
                ".BB.....BB..",
                ".DD.....DD..",
            ],
            [
                ".D......D...",
                ".DB....BD...",
                ".BBBBBBBB...",
                ".BBEBBBEBB..",
                ".BWWWWWWWB..",
                "..WWWEWWW.W.",
                "..BBBBBBBBB.",
                ".BBBBBBBB...",
                ".BBWWWWBB...",
                ".BBBBBBBB...",
                "..BB..BB....",
                "..DD..DD....",
            ],
            [
                ".D......D...",
                ".DB....BD...",
                ".BBBBBBBB...",
                ".BBEBBBEBB..",
                ".BWWWWWWWB..",
                "..WWWEWWW...",
                "..BBBBBBB.B.",
                ".BBBBBBBBB.W",
                ".BBWWWWBBB..",
                ".BBBBBBBB...",
                "...BB..BB...",
                "...DD..DD...",
            ],
        ],
        "idle": [
            [
                ".D......D...",
                ".DB....BD...",
                ".BBBBBBBB...",
                ".BBEBBBEBB..",
                ".BWWWWWWWB..",
                "..WWWEWWW...",
                "..BBBBBBB.B.",
                ".BBBBBBBBB.W",
                ".BBWWWWBBB.W",
                ".BBBBBBBBBB.",
                "..BB...BB...",
                "..DD...DD...",
            ],
            [
                ".D......D...",
                ".DB....BD...",
                ".BBBBBBBB...",
                ".BBEBBBEBB..",
                ".BWWWWWWWB..",
                "..WWWEWWW.W.",
                "..BBBBBBBBB.",
                ".BBBBBBBB...",
                ".BBWWWWBB...",
                ".BBBBBBBB...",
                "..BB...BB...",
                "..DD...DD...",
            ],
        ],
        "jump": [
            [
                ".D......D...",
                ".DB....BD...",
                ".BBBBBBBB...",
                ".BBEBBBEBB..",
                ".BWWWWWWWB..",
                "..WWWEWWW...",
                ".BBBBBBBB.B.",
                "BBBBBBBBBB.W",
                ".BBWWWWBB...",
                "..BB...BB...",
                ".DD.....DD..",
                "............",
            ]
        ],
        "sleep": [
            [
                ".........ZZ.",
                "........Z...",
                ".D......D...",
                ".DB....BD...",
                ".BBBBBBBB...",
                ".BBEBBBEBB..",
                ".BWWWWWWWB..",
                ".BBBBBBBB...",
                "BBBBBBBBBW..",
                "BBBBBBBBWWW.",
                ".DDDDDDDDD..",
                "............",
            ],
            [
                "..........Z.",
                ".........Z..",
                ".D......D...",
                ".DB....BD...",
                ".BBBBBBBB...",
                ".BBEBBBEBB..",
                ".BWWWWWWWB..",
                ".BBBBBBBB...",
                "BBBBBBBBBW..",
                "BBBBBBBBWWW.",
                ".DDDDDDDDD..",
                "............",
            ],
        ],
    },
    "bunny": {
        "walk": [
            [
                "..BP...BP...",
                "..BP...BP...",
                "..BB...BB...",
                "..BBBBBBB...",
                ".BBEBBBEBB..",
                ".BBBBPBBBB..",
                "..BBBBBBB...",
                ".BBBBBBBBB..",
                "DBBBBBBBBB..",
                ".BBBBBBBB...",
                ".BB.....BB..",
                ".DD.....DD..",
            ],
            [
                "...BP...BP..",
                "..BP...BP...",
                "..BB...BB...",
                "..BBBBBBB...",
                ".BBEBBBEBB..",
                ".BBBBPBBBB..",
                "..BBBBBBB...",
                ".BBBBBBBBB..",
                "DBBBBBBBBB..",
                ".BBBBBBBB...",
                "..BB..BB....",
                "..DD..DD....",
            ],
            [
                "..BP...BP...",
                "..BP...BP...",
                "..BB...BB...",
                "..BBBBBBB...",
                ".BBEBBBEBB..",
                ".BBBBPBBBB..",
                "..BBBBBBB...",
                ".BBBBBBBBB..",
                "DBBBBBBBBB..",
                ".BBBBBBBB...",
                "...BB..BB...",
                "...DD..DD...",
            ],
        ],
        "idle": [
            [
                "..BP...BP...",
                "..BP...BP...",
                "..BB...BB...",
                "..BBBBBBB...",
                ".BBEBBBEBB..",
                ".BBBBPBBBB..",
                "..BBBBBBB...",
                ".BBBBBBBBB..",
                "DBBBBBBBBB..",
                ".BBBBBBBB...",
                "..BB...BB...",
                "..DD...DD...",
            ],
            [
                "...BP...BP..",
                "..BP...BP...",
                "..BB...BB...",
                "..BBBBBBB...",
                ".BBEBBBEBB..",
                ".BBBBPBBBB..",
                "..BBBBBBB...",
                ".BBBBBBBBB..",
                "DBBBBBBBBB..",
                ".BBBBBBBB...",
                "..BB...BB...",
                "..DD...DD...",
            ],
        ],
        "jump": [
            [
                "..BP...BP...",
                "..BP...BP...",
                "..BB...BB...",
                "..BBBBBBB...",
                ".BBEBBBEBB..",
                ".BBBBPBBBB..",
                ".BBBBBBBB...",
                "BBBBBBBBBB..",
                "DBBBBBBBB...",
                "..BB...BB...",
                ".DD.....DD..",
                "............",
            ]
        ],
        "sleep": [
            [
                ".........ZZ.",
                "........Z...",
                "..BP..BP....",
                "..BBBBBBB...",
                ".BBEBBBEBB..",
                ".BBBBPBBBB..",
                ".BBBBBBBB...",
                "DBBBBBBBBB..",
                "BBBBBBBBBB..",
                ".DDDDDDDD...",
                "............",
                "............",
            ],
            [
                "..........Z.",
                ".........Z..",
                "..BP..BP....",
                "..BBBBBBB...",
                ".BBEBBBEBB..",
                ".BBBBPBBBB..",
                ".BBBBBBBB...",
                "DBBBBBBBBB..",
                "BBBBBBBBBB..",
                ".DDDDDDDD...",
                "............",
                "............",
            ],
        ],
    },
}

_HEART_ICON = [".R.R.", "RRRRR", "RRRRR", ".RRR.", "..R.."]
_NOTE_ICON = ["..GG.", "..G.G", "..G..", "GGG..", "GGG.."]


@lru_cache(maxsize=128)
def _get_mascot_pixmap(
    mascot: str,
    state_key: str,
    frame_slot: int,
    facing: str,
    scale: int,
) -> QPixmap:
    palette = _PALETTES[mascot]
    grid = _FRAMES[mascot][state_key][frame_slot]
    rows = len(grid)
    cols = len(grid[0]) if grid else 12
    pix = QPixmap(cols * scale, rows * scale)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    for row_i, row_str in enumerate(grid):
        for col_i, ch in enumerate(row_str):
            color = palette.get(ch)
            if color is not None:
                draw_col = (cols - 1 - col_i) if facing == "right" else col_i
                p.fillRect(draw_col * scale, row_i * scale, scale, scale, color)
    p.end()
    return pix


def draw_pixel_mascot(
    painter: QPainter,
    mascot: str,
    x: int,
    y: int,
    state: str,
    frame_idx: int,
    facing: str = "left",
    jump_icon: str = "heart",
    scale: int = 2,
) -> None:
    if mascot not in _FRAMES or mascot not in _PALETTES:
        return
    state_key = state if state in _FRAMES[mascot] else "idle"
    state_frames = _FRAMES[mascot][state_key]
    frame_slot = frame_idx % len(state_frames)
    pix = _get_mascot_pixmap(mascot, state_key, frame_slot, facing, scale)
    painter.drawPixmap(x, y, pix)

    if state == "jump":
        icon_grid = _HEART_ICON if jump_icon == "heart" else _NOTE_ICON
        icon_color = QColor("#FB7185") if jump_icon == "heart" else QColor("#1DB954")
        icon_x = x + 7
        icon_y = max(0, y - 9)
        for r_i, r_str in enumerate(icon_grid):
            for c_i, ch in enumerate(r_str):
                if ch != ".":
                    painter.fillRect(
                        icon_x + c_i * 2, icon_y + r_i * 2, 2, 2, icon_color
                    )


class MascotController:
    """State machine and particle system for the pixel mascot."""

    def __init__(self, species: str = "cat") -> None:
        self.species = species
        self.x = 180.0
        self.facing = "left"
        self.state = "sleep"
        self.state_ticks = 90
        self.jump_step = 0
        self.jump_icon = "heart"
        self.beat_hop_ticks = 0
        self.particles: List[list] = []

    def clamp_x(self, widget_width: int) -> None:
        max_x = float(max(MASCOT_MIN_X, widget_width - MASCOT_RIGHT_MARGIN))
        self.x = max(float(MASCOT_MIN_X), min(max_x, self.x))

    def offset_y(self) -> int:
        if self.state == "jump":
            t = self.jump_step / float(JUMP_FRAMES)
            return -round(4.0 * JUMP_HEIGHT * t * (1.0 - t))
        if self.beat_hop_ticks > 0 and self.state in ("walk", "idle"):
            return -2
        return 0

    def rect(self, header_height: int) -> QRect:
        if self.species == "none":
            return QRect()
        base_y = header_height - 22 + self.offset_y()
        return QRect(int(round(self.x)), base_y, MASCOT_SIZE, MASCOT_SIZE)

    def spawn_particles(self, header_height: int, count: int = 2) -> None:
        if self.species == "none":
            return
        base_x = int(round(self.x)) + 10
        base_y = max(4, header_height - 18 + self.offset_y())
        for _ in range(count):
            if len(self.particles) >= MAX_PARTICLES:
                self.particles.pop(0)
            kind = random.choice(("note", "sparkle"))
            color = QColor("#1DB954") if kind == "note" else QColor("#38BDF8")
            self.particles.append(
                [
                    float(base_x + random.randint(-6, 8)),
                    float(base_y + random.randint(-4, 2)),
                    random.uniform(0.35, 0.65),
                    24,
                    24,
                    kind,
                    color,
                ]
            )

    def trigger_jump(self, header_height: int) -> None:
        if self.species == "none":
            return
        self.state = "jump"
        self.jump_step = 0
        self.jump_icon = random.choice(("heart", "note"))
        self.spawn_particles(header_height, 2)

    def trigger_beat(self, header_height: int, is_playing: bool) -> None:
        if not is_playing:
            return
        self.beat_hop_ticks = 3
        if random.random() < 0.45:
            self.spawn_particles(header_height, 1)

    def tick(
        self,
        is_playing: bool,
        widget_width: int,
        header_height: int,
        anim_tick: int,
    ) -> bool:
        dirty = False
        if self.beat_hop_ticks > 0:
            self.beat_hop_ticks -= 1
            dirty = True

        if self.particles:
            alive = []
            for p in self.particles:
                p[1] -= p[2]
                p[3] -= 1
                if p[3] > 0:
                    alive.append(p)
            self.particles = alive
            dirty = True

        if self.species == "none":
            return dirty

        if not is_playing:
            if self.state != "sleep":
                self.state = "sleep"
                dirty = True
            elif anim_tick % 16 == 0:
                dirty = True
            return dirty

        if self.state == "sleep":
            self.state = "walk"
            self.state_ticks = random.randint(70, 140)
        elif self.state == "jump":
            self.jump_step += 1
            if self.jump_step >= JUMP_FRAMES:
                self.state = "walk"
                self.jump_step = 0
                self.state_ticks = random.randint(60, 130)
        elif self.state == "idle":
            self.state_ticks -= 1
            if self.state_ticks <= 0:
                self.state = "walk"
                self.state_ticks = random.randint(70, 140)
        else:
            self.state = "walk"
            step = -0.9 if self.facing == "left" else 0.9
            self.x += step
            max_x = float(max(MASCOT_MIN_X, widget_width - MASCOT_RIGHT_MARGIN))
            if self.x <= MASCOT_MIN_X:
                self.x = float(MASCOT_MIN_X)
                self.facing = "right"
            elif self.x >= max_x:
                self.x = max_x
                self.facing = "left"

            self.state_ticks -= 1
            if self.state_ticks <= 0:
                if random.random() < 0.28:
                    self.trigger_jump(header_height)
                else:
                    self.state = "idle"
                    self.state_ticks = random.randint(35, 70)

        return True

    def paint(self, painter: QPainter, header_height: int, anim_tick: int) -> None:
        if self.species != "none":
            if self.state == "walk":
                frame_idx = anim_tick // 5
            elif self.state == "idle":
                frame_idx = anim_tick // 10
            elif self.state == "sleep":
                frame_idx = anim_tick // 16
            else:
                frame_idx = 0

            draw_pixel_mascot(
                painter,
                self.species,
                x=int(round(self.x)),
                y=header_height - 22 + self.offset_y(),
                state=self.state,
                frame_idx=frame_idx,
                facing=self.facing,
                jump_icon=self.jump_icon,
                scale=2,
            )

        for p in self.particles:
            px, py, _vy, life, max_life, kind, pcolor = p
            alpha = max(0, min(255, int(255 * (life / max_life))))
            c = QColor(pcolor.red(), pcolor.green(), pcolor.blue(), alpha)
            ix, iy = int(round(px)), int(round(py))
            if kind == "note":
                painter.fillRect(ix + 2, iy, 2, 4, c)
                painter.fillRect(ix + 4, iy, 2, 2, c)
                painter.fillRect(ix, iy + 3, 2, 2, c)
            else:
                painter.fillRect(ix + 2, iy, 2, 2, c)
                painter.fillRect(ix, iy + 2, 2, 2, c)
                painter.fillRect(ix + 4, iy + 2, 2, 2, c)
                painter.fillRect(ix + 2, iy + 4, 2, 2, c)
