import pgzrun
from pgzero.builtins import Actor, Rect, keys, keyboard, music, sounds, animate, clock
import random


# ----------------------
# Window configuration
# ----------------------
WIDTH = 800
HEIGHT = 600
FULLSCREEN = True
TITLE = "Game Demo"


# ----------------------
# Game states
# ----------------------
STATE_MENU = "menu"
STATE_PLAYING = "playing"
STATE_GAME_OVER = "game_over"
game_state = STATE_MENU


# ----------------------
# Audio
# ----------------------
audio_enabled = True
_music_started = False


def try_start_music() -> None:
    global _music_started
    if not audio_enabled or _music_started:
        return
    for name in ["theme", "bgm", "menu"]:
        try:
            music.play(name)
            _music_started = True
            break
        except Exception:
            continue


def stop_music() -> None:
    global _music_started
    try:
        music.stop()
    except Exception:
        pass
    _music_started = False


def toggle_audio() -> None:
    global audio_enabled
    audio_enabled = not audio_enabled
    if audio_enabled:
        try_start_music()
    else:
        stop_music()


def play_click() -> None:
    if not audio_enabled:
        return
    try:
        sounds.click.play()
    except Exception:
        pass


def play_step() -> None:
    if not audio_enabled:
        return
    try:
        # Прерываем предыдущий шаг, чтобы не было наложений
        try:
            sounds.step.stop()
        except Exception:
            pass
        sounds.step.play()
        # Принудительно приглушаем через 0.2 сек, если у сэмпла длинный хвост
        clock.schedule(_stop_step_safely, 0.2)
    except Exception:
        pass


def play_hit() -> None:
    if not audio_enabled:
        return
    try:
        sounds.hit.play()
    except Exception:
        pass


def _stop_step_safely() -> None:
    try:
        sounds.step.stop()
    except Exception:
        pass


# ----------------------
# Grid, world, camera (80x110 sprites)
# ----------------------
CELL_W = 80
CELL_H = 110

# Видимый экран остаётся прежним, а мир делаем больше экрана
VIEW_GRID_W = max(1, WIDTH // CELL_W)
VIEW_GRID_H = max(1, HEIGHT // CELL_H)
WORLD_W = VIEW_GRID_W * 4  # ширина мира в клетках
WORLD_H = VIEW_GRID_H * 3  # высота мира в клетках

# Камера (смещение мира в пикселях)
cam_x = 0
cam_y = 0

# Триггеры и позиция упреждения для резкого увеличения видимости вперёд
TRIGGER_MARGIN_X = max(96, WIDTH // 6)
TRIGGER_MARGIN_Y = max(96, HEIGHT // 6)
LEAD_POS_X = max(64, WIDTH // 5)            # куда поместить героя по X после снапа
LEAD_POS_Y = max(64, HEIGHT // 5)           # куда поместить героя по Y после снапа


def grid_to_px(grid_x: int, grid_y: int) -> tuple[int, int]:
    return grid_x * CELL_W + CELL_W // 2, grid_y * CELL_H + CELL_H // 2


def in_bounds(grid_x: int, grid_y: int) -> bool:
    return 0 <= grid_x < WORLD_W and 0 <= grid_y < WORLD_H


def _clamp_camera() -> None:
    global cam_x, cam_y
    max_x = WORLD_W * CELL_W - WIDTH
    max_y = WORLD_H * CELL_H - HEIGHT
    if max_x < 0:
        max_x = 0
    if max_y < 0:
        max_y = 0
    if cam_x < 0:
        cam_x = 0
    if cam_y < 0:
        cam_y = 0
    if cam_x > max_x:
        cam_x = max_x
    if cam_y > max_y:
        cam_y = max_y


def _center_camera_on(x: float, y: float) -> None:
    global cam_x, cam_y
    cam_x = int(x - WIDTH // 2)
    cam_y = int(y - HEIGHT // 2)
    _clamp_camera()


def _snap_camera_with_lead(x: float, y: float, dir_x: int, dir_y: int) -> None:
    """Резко сдвигает камеру, когда герой подходит к краю экрана,
    открывая больше пространства в сторону движения.
    dir_x, dir_y ∈ {-1, 0, 1} — направление последнего шага.
    """
    global cam_x, cam_y
    max_x = max(0, WORLD_W * CELL_W - WIDTH)
    max_y = max(0, WORLD_H * CELL_H - HEIGHT)

    sx = x - cam_x
    sy = y - cam_y

    # Горизонталь
    if dir_x > 0 and sx > WIDTH - TRIGGER_MARGIN_X:
        cam_x = int(x - LEAD_POS_X)
    elif dir_x < 0 and sx < TRIGGER_MARGIN_X:
        cam_x = int(x - (WIDTH - LEAD_POS_X))

    # Вертикаль
    if dir_y > 0 and sy > HEIGHT - TRIGGER_MARGIN_Y:
        cam_y = int(y - LEAD_POS_Y)
    elif dir_y < 0 and sy < TRIGGER_MARGIN_Y:
        cam_y = int(y - (HEIGHT - LEAD_POS_Y))

    # Ограничим в пределах мира
    if cam_x < 0:
        cam_x = 0
    if cam_y < 0:
        cam_y = 0
    if cam_x > max_x:
        cam_x = max_x
    if cam_y > max_y:
        cam_y = max_y


# ----------------------
# Draw helpers (camera-aware)
# ----------------------
def _draw_actor_with_camera(actor: Actor) -> None:
    sx = actor.x - cam_x
    sy = actor.y - cam_y
    old = actor.pos
    actor.pos = (sx, sy)
    actor.draw()
    actor.pos = old


def _draw_rect_placeholder(center_x: float, center_y: float, width: int, height: int, color: tuple[int, int, int]) -> None:
    r = Rect((0, 0), (width, height))
    r.center = (center_x - cam_x, center_y - cam_y)
    screen.draw.filled_rect(r, color)


# ----------------------
# Actors with sprite animations
# ----------------------
class SpriteAnimator:
    def __init__(
        self,
        actor: Actor,
        idle_frames: list[str],
        move_frames: list[str],
        back_frames: list[str] | None = None,
        idle_fps: float = 3.0,
        move_fps: float = 10.0,
    ):
        self.actor = actor
        self.idle_frames = idle_frames
        self.move_frames = move_frames
        self.back_frames = back_frames or []
        self.idle_fps = idle_fps
        self.move_fps = move_fps
        self.timer = 0.0
        self.frame_index = 0
        self.is_moving = False
        self.move_variant = "front"  # or "back"

    def update(self, dt: float) -> None:
        if self.is_moving:
            if self.move_variant == "back" and self.back_frames:
                frames = self.back_frames
            else:
                frames = self.move_frames
        else:
            frames = self.idle_frames
        if not frames:
            return  # no images available
        self.timer += dt
        fps = self.move_fps if self.is_moving else self.idle_fps
        frame_time = 1.0 / max(1.0, fps)
        if self.timer >= frame_time:
            self.timer -= frame_time
            self.frame_index = (self.frame_index + 1) % len(frames)
            self.actor.image = frames[self.frame_index]

    def set_moving(self, moving: bool) -> None:
        if moving != self.is_moving:
            # Сбрасываем только таймер, чтобы не терять текущий кадр
            self.timer = 0.0
            # Не трогаем frame_index, чтобы кадр успевал переключиться на hero_move_1
            # и не принудительно выставляем frames[0]
            # Также корректно обрежем индекс, если длина набора кадров другая
            if moving:
                frames = self.back_frames if self.move_variant == "back" and self.back_frames else self.move_frames
            else:
                frames = self.idle_frames
            if frames and self.frame_index >= len(frames):
                self.frame_index = 0
        self.is_moving = moving

    def set_move_variant(self, variant: str) -> None:
        # variant: "front" | "back"
        if variant not in ("front", "back"):
            return
        if variant != self.move_variant:
            self.move_variant = variant
            # Обновим кадры, если текущий индекс вне диапазона нового набора
            frames = self.back_frames if (self.is_moving and variant == "back" and self.back_frames) else (
                self.move_frames if self.is_moving else self.idle_frames
            )
            if frames and self.frame_index >= len(frames):
                self.frame_index = 0


class Hero:
    def __init__(self, grid_x: int, grid_y: int):
        self.actor = Actor("hero_idle_0") if _image_exists("hero_idle_0") else Actor("__default__")
        x, y = grid_to_px(grid_x, grid_y)
        self.actor.pos = (x, y)
        self.grid_x = grid_x
        self.grid_y = grid_y
        self.moving = False
        self.speed = 0.3  # seconds per tile
        self.custom_draw_color = (70, 180, 255)
        self.last_dir_x = 0
        self.last_dir_y = 0
        self.animator = SpriteAnimator(
            self.actor,
            idle_frames=_collect_frames("hero_idle_"),
            move_frames=_collect_frames("hero_move_"),
            back_frames=_collect_frames("hero_move_back_"),
            idle_fps=2.0,
            move_fps=12.0,
        )

    def try_move(self, dx: int, dy: int) -> None:
        if self.moving:
            return
        nx, ny = self.grid_x + dx, self.grid_y + dy
        if not in_bounds(nx, ny):
            return
        # запомним направление последнего шага
        self.last_dir_x = 1 if dx > 0 else (-1 if dx < 0 else 0)
        self.last_dir_y = 1 if dy > 0 else (-1 if dy < 0 else 0)
        self.grid_x, self.grid_y = nx, ny
        tx, ty = grid_to_px(nx, ny)
        self.moving = True
        self.animator.set_moving(True)
        if audio_enabled:
            play_step()
        animate(self.actor, pos=(tx, ty), duration=self.speed, on_finished=self._on_arrived)

    def _on_arrived(self):
        self.moving = False
        self.animator.set_moving(False)
        # Глушим шаг, чтобы не тянулся хвост звука после остановки
        _stop_step_safely()
        # После перемещения — рывковая камера с упреждением в сторону шага
        _snap_camera_with_lead(self.actor.x, self.actor.y, self.last_dir_x, self.last_dir_y)

    def update(self, dt: float) -> None:
        self.animator.update(dt)
        if not self.moving:
            dx = (keyboard.right or keyboard.d) - (keyboard.left or keyboard.a)
            dy = (keyboard.down or keyboard.s) - (keyboard.up or keyboard.w)
            if dx or dy:
                if dx != 0:
                    # Влево используем back-кадры, вправо — front
                    self.animator.set_move_variant("back" if dx < 0 else "front")
                    self.try_move(1 if dx > 0 else -1, 0)
                else:
                    # Вверх используем back-кадры, вниз — обычные move-кадры
                    self.animator.set_move_variant("back" if dy < 0 else "front")
                    self.try_move(0, 1 if dy > 0 else -1)

    def draw(self) -> None:
        if self.actor.image == "__default__":
            _draw_rect_placeholder(self.actor.x, self.actor.y, CELL_W - 8, CELL_H - 8, self.custom_draw_color)
        else:
            _draw_actor_with_camera(self.actor)


class Enemy:
    def __init__(self, grid_x: int, grid_y: int, patrol_dx: int = 3):
        self.actor = Actor("enemy_idle_0") if _image_exists("enemy_idle_0") else Actor("__default__")
        x, y = grid_to_px(grid_x, grid_y)
        self.actor.pos = (x, y)
        self.start_x = grid_x
        self.grid_x = grid_x
        self.grid_y = grid_y
        self.left_bound = grid_x - patrol_dx
        self.right_bound = grid_x + patrol_dx
        self.direction = 1
        self.moving = False
        self.speed = 0.4
        self.custom_draw_color = (240, 80, 80)
        self.animator = SpriteAnimator(
            self.actor,
            idle_frames=_collect_frames("enemy_idle_"),
            move_frames=_collect_frames("enemy_move_"),
            back_frames=_collect_frames("enemy_move_back_"),
            idle_fps=2.0,
            move_fps=10.0,
        )

    def update(self, dt: float) -> None:
        self.animator.update(dt)
        if self.moving:
            return
        nx = self.grid_x + self.direction
        if nx < self.left_bound or nx >= self.right_bound or not in_bounds(nx, self.grid_y):
            self.direction *= -1
            nx = self.grid_x + self.direction
        # Выбор варианта кадров: влево — back, вправо — front
        self.animator.set_move_variant("back" if self.direction < 0 else "front")
        self._go_to(nx, self.grid_y)

    def _go_to(self, nx: int, ny: int) -> None:
        self.grid_x, self.grid_y = nx, ny
        tx, ty = grid_to_px(nx, ny)
        self.moving = True
        self.animator.set_moving(True)
        animate(self.actor, pos=(tx, ty), duration=self.speed, on_finished=self._on_arrived)

    def _on_arrived(self):
        self.moving = False
        self.animator.set_moving(False)

    def draw(self) -> None:
        if self.actor.image == "__default__":
            _draw_rect_placeholder(self.actor.x, self.actor.y, CELL_W - 10, CELL_H - 10, self.custom_draw_color)
        else:
            _draw_actor_with_camera(self.actor)


def _image_exists(name: str) -> bool:
    # Пытаемся создать временный Actor, если спрайт отсутствует — PZ0 бросит исключение
    try:
        Actor(name)
        return True
    except Exception:
        return False


def _collect_frames(prefix: str) -> list[str]:
    # Собираем кадры последовательно: prefix0, prefix1, ... пока файлы существуют
    frames = []
    for i in range(32):
        name = f"{prefix}{i}"
        if _image_exists(name):
            frames.append(name)
        else:
            # как только последовательность прерывается — выходим
            if i > 0:
                break
    return frames


# Проверка пересечения горизонтальных патрулей: один ряд (gy) и пересекающиеся интервалы по X
def _patrol_overlaps(existing: list, gx: int, gy: int, patrol_dx: int) -> bool:
    left = gx - patrol_dx
    right = gx + patrol_dx
    for e in existing:
        if e.grid_y != gy:
            continue
        el = e.left_bound
        er = e.right_bound
        # интервалное пересечение (включительно)
        if not (right <= el or left >= er):
            return True
    return False


# ----------------------
# Coins
# ----------------------
class Coin:
    def __init__(self, grid_x: int, grid_y: int):
        # монеты 32x32, центрируем по клетке
        self.actor = Actor("coin_1") if _image_exists("coin_1") else Actor("__default__")
        x, y = grid_to_px(grid_x, grid_y)
        self.actor.pos = (x, y)
        self.grid_x = grid_x
        self.grid_y = grid_y
        # Подготовим кадры coin_1..coin_8
        self.frames = [name for name in [f"coin_{i}" for i in range(1, 9)] if _image_exists(name)]
        if not self.frames:
            self.frames = ["coin_1"]
        self.frame_index = 0
        self.timer = 0.0
        self.fps = 10.0

    def update(self, dt: float) -> None:
        self.timer += dt
        frame_time = 1.0 / self.fps
        if self.timer >= frame_time:
            self.timer -= frame_time
            self.frame_index = (self.frame_index + 1) % len(self.frames)
            self.actor.image = self.frames[self.frame_index]

    def draw(self) -> None:
        if self.actor.image == "__default__":
            _draw_rect_placeholder(self.actor.x, self.actor.y, 32, 32, (240, 210, 40))
        else:
            _draw_actor_with_camera(self.actor)


# ----------------------
# Menu UI
# ----------------------
WHITE = (255, 255, 255)
GRAY = (200, 200, 200)
DARK = (25, 25, 28)
ACCENT = (70, 150, 255)

buttons = []


def make_menu():
    global buttons
    buttons = []
    w, h = 280, 56
    cx, cy = WIDTH // 2, HEIGHT // 2
    buttons.append({"text": "Начать игру", "rect": Rect((cx - w // 2, cy - 90), (w, h)), "action": "start"})
    audio_label = "Audio: Включено" if audio_enabled else "Audio: Выключено"
    buttons.append({"text": audio_label, "rect": Rect((cx - w // 2, cy), (w, h)), "action": "audio"})
    buttons.append({"text": "Выйти", "rect": Rect((cx - w // 2, cy + 90), (w, h)), "action": "exit"})


# ----------------------
# Game setup
# ----------------------
hero = None
enemies = []
coins = []
coin_score = 0
hero_hp = 2
max_hp = 2
invulnerability_timer = 0.0  # таймер неуязвимости после урона


def start_game():
    global game_state, hero, enemies, coins, coin_score, hero_hp, invulnerability_timer
    game_state = STATE_PLAYING
    hero = Hero(WORLD_W // 2, WORLD_H // 2)
    hero_hp = max_hp  # восстанавливаем здоровье при старте
    invulnerability_timer = 0.0  # сбрасываем таймер неуязвимости
    enemies = []
    # Рассеиваем врагов по миру реже и без пересекающихся патрулей на одной линии
    occupied = {(hero.grid_x, hero.grid_y)}
    target_count = max(6, (WORLD_W * WORLD_H) // 50)
    tries = target_count * 12
    while len(enemies) < target_count and tries > 0:
        tries -= 1
        gx = random.randint(0, WORLD_W - 1)
        gy = random.randint(0, WORLD_H - 1)
        if (gx, gy) in occupied:
            continue
        patrol_dx = random.randint(2, 5)
        # Не спавнить, если патруль будет пересекаться с уже существующими на той же линии
        if _patrol_overlaps(enemies, gx, gy, patrol_dx):
            continue
        enemies.append(Enemy(gx, gy, patrol_dx=patrol_dx))
        occupied.add((gx, gy))
    coins = []
    coin_score = 0
    if audio_enabled:
        try_start_music()
    # запуск периодического спавна монет
    clock.schedule_interval(_spawn_coin_safe, 2.5)
    # центрируем камеру на герое
    _center_camera_on(*hero.actor.pos)


def _spawn_coin_safe():
    # не спавним слишком много
    if len(coins) >= 12:
        return
    # выбираем случайную свободную клетку
    tries = 20
    occupy = {(e.grid_x, e.grid_y) for e in enemies}
    if hero:
        occupy.add((hero.grid_x, hero.grid_y))
    while tries > 0:
        gx = random.randint(0, WORLD_W - 1)
        gy = random.randint(0, WORLD_H - 1)
        if (gx, gy) in occupy:
            tries -= 1
            continue
        coins.append(Coin(gx, gy))
        break


def draw_health_bar():
    """Рисует полоску здоровья по центру сверху"""
    bar_width = 200
    bar_height = 20
    bar_x = (WIDTH - bar_width) // 2  # центрируем
    bar_y = 10
    
    # Фон полоски (тёмный)
    bg_rect = Rect((bar_x, bar_y), (bar_width, bar_height))
    screen.draw.filled_rect(bg_rect, (40, 40, 40))
    
    # Здоровье (красный)
    hp_width = int(bar_width * (hero_hp / max_hp))
    if hp_width > 0:
        hp_rect = Rect((bar_x, bar_y), (hp_width, bar_height))
        screen.draw.filled_rect(hp_rect, (200, 50, 50))
    
    # Рамка
    screen.draw.rect(bg_rect, (255, 255, 255))
    
    # Текст
    screen.draw.text(f"HP: {hero_hp}/{max_hp}", center=(WIDTH // 2, bar_y + bar_height // 2), fontsize=14, color=(255, 255, 255))


def draw_grid_background() -> None:
    # Если есть текстура фона, рисуем её
    try:
        bg = Actor("background")
        # Растягиваем на весь экран
        bg.pos = (WIDTH // 2, HEIGHT // 2)
        bg.draw()
    except Exception:
        screen.fill(DARK)
        # Рисуем только видимую часть мира с учётом камеры
        start_gx = max(0, cam_x // CELL_W)
        start_gy = max(0, cam_y // CELL_H)
        end_gx = min(WORLD_W, (cam_x + WIDTH + CELL_W - 1) // CELL_W)
        end_gy = min(WORLD_H, (cam_y + HEIGHT + CELL_H - 1) // CELL_H)
        for gx in range(start_gx, end_gx):
            for gy in range(start_gy, end_gy):
                rx = gx * CELL_W - cam_x
                ry = gy * CELL_H - cam_y
                r = Rect((rx, ry), (CELL_W - 1, CELL_H - 1))
                color = (60, 80, 100) if (gx + gy) % 2 == 0 else (50, 70, 90)  # синеватый фон
                screen.draw.filled_rect(r, color)


# ----------------------
# PZ0 callbacks
# ----------------------
def draw() -> None:
    if game_state == STATE_MENU:
        screen.clear()
        draw_grid_background()
        screen.draw.text("ROGUELIKE", center=(WIDTH // 2, 120), fontsize=58, color=WHITE)
        for b in buttons:
            screen.draw.filled_rect(b["rect"], ACCENT)
            screen.draw.text(
                b["text"], center=b["rect"].center, fontsize=28, color=(10, 10, 14)
            )
        screen.draw.text(
            "Нажми кнопки. Стрелки/WASD чтобы двигаться.",
            center=(WIDTH // 2, HEIGHT - 36),
            fontsize=22,
            color=WHITE,
        )
    elif game_state == STATE_PLAYING:
        screen.clear()
        draw_grid_background()
        for c in coins:
            c.draw()
        for e in enemies:
            e.draw()
        if hero:
            hero.draw()
        draw_health_bar()
        screen.draw.text("ESC to menu", topleft=(10, 40), fontsize=24, color=WHITE)
        # Счёт монет вверху справа
        screen.draw.text(f"Coins: {coin_score}", topright=(WIDTH - 10, 8), fontsize=28, color=(255, 230, 80))


def update(dt: float) -> None:
    global invulnerability_timer
    if game_state == STATE_MENU:
        if audio_enabled:
            try_start_music()
    elif game_state == STATE_PLAYING:
        if hero:
            hero.update(dt)
        for e in enemies:
            e.update(dt)
        for c in coins:
            c.update(dt)
        # Обновляем таймер неуязвимости
        if invulnerability_timer > 0:
            invulnerability_timer -= dt
        _check_collisions()


def _check_collisions() -> None:
    if not hero:
        return
    global hero_hp, invulnerability_timer
    for e in enemies:
        hx, hy = hero.actor.pos
        ex, ey = e.actor.pos
        # Полуректангульный хитбокс, завязанный на размеры ячейки/спрайта
        if abs(hx - ex) < CELL_W * 0.45 and abs(hy - ey) < CELL_H * 0.45:
            # Проверяем неуязвимость
            if invulnerability_timer <= 0:
                play_hit()
                hero_hp -= 1
                invulnerability_timer = 1.5  # 1.5 секунды неуязвимости
                if hero_hp <= 0:
                    _back_to_menu()
            return
    # Сбор монет
    global coin_score
    remaining = []
    for c in coins:
        cx, cy = c.actor.pos
        if abs(hx - cx) < 28 and abs(hy - cy) < 28:
            coin_score += 1
            try:
                if audio_enabled:
                    sounds.coin.play()
            except Exception:
                pass
            continue
        remaining.append(c)
    coins[:] = remaining


def _back_to_menu() -> None:
    global game_state
    game_state = STATE_MENU
    make_menu()
    # останавливаем таймер спавна монет
    try:
        clock.unschedule(_spawn_coin_safe)
    except Exception:
        pass


def on_mouse_down(pos) -> None:
    if game_state != STATE_MENU:
        return
    for b in buttons:
        if b["rect"].collidepoint(pos):
            action = b["action"]
            play_click()
            if action == "start":
                start_game()
            elif action == "audio":
                toggle_audio()
                b["text"] = "Audio: ON" if audio_enabled else "Audio: OFF"
            elif action == "exit":
                raise SystemExit


def on_key_down(key):
    global game_state
    if key == keys.ESCAPE and game_state == STATE_PLAYING:
        _back_to_menu()


# Инициализация
make_menu()

pgzrun.go()